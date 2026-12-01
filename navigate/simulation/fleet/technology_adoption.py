# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Newbuild and retrofit technology adoption under technology caps.

Each technology is a yes/no investment of its own. The share of a vessel type's
vessels it pays back for follows from the ratio of the energy cost it saves to what
it costs over the years it would serve (``calculate_adoption_shares``). The spread of
that choice is read as lasting differences between the vessels, such as their trade
or their owner's access to capital, not as a draw repeated at every decision. A
newbuild therefore carries the share over the vessel lifetime, and a cohort at a
retrofit cycle retrofits only the gap between the share over its remaining lifetime
and the share already carrying the technology. A cycle installs only a positive
gap to its target, so repeating the decision at a target already reached adds
nothing. For a cost that falls up front, the remaining lifetime leaves fewer years
to pay it back, so the target of a cohort built at the same prices lies below what
it carries. A technology replaced on a cycle of its own can cost less per year
served over a shorter horizon, and its target can then lie slightly above.

``perform_technology_installation`` runs four phases per fleet and time-step:

1. ``_calculate_target_mix`` gives the newbuild mix of each vessel type, and
   ``_propose_retrofits`` the uncapped retrofits of its vessels at a retrofit cycle,
   which ``split_at_cycle`` first splits off their increments.
2. ``_reconcile_retrofit_technology_caps`` scales the retrofits to the caps.
3. ``_apply_retrofits`` updates the per-increment mix and the carried charge, and
   the parts of an increment no retrofit changed join back.
4. ``_transfer_retrofit_uptake`` and ``transfer_technology_charter_rate`` write the
   results.

The newbuild mix is reconciled to the caps later, in ``close_trade_gap``
(``reconcile_newbuild_technology_caps``), once newbuild counts per vessel type are
known; the fleet results takes the reconciled mix at the end of the time-step.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.economics import (
    build_operating_flows,
    calculate_adoption_shares,
    calculate_net_present_value,
    trim_flow_to_window,
)
from navigate.simulation.fleet._composition import (
    get_counts,
    get_total_count,
    rejoin_unchanged,
    split_at_cycle,
)
from navigate.simulation.fleet._marginal_saving import (
    calculate_marginal_technology_saving,
)
from navigate.simulation.fleet._technology_cost import (
    build_technology_cost_flows,
    calculate_technology_charter_rates,
    calculate_technology_costs,
)
from navigate.simulation.fleet._technology_mix import (
    build_technology_effects,
    calculate_average_mix,
)
from navigate.simulation.fleet._trip import bind_conditions_to_legs
from navigate.util import divide_nonzero, drop_negligible, subtract

if TYPE_CHECKING:
    from navigate.core.increment import VesselIncrement
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.core.types_ import ForecastInput
    from navigate.simulation.fleet._composition import CycleSplit
    from navigate.simulation.fleet._technology_mix import TechnologyEffects
    from navigate.util.types_ import FloatArray


@dataclass
class _AdoptionBasis:
    """
    Per-vessel invariants of one technology-adoption pass, newbuild and retrofit.

    Parameters
    ----------
    vessel
        Vessel type of the pass.
    vessel_idx
        Index of the vessel in ``fleet.vessels`` and ``fleet.increments``.
    savings
        Yearly saving flow of each technology over the vessel lifetime, in
        currency/year.
    discount_rate
        Discount rate of the adoption decision: the technology cost of capital,
        falling back to the vessel's, fraction.
    sensitivity
        Odds ratio of the adoption choice.
    """

    vessel: Vessel
    vessel_idx: int
    savings: list[FloatArray]
    discount_rate: float
    sensitivity: float


@dataclass
class _Retrofit:
    """
    The retrofits of the vessels of one increment at a retrofit cycle.

    Parameters
    ----------
    vessel_idx
        Index of the vessel in ``fleet.vessels``; it groups the retrofits per vessel
        in the transfer.
    increment
        Vessels at a retrofit cycle, split off their cohort, whose ``technology_mix``
        the apply step replaces. Holding it is safe: the split's parts join back after
        the apply step, and the transfer reads only the parts' counts, which the join
        leaves.
    shares
        Share of the increment's vessels retrofitted with each technology, fraction;
        the cap reconciliation scales it in place.
    annual_costs
        Levelized charge of each technology over the remaining lifetime of the
        vessels, in currency/year per vessel retrofitted.
    """

    vessel_idx: int
    increment: VesselIncrement
    shares: FloatArray
    annual_costs: FloatArray


def perform_technology_installation(
    fleet: Fleet, timeline: FloatArray, time_step: float, idx: int
) -> None:
    """
    Install technologies on the fleet's newbuilds and existing vessels.

    Runs the phases described in the module docstring.

    Parameters
    ----------
    fleet
        Fleet whose vessels install technologies.
    timeline
        Simulation timeline, in years.
    time_step
        Current time-step size, in years.
    idx
        Current time-step index.
    """
    # a fleet with technologies always has a technology sensitivity, as its
    # requirements check enforces
    technology_sensitivity = fleet.technology_sensitivity
    if not fleet.technologies or technology_sensitivity is None:
        return

    time = timeline[idx]
    effects = build_technology_effects(fleet.technologies)

    # the fleet count before newbuilds is the denominator of both the retrofit and the
    # newbuild technology caps
    total_count = get_total_count(fleet)
    sensitivity = technology_sensitivity.get()

    retrofits = []
    splits = []

    for v, vessel in enumerate(fleet.vessels):
        basis = _extract_adoption_basis(fleet, v, effects, sensitivity, timeline, idx)
        split = split_at_cycle(fleet, v, time, time_step, minimum_age=0.0)
        lifetime = vessel.lifetime.get()

        cost_flows = build_technology_cost_flows(fleet, lifetime, time)
        newbuild = _calculate_target_mix(basis, lifetime, cost_flows)

        fleet.newbuild_technology_mix[v] = newbuild
        retrofits += _propose_retrofits(fleet, basis, split, time)
        splits.append(split)

    _reconcile_retrofit_technology_caps(fleet, retrofits, time_step, total_count)
    _apply_retrofits(retrofits)
    rejoin_unchanged(fleet, splits)

    _transfer_retrofit_uptake(fleet, retrofits, idx)

    # transfer the fleet-average carried technology charge before speed management
    # and the cargo charter read it later in the same timestep
    transfer_technology_charter_rate(fleet, idx)


def _extract_adoption_basis(
    fleet: Fleet,
    vessel_idx: int,
    effects: TechnologyEffects,
    sensitivity: float,
    timeline: FloatArray,
    idx: int,
) -> _AdoptionBasis:
    """
    Bundle the per-vessel invariants of one technology-adoption pass.

    Parameters
    ----------
    fleet
        Fleet owning the vessel.
    vessel_idx
        Index of the vessel type the basis is built for in `fleet.vessels`.
    effects
        Effects of the fleet's technologies.
    sensitivity
        Odds ratio of the adoption choice.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    _AdoptionBasis
        The basis bundle.
    """
    vessel = fleet.vessels[vessel_idx]

    technology_rate = fleet.technology_cost_of_capital
    vessel_rate = vessel.cost_of_capital.get()
    discount_rate = vessel_rate if technology_rate is None else technology_rate.get()

    savings = _calculate_technology_savings(fleet, vessel_idx, effects, timeline, idx)

    return _AdoptionBasis(vessel, vessel_idx, savings, discount_rate, sensitivity)


def _calculate_technology_savings(
    fleet: Fleet,
    vessel_idx: int,
    effects: TechnologyEffects,
    timeline: FloatArray,
    idx: int,
) -> list[FloatArray]:
    """
    Calculate each technology's marginal saving over the vessel lifetime.

    A technology is valued on the vessel type's average mix, the point nearest the
    energy the expected bunkering was solved with, where its shadow prices hold. A
    newbuild carrying more of the other technologies than that average is thereby
    valued slightly high, as a technology saves less on what more of the others
    leave. A vessel type without vessels is valued at the mix without any technology.

    The saving is sampled at the start of each year from the decision time; the last
    partial year is prorated, as the technology cost flows are.

    Parameters
    ----------
    fleet
        Fleet owning the vessel.
    vessel_idx
        Index of the vessel type in `fleet.vessels`.
    effects
        Effects of the fleet's technologies.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    list[FloatArray]
        Saving flow of each technology, in currency/year.
    """
    vessel = fleet.vessels[vessel_idx]
    lifetime = vessel.lifetime.get()
    forward = np.s_[idx:]
    legs = bind_conditions_to_legs(vessel.route)

    time = timeline[idx]
    times = timeline[forward]
    flows = build_operating_flows(lead_time=0.0, lifetime=lifetime, time_initial=time)
    year_starts, operating_flow = flows

    mix = calculate_average_mix(fleet, vessel_idx)
    savings = []

    for technology_idx in range(mix.size):
        saving = calculate_marginal_technology_saving(
            vessel, legs, effects, mix, technology_idx, forward
        )
        yearly_saving = np.interp(year_starts, times, saving)
        savings.append(yearly_saving * operating_flow)

    return savings


def _calculate_target_mix(
    basis: _AdoptionBasis, horizon: float, cost_flows: list[FloatArray]
) -> FloatArray:
    """
    Calculate the share of a vessel type's vessels each technology pays back for.

    The present value of what a technology saves over the horizon it would serve is
    weighed against the present value of what it costs over the same years. The
    shares are the mix a newbuild is built with, and the mix a retrofit closes the
    gap to.

    Parameters
    ----------
    basis
        Per-vessel invariants of the adoption pass.
    horizon
        Time the installation serves, in years: the vessel lifetime for a newbuild,
        the remaining lifetime for a retrofit.
    cost_flows
        Cost flow of each technology over the horizon, in currency/year.

    Returns
    -------
    FloatArray
        Share of the vessels each technology pays back for, fraction.
    """
    lifetime = basis.vessel.lifetime.get()
    discount_rate = basis.discount_rate

    savings = []
    for flow in basis.savings:
        kept = trim_flow_to_window(flow, lifetime, horizon)
        savings.append(calculate_net_present_value(kept, discount_rate))

    costs = calculate_technology_costs(cost_flows, discount_rate)

    return calculate_adoption_shares(np.array(savings), costs, basis.sensitivity)


def _propose_retrofits(
    fleet: Fleet, basis: _AdoptionBasis, split: CycleSplit, time: float
) -> list[_Retrofit]:
    """
    Propose the uncapped retrofits of a vessel type's vessels at a retrofit cycle.

    The vessels retrofit the gap between the share a technology pays back for over
    their remaining lifetime and the share already carrying it, and none where more
    of them carry it already. The increments are the parts of the vessel's increments
    at a retrofit cycle, so that a retrofit acts on their vessels alone. The
    reconciliation downstream scales the retrofits to the per-technology caps.

    Parameters
    ----------
    fleet
        Fleet owning the vessel.
    basis
        Per-vessel invariants of the adoption pass.
    split
        The vessel's increments split at their retrofit cycles.
    time
        Current time, in years.

    Returns
    -------
    list[_Retrofit]
        The retrofits of each increment at a cycle with lifetime left.
    """
    vessel = basis.vessel
    lifetime = vessel.lifetime.get()

    retrofits = []

    for increment in split.at_cycle:
        # a retrofit is amortized over the years the vessels at the cycle still serve,
        # none for a part within rounding of the lifetime
        remaining = float(subtract(lifetime, increment.mean_age(time)))
        if remaining <= 0.0:
            continue

        cost_flows = build_technology_cost_flows(fleet, remaining, time)
        target = _calculate_target_mix(basis, remaining, cost_flows)
        gap = drop_negligible(target - increment.technology_mix, 1.0)
        shares = np.maximum(gap, 0.0)
        costs = calculate_technology_charter_rates(cost_flows, vessel, remaining)

        retrofits.append(_Retrofit(basis.vessel_idx, increment, shares, costs))

    return retrofits


def _reconcile_retrofit_technology_caps(
    fleet: Fleet, retrofits: list[_Retrofit], time_step: float, total_count: float
) -> None:
    """
    Scale the retrofits of each technology to its cap.

    The vessels retrofitted with a technology this time-step must not exceed
    `limit * total_count * time_step` (see `_calculate_cap_scales`). A capped
    retrofit leaves part of the gap open, so its vessels' cohort tries again at its
    next cycle.

    Parameters
    ----------
    fleet
        Fleet whose retrofit caps are enforced.
    retrofits
        Output of `_propose_retrofits`; each retrofit's `shares` is scaled in place
        where a technology has a binding cap.
    time_step
        Current time-step size, in years.
    total_count
        Number of vessels in the fleet before newbuilds.
    """
    installs = np.zeros(len(fleet.technologies))
    for retrofit in retrofits:
        installs += retrofit.increment.count * retrofit.shares

    limits = fleet.retrofit_technology_limits
    scales = _calculate_cap_scales(fleet, limits, installs, time_step, total_count)

    for retrofit in retrofits:
        retrofit.shares *= scales


def reconcile_newbuild_technology_caps(
    fleet: Fleet, newbuilds: FloatArray, time_step: float, total_count: float
) -> None:
    """
    Scale `fleet.newbuild_technology_mix` to the per-technology caps.

    The newbuilds carrying a technology this time-step must not exceed
    `limit * total_count * time_step` (see `_calculate_cap_scales`). A capped
    technology is scaled on the newbuilds of every vessel type alike.

    Parameters
    ----------
    fleet
        Fleet whose newbuild caps are enforced.
    newbuilds
        Newbuilds of each vessel type this time-step, in vessels; they weight each
        vessel's contribution to the installs.
    time_step
        Current time-step size, in years.
    total_count
        Number of vessels in the fleet before newbuilds.
    """
    mixes = fleet.newbuild_technology_mix

    installs = np.zeros(len(fleet.technologies))
    for mix, count in zip(mixes, newbuilds, strict=True):
        installs += count * mix

    limits = fleet.newbuild_technology_limits
    scales = _calculate_cap_scales(fleet, limits, installs, time_step, total_count)

    # new arrays, as a newbuild cohort holds the mix it was built with
    fleet.newbuild_technology_mix = [mix * scales for mix in mixes]


def _calculate_cap_scales(
    fleet: Fleet,
    limits: dict[str, ForecastInput],
    installs: FloatArray,
    time_step: float,
    total_count: float,
) -> FloatArray:
    """
    Calculate the factor that scales the installs of each technology to its cap.

    The installs of a technology this time-step must not exceed
    `limit * total_count * time_step`. Each technology is scaled on its own, whatever
    the caps of the others. A fleet without vessels before newbuilds has no caps to
    enforce.

    Parameters
    ----------
    fleet
        Fleet whose technologies are capped.
    limits
        Yearly cap of each technology as a share of the fleet, fraction.
    installs
        Vessels installing each technology this time-step, before the caps.
    time_step
        Current time-step size, in years.
    total_count
        Number of vessels in the fleet before newbuilds.

    Returns
    -------
    FloatArray
        Factor on the installs of each technology, fraction: 1 where the cap does
        not bind.
    """
    if total_count <= 0.0:
        return np.ones_like(installs)

    budget = total_count * time_step
    caps = [limits[technology.name].get() * budget for technology in fleet.technologies]

    return np.minimum(divide_nonzero(caps, installs, default=1.0), 1.0)


def _apply_retrofits(retrofits: list[_Retrofit]) -> None:
    """
    Add each retrofit's shares to the technology mix its increment carries.

    Each retrofitted share also adds its levelized retrofit charge to the increment's
    carried `technology_charter_rate`, so the retrofit cost is recovered as a constant
    yearly charge over the remaining vessel lifetime it was levelized against.

    Parameters
    ----------
    retrofits
        Reconciled retrofits.
    """
    for retrofit in retrofits:
        increment = retrofit.increment
        charge = float(np.dot(retrofit.shares, retrofit.annual_costs))

        # a new array, as the parts split off one cohort share its mix; the sum of a
        # share and its gap to 1 can pass 1 by a rounding residual
        mix = np.minimum(increment.technology_mix + retrofit.shares, 1.0)

        increment.technology_mix = mix
        increment.technology_charter_rate += charge


def _transfer_retrofit_uptake(
    fleet: Fleet, retrofits: list[_Retrofit], idx: int
) -> None:
    """
    Write each (vessel, technology) retrofit count to the results.

    The stored value, laid out as the fleet results' technology uptake, is the share
    of the vessel type's existing fleet that retrofitted to the technology this
    time-step, which the results file divides by the step length into a share per
    year, as `set_retrofit_technology_limit` is given.

    Parameters
    ----------
    fleet
        Fleet whose retrofit uptake is recorded.
    retrofits
        Reconciled and applied retrofits.
    idx
        Current time-step index.
    """
    if not retrofits:
        return

    retrofitted = np.zeros((len(fleet.vessels), len(fleet.technologies)))
    for retrofit in retrofits:
        v = retrofit.vessel_idx
        retrofitted[v] += retrofit.increment.count * retrofit.shares

    counts = np.array(get_counts(fleet))
    shares = divide_nonzero(retrofitted, counts[:, np.newaxis])
    uptake = fleet.results.retrofit_technology_uptake

    for v, vessel in enumerate(fleet.vessels):
        for i, technology in enumerate(fleet.technologies):
            uptake[vessel.name, technology.name][idx] = shares[v, i]


def transfer_technology_charter_rate(fleet: Fleet, idx: int) -> None:
    """
    Transfer the fleet-average carried charge to each vessel's expectation and results.

    The average is the count-weighted mean of the per-increment carried charges,
    currency/year per vessel. It feeds speed management and the investment freight
    rate within the same time-step, as both run after technology installation, and
    the results keeps it as the realized series the instantaneous freight rate is
    post-processed from.

    Parameters
    ----------
    fleet
        Fleet whose carried charges are aggregated.
    idx
        Current time-step index.
    """
    for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
        total = 0.0
        weight = 0.0
        for increment in increments:
            total += increment.count * increment.technology_charter_rate
            weight += increment.count

        average = float(divide_nonzero(total, weight))

        vessel.expectation.technology_charter_rate[idx] = average
        vessel.results.technology_cost[idx] = average
