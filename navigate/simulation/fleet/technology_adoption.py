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
   ``_propose_retrofit`` the uncapped retrofit of each of its increments at a
   retrofit cycle, which ``split_at_cycle`` first splits off their cohorts.
2. ``_calculate_cap_scales`` scales the retrofits of each technology to its cap.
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
    expand_to_flow,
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
    from navigate.simulation.fleet._technology_mix import TechnologyEffects
    from navigate.util.types_ import FloatArray


@dataclass
class _Valuation:
    """
    What a vessel type's technologies save, at one decision time and discount rate.

    Parameters
    ----------
    savings
        Saving of each technology in each year from the decision time, one row per
        technology, in currency/year.
    discount_rate
        Discount rate of the adoption decision: the technology cost of capital,
        falling back to the vessel's, fraction.
    odds
        Odds ratio of the adoption choice.
    time
        Decision time, in years.
    """

    savings: FloatArray
    discount_rate: float
    odds: float
    time: float


@dataclass
class _Retrofit:
    """
    The uncapped retrofit of the vessels of one increment at a retrofit cycle.

    Parameters
    ----------
    increment
        Vessels at a retrofit cycle, split off their cohort, whose ``technology_mix``
        the apply step replaces. Holding it is safe: the split's parts join back after
        the apply step.
    gap
        Share of the increment's vessels each technology pays back for beyond those
        carrying it already, fraction.
    annual_costs
        Levelized charge of each technology over the remaining lifetime of the
        vessels, in currency/year per vessel retrofitted.
    """

    increment: VesselIncrement
    gap: FloatArray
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
    sensitivity = fleet.technology_sensitivity
    if not fleet.technologies or sensitivity is None:
        return

    time = timeline[idx]
    odds = sensitivity.get()
    effects = build_technology_effects(fleet.technologies)

    # the retrofit caps are shares of the fleet before its newbuilds
    total_count = get_total_count(fleet)

    retrofits = []
    splits = []
    installs = np.zeros((len(fleet.vessels), len(fleet.technologies)))

    for v, vessel in enumerate(fleet.vessels):
        valuation = _value_technologies(fleet, v, effects, odds, timeline, idx)
        split = split_at_cycle(fleet, v, time, time_step, minimum_age=0.0)
        lifetime = vessel.lifetime.get()

        cost_flows = build_technology_cost_flows(fleet, lifetime, time)
        newbuild = _calculate_target_mix(valuation, lifetime, cost_flows)
        fleet.newbuild_technology_mix[v] = newbuild

        for increment in split.at_cycle:
            retrofit = _propose_retrofit(fleet, vessel, valuation, increment)
            if retrofit is None:
                continue

            installs[v] += increment.count * retrofit.gap
            retrofits.append(retrofit)

        splits.append(split)

    limits = fleet.retrofit_technology_limits
    scales = _calculate_cap_scales(fleet, limits, installs, time_step, total_count)

    _apply_retrofits(retrofits, scales)
    rejoin_unchanged(fleet, splits)

    _transfer_retrofit_uptake(fleet, installs * scales, idx)

    # transfer the fleet-average carried technology charge before speed management
    # and the cargo charter read it later in the same timestep
    transfer_technology_charter_rate(fleet, idx)


def _value_technologies(
    fleet: Fleet,
    vessel_idx: int,
    effects: TechnologyEffects,
    odds: float,
    timeline: FloatArray,
    idx: int,
) -> _Valuation:
    """
    Value each technology's marginal saving on a vessel type over its lifetime.

    A technology is valued on the vessel type's average mix, the point nearest the
    energy the expected bunkering was solved with, where its shadow prices hold. A
    newbuild carrying more of the other technologies than that average is thereby
    valued slightly high, as a technology saves less on what more of the others
    leave. A vessel type without vessels is valued at the mix without any technology.

    The saving is sampled at the start of each year from the decision time.

    Parameters
    ----------
    fleet
        Fleet owning the vessel.
    vessel_idx
        Index of the vessel type in `fleet.vessels`.
    effects
        Effects of the fleet's technologies.
    odds
        Odds ratio of the adoption choice.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    _Valuation
        What the vessel type's technologies save.
    """
    vessel = fleet.vessels[vessel_idx]
    lifetime = vessel.lifetime.get()
    forward = np.s_[idx:]
    legs = bind_conditions_to_legs(vessel.route)

    time = timeline[idx]
    times = timeline[forward]
    year_starts, _ = build_operating_flows(0.0, lifetime, time)

    technology_rate = fleet.technology_cost_of_capital
    vessel_rate = vessel.cost_of_capital.get()
    discount_rate = vessel_rate if technology_rate is None else technology_rate.get()

    mix = calculate_average_mix(fleet, vessel_idx)
    savings = []

    for technology_idx in range(mix.size):
        saving = calculate_marginal_technology_saving(
            vessel, legs, effects, mix, technology_idx, forward
        )
        savings.append(np.interp(year_starts, times, saving))

    return _Valuation(np.array(savings), discount_rate, odds, time)


def _calculate_target_mix(
    valuation: _Valuation, horizon: float, cost_flows: list[FloatArray]
) -> FloatArray:
    """
    Calculate the share of a vessel type's vessels each technology pays back for.

    The present value of what a technology saves over the horizon it would serve is
    weighed against the present value of what it costs over the same years, the last
    partial year prorated in both. The shares are the mix a newbuild is built with,
    and the mix a retrofit closes the gap to.

    Parameters
    ----------
    valuation
        What the vessel type's technologies save.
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
    discount_rate = valuation.discount_rate
    served = expand_to_flow(horizon, 1.0)

    savings = []
    for saving in valuation.savings:
        flow = saving[: served.size] * served
        savings.append(calculate_net_present_value(flow, discount_rate))

    costs = calculate_technology_costs(cost_flows, discount_rate)

    return calculate_adoption_shares(np.array(savings), costs, valuation.odds)


def _propose_retrofit(
    fleet: Fleet, vessel: Vessel, valuation: _Valuation, increment: VesselIncrement
) -> _Retrofit | None:
    """
    Propose the uncapped retrofit of the vessels of an increment at a retrofit cycle.

    The vessels retrofit the gap between the share a technology pays back for over
    their remaining lifetime and the share already carrying it, and none where more
    of them carry it already. The increment is a part split off its cohort at the
    cycle, so that a retrofit acts on its vessels alone.

    Parameters
    ----------
    fleet
        Fleet owning the vessel.
    vessel
        Vessel type of the increment.
    valuation
        What the vessel type's technologies save.
    increment
        Vessels at a retrofit cycle.

    Returns
    -------
    _Retrofit | None
        The retrofit, or None for vessels within rounding of their lifetime.
    """
    time = valuation.time

    # a retrofit is amortized over the years the vessels at the cycle still serve,
    # none for a part within rounding of the lifetime
    remaining = float(subtract(vessel.lifetime.get(), increment.mean_age(time)))
    if remaining <= 0.0:
        return None

    cost_flows = build_technology_cost_flows(fleet, remaining, time)
    target = _calculate_target_mix(valuation, remaining, cost_flows)
    gap = drop_negligible(target - increment.technology_mix, 1.0)
    costs = calculate_technology_charter_rates(cost_flows, vessel, remaining)

    return _Retrofit(increment, np.maximum(gap, 0.0), costs)


def reconcile_newbuild_technology_caps(
    fleet: Fleet, newbuilds: FloatArray, time_step: float, total_count: float
) -> None:
    """
    Scale `fleet.newbuild_technology_mix` to the per-technology caps, in place.

    A capped technology is scaled on the newbuilds of every vessel type alike.

    Parameters
    ----------
    fleet
        Fleet whose newbuild caps are enforced.
    newbuilds
        Newbuilds of each vessel type this time-step, in vessels.
    time_step
        Current time-step size, in years.
    total_count
        Number of vessels in the fleet before newbuilds.
    """
    mixes = fleet.newbuild_technology_mix
    installs = newbuilds[:, np.newaxis] * mixes

    limits = fleet.newbuild_technology_limits
    mixes *= _calculate_cap_scales(fleet, limits, installs, time_step, total_count)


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
        Vessels installing each technology this time-step, before the caps, one row
        per vessel type.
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
        return np.ones(len(fleet.technologies))

    budget = total_count * time_step
    caps = [limits[technology.name].get() * budget for technology in fleet.technologies]

    return np.minimum(divide_nonzero(caps, installs.sum(axis=0), default=1.0), 1.0)


def _apply_retrofits(retrofits: list[_Retrofit], scales: FloatArray) -> None:
    """
    Add each capped retrofit to the technology mix its increment carries.

    Each retrofitted share also adds its levelized retrofit charge to the increment's
    carried `technology_charter_rate`, so the retrofit cost is recovered as a constant
    yearly charge over the remaining vessel lifetime it was levelized against. A
    capped retrofit leaves part of the gap open, so its vessels' cohort tries again
    at its next cycle.

    Parameters
    ----------
    retrofits
        Uncapped retrofits.
    scales
        Factor of the caps on the retrofits of each technology, fraction.
    """
    for retrofit in retrofits:
        increment = retrofit.increment
        shares = retrofit.gap * scales
        charge = float(np.dot(shares, retrofit.annual_costs))

        # a new array, as the parts split off one cohort share its mix; the sum of a
        # share and its gap to 1 can pass 1 by a rounding residual
        mix = np.minimum(increment.technology_mix + shares, 1.0)

        increment.technology_mix = mix
        increment.technology_charter_rate += charge


def _transfer_retrofit_uptake(fleet: Fleet, retrofitted: FloatArray, idx: int) -> None:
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
    retrofitted
        Vessels retrofitted with each technology this time-step, one row per vessel
        type.
    idx
        Current time-step index.
    """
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
