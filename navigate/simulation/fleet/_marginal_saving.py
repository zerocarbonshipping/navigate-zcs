# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
The saving of a technology on a vessel type, at the prices of the expected bunkering.

A technology is valued by what it changes in the inputs of the bunkering LP that a
vessel type's vessels set, each at its shadow price in the latest expected bunkering:
the energy each energy row of the type books, at the row's price y_r, and the
shore-power limit of each port, at the limit's price \pi^L, zero or negative.

Where the type has a last plan, the technology is valued at that plan, as the rows of
the bunkering LPs after it are booked (``booking``): on each mix group p of the plan,
at the operation \zeta_\tau the rows of year \tau are booked at
(``calculate_booked_operations``), the energy of an operation weighted bin by bin,
E(\zeta) = \sum_k \zeta_k E_k. The saving of technology i on row r of group p is the
energy of the group's mix with i on none of its vessels less that with i on all of
them,

    d^i_{p,r}(\tau) = E^{i,0}_{p,r}(\zeta_\tau) - E^{i,1}_{p,r}(\zeta_\tau)

signed, as a technology can raise another row's energy: a propulsion saving lowers
the load a power transfer draws on, and so what it moves to the electrical demand.
A retrofit that raises group p's share of i by g raises the group's own credit on
row r, C_{p,r} = E^{lag}_r - E_{p,r} at the year's operation (``booking``), by g d,
the plan's mean vessel E^{lag} held. Of the row's bounds, the need
E^{lag} - \sum_p w_p C_p falls by w_p g d, and the upper end
E^{lag} + \sum_p w_p max(0, -C_p) by as much where the group burns more than the
mean vessel, C_p < 0, by w_p g min(d, 0) where it burns as much, C_p = 0, and not at
all where it burns less. A price above zero is that of a binding need, one below
zero that of a binding upper end, so the group's value of the saving on the row, per
vessel retrofitted, is what the binding bound moves at the row's price
(``_value_row_saving``):

    rho(y, d, C) = y d             y > 0, or y < 0 and C < 0
                 = y min(d, 0)     y < 0 and C = 0
                 = 0               y < 0 and C > 0, or y = 0

with C snapped as the booking snaps it, so that a group at the mean vessel to
rounding, as the one group of a type is, is at it. The group's value of the
technology per vessel carrying it is, in year \tau,

    V^i_p = \sum_r rho(y_r, d^i_{p,r}, C_{p,r})
            - \sum_{port} \pi^L (L^{i,1}_p - L^{i,0}_p)

with L = availability_\tau potential(\zeta_\tau) the shore-power limit of a port,
which the LPs hold without a window. The type's value is the groups' weighted by
their vessels, in the plan's order, V^i = \sum_p w_p V^i_p.

It is a valuation at the plan frozen, at the latest prices: the LPs after it solve to
prices of their own, and the installation and the fleet evolution move the groups
and the operation on. Where a floor, a transfer curve or the potential's minimum
bends a group's energy between the technology off and on, d is the secant between
the two, not the slope at the group's own share.

A vessel type without a last plan is valued on its average mix, at the operating
point the time-step starts at in every year (``calculate_mix_technology_savings``):
the LPs after it book the type at its own groups, so that a change of a group moves
the mean vessel its rows are booked at.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.simulation.fleet._plan_operation import (
    calculate_booked_operations,
    calculate_mean_energy,
    calculate_sailed_operations,
    can_move_work,
    split_rows,
    stack_rows,
)
from navigate.simulation.fleet._residual_energy import calculate_mix_energies
from navigate.simulation.fleet._trip import bind_conditions_to_legs, sum_energy_per_leg
from navigate.simulation.fleet.shore_power import calculate_shore_power_limit
from navigate.util import subtract

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.expectations.last_plan import LastPlan
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._residual_energy import MixEnergies
    from navigate.simulation.fleet._technology_mix import TechnologyEffects
    from navigate.simulation.fleet.speed_range import SpeedLimits
    from navigate.util.types_ import FloatArray, FloatLike


def calculate_plan_technology_savings(
    vessel: Vessel,
    effects: TechnologyEffects,
    plan: LastPlan,
    limits: SpeedLimits,
    steps: range,
) -> FloatArray:
    """
    Calculate the saving of each technology on a vessel type at its last plan.

    It is the mean of the plan's groups' savings, weighted by their vessels (module
    docstring).

    Parameters
    ----------
    vessel
        Vessel type on which the technologies are evaluated.
    effects
        Effects of the fleet's technologies.
    plan
        Last plan of the vessel type.
    limits
        Speed limits of the vessel type at the time-step.
    steps
        Time-steps of the years evaluated, the current one first.

    Returns
    -------
    FloatArray
        Saving of each technology in each year, the technology axis first, in
        currency/year.
    """
    savings = _calculate_group_savings(vessel, effects, plan, limits, steps)
    w = np.array(plan.counts) / float(np.sum(plan.counts))

    # added in the plan's group order, which a numpy reduction may not keep
    total: FloatArray = w[0] * savings[0]

    for w_p, saving in zip(w[1:], savings[1:], strict=True):
        total = total + w_p * saving

    return total


def calculate_mix_technology_savings(
    vessel: Vessel, effects: TechnologyEffects, mix: FloatArray, steps: range
) -> FloatArray:
    """
    Calculate the saving of each technology on the vessels of a type carrying a mix.

    It values the technologies of a vessel type without a last plan (module
    docstring), at the operation the time-step starts at.

    The saving is what the mix costs less with the technology on every vessel than
    with it on none, so the technology saves on what the others of the mix leave.
    The change is valued by each input of the bunkering LP it moves, at that input's
    shadow price in the expected bunkering solve. The change of the residual energy
    is valued at the energy prices, summed at sea and in port. The change of the
    shore-power limit in each port (``calculate_shore_power_limit``) is valued at the
    price of the vessel's limit there.

    The shadow prices hold at the energy and limits the expected bunkering was solved
    with, those of the vessel type's own mix: the further a mix lies from it, the less
    the prices say about the saving. Shore-power capacity is undervalued where the
    vessel's limit already covers its whole electrical demand in a port, which takes
    an availability of 1 and enough capacity on every vessel of the type: a GJ more
    of limit then saves nothing, and its price is zero.

    Parameters
    ----------
    vessel
        Vessel type on which the technologies are evaluated.
    effects
        Effects of the fleet's technologies.
    mix
        Share of the vessels carrying each technology, fraction.
    steps
        Time-steps of the years evaluated, the current one first.

    Returns
    -------
    FloatArray
        Saving of each technology in each year, the technology axis first, in
        currency/year.
    """
    expectation = vessel.expectation
    forward = slice(steps.start, steps.stop)

    switched, potential = _calculate_switched_energies(vessel, effects, mix, forward)
    limit = calculate_shore_power_limit(vessel, potential, forward)

    y = stack_rows(
        expectation.energy_conservation_pi_sea.at[forward],
        expectation.energy_conservation_pi_port.at[forward],
    )
    d = switched[:, 0] - switched[:, 1]
    values = y[:, np.newaxis] * d

    return _sum_savings(vessel, values, limit, forward)


def _calculate_group_savings(
    vessel: Vessel,
    effects: TechnologyEffects,
    plan: LastPlan,
    limits: SpeedLimits,
    steps: range,
) -> FloatArray:
    """
    Calculate the saving of each technology on each group of a type's last plan.

    Parameters
    ----------
    vessel
        Vessel type on which the technologies are evaluated.
    effects
        Effects of the fleet's technologies.
    plan
        Last plan of the vessel type.
    limits
        Speed limits of the vessel type at the time-step.
    steps
        Time-steps of the years evaluated, the current one first.

    Returns
    -------
    FloatArray
        Saving per vessel carrying each technology, V^i_p, per group, technology and
        year, in currency/year.
    """
    expectation = vessel.expectation
    forward = slice(steps.start, steps.stop)

    energies = _calculate_plan_energies(vessel, effects, plan, limits, steps)
    limit = calculate_shore_power_limit(vessel, energies.potential, forward)

    y = stack_rows(
        expectation.energy_conservation_pi_sea.at[forward],
        expectation.energy_conservation_pi_port.at[forward],
    )
    d = energies.switched[:, 0] - energies.switched[:, 1]
    own_credits = energies.own_credits[:, :, np.newaxis]
    values = _value_row_saving(y[:, np.newaxis, np.newaxis], d, own_credits)

    return _sum_savings(vessel, values, limit, forward)


class _PlanEnergies(NamedTuple):
    """
    The energies of a last plan's groups at the operation each year is booked at.

    Attributes
    ----------
    switched
        Residual energy of each group's mix with each technology on none of its
        vessels, then on all of them, E^{i,0} and E^{i,1}, per energy row
        (``stack_rows``), off and on, group, technology and year, in GJ/year.
    potential
        Shore-power potential of the same mixes, per port, off and on, group,
        technology and year, in GJ/year.
    own_credits
        Own credit of each group, C_p, the plan's mean vessel's energy less the
        group's, snapped by ``subtract``, per row, group and year, in GJ/year.
    """

    switched: FloatArray
    potential: FloatArray
    own_credits: FloatArray


def _calculate_plan_energies(
    vessel: Vessel,
    effects: TechnologyEffects,
    plan: LastPlan,
    limits: SpeedLimits,
    steps: range,
) -> _PlanEnergies:
    """
    Calculate the energies of a last plan's groups at each year's booked operation.

    The groups' mixes are evaluated with the mixes switched off and on, as they mostly
    carry the same states.

    Parameters
    ----------
    vessel
        Vessel type on which the technologies are evaluated.
    effects
        Effects of the fleet's technologies.
    plan
        Last plan of the vessel type.
    limits
        Speed limits of the vessel type at the time-step.
    steps
        Time-steps of the years evaluated, the current one first.

    Returns
    -------
    _PlanEnergies
        The switched energies and potentials, and the groups' own credits.
    """
    moves_work = can_move_work(vessel.expectation.speed_bins, steps)
    zeta = calculate_booked_operations(plan, moves_work, steps)
    sailed = np.any(zeta > 0.0, axis=0)

    operations = calculate_sailed_operations(vessel, limits, plan, sailed, steps.start)
    mixes = _switch_technologies(plan.mixes)
    switched_mixes = slice(len(mixes))
    groups = range(len(mixes), len(mixes) + len(plan.mixes))

    energies = calculate_mix_energies(
        vessel,
        effects,
        [*mixes, *plan.mixes],
        operations.sea,
        operations.port,
        operations.times_sea,
        operations.times_port,
    )
    energy_k, potential_k = _stack_mix_energies(vessel, energies)
    e_lag_k = calculate_mean_energy(vessel, energies, groups, plan.counts)

    # the energy of a year is its operations' energies weighted bin by bin
    zeta_sailed = zeta[:, sailed].T
    energy = energy_k @ zeta_sailed
    potential = potential_k[:, switched_mixes] @ zeta_sailed
    e_lag = e_lag_k @ zeta_sailed

    shape = (2, len(plan.mixes), plan.mixes[0].size, len(steps))
    rows, ports = energy.shape[0], potential.shape[0]

    return _PlanEnergies(
        switched=np.reshape(energy[:, switched_mixes], (rows, *shape)),
        potential=np.reshape(potential, (ports, *shape)),
        own_credits=subtract(e_lag[:, np.newaxis], energy[:, groups.start :]),
    )


def _calculate_switched_energies(
    vessel: Vessel, effects: TechnologyEffects, mix: FloatArray, idx: slice
) -> tuple[FloatArray, FloatArray]:
    """
    Calculate the energies of a mix switched off and on, at the operation of each year.

    Parameters
    ----------
    vessel
        Vessel type on which the technologies are evaluated.
    effects
        Effects of the fleet's technologies.
    mix
        Share of the vessels carrying each technology, fraction.
    idx
        Time-steps of the years evaluated.

    Returns
    -------
    FloatArray
        Residual energy of the mix with each technology on none of its vessels, then
        on all of them, per energy row (``stack_rows``), off and on, technology and
        year, in GJ/year.
    FloatArray
        Shore-power potential of the same mixes, per port, off and on, technology and
        year, in GJ/year.
    """
    expectation = vessel.expectation

    sea = expectation.operational_energy_sea_condition.at[idx]
    port = expectation.operational_energy_port.at[idx]

    demand_sea = {key: np.asarray(value) for key, value in sea.items()}
    demand_port = {key: np.asarray(value) for key, value in port.items()}
    times_sea = np.asarray(expectation.time_sea_condition.at[idx])
    times_port = np.asarray(expectation.time_port.at[idx])

    energies = calculate_mix_energies(
        vessel,
        effects,
        _switch_technologies([mix]),
        demand_sea,
        demand_port,
        times_sea,
        times_port,
    )
    energy, potential = _stack_mix_energies(vessel, energies)

    shape = (2, mix.size, times_sea.shape[-1])
    rows, ports = energy.shape[0], potential.shape[0]

    return np.reshape(energy, (rows, *shape)), np.reshape(potential, (ports, *shape))


def _switch_technologies(mixes: Sequence[FloatArray]) -> list[FloatArray]:
    """
    Switch each technology of each mix off, then on, on all the mix's vessels.

    Parameters
    ----------
    mixes
        Share of the vessels of each group carrying each technology, fraction.

    Returns
    -------
    list[FloatArray]
        The mixes, each technology at 0 in each group's mix, then each at 1, in the
        order of the groups and, within a group, of the technologies.
    """
    switched = []

    for share in (0.0, 1.0):
        for mix in mixes:
            for technology_idx in range(mix.size):
                state = mix.copy()
                state[technology_idx] = share
                switched.append(state)

    return switched


def _stack_mix_energies(
    vessel: Vessel, energies: MixEnergies
) -> tuple[FloatArray, FloatArray]:
    """
    Stack the energy and potential of each mix evaluated, per row and per port.

    Parameters
    ----------
    vessel
        Vessel type of the mixes.
    energies
        Energies of the mixes at a stack of operations.

    Returns
    -------
    FloatArray
        Residual energy per energy row (``stack_rows``), mix and operation, in
        GJ/year.
    FloatArray
        Shore-power potential per port, mix and operation, in GJ/year.
    """
    condition_legs = bind_conditions_to_legs(vessel.route)
    sea, port, potential = energies.average_each()
    energy = stack_rows(sum_energy_per_leg(condition_legs, sea), port)

    # contiguous with the mix axis second: matmul may add in another order on a view
    return (
        np.ascontiguousarray(np.moveaxis(energy, -1, 1)),
        np.ascontiguousarray(np.moveaxis(potential, -1, 1)),
    )


def _value_row_saving(y: FloatArray, d: FloatArray, credit: FloatArray) -> FloatArray:
    """
    Value a group's saving on an energy row by what it moves of the bound that binds.

    The bound is the row's need where its price is above zero, and its upper end
    where the price is below (module docstring).

    Parameters
    ----------
    y
        Price of the row, in currency/GJ.
    d
        Saving of the technology per vessel of the group carrying it, signed, in
        GJ/year.
    credit
        Own credit of the group on the row, C, in GJ/year, snapped as the booking
        snaps it.

    Returns
    -------
    FloatArray
        Value of the saving per vessel carrying the technology, rho(y, d, C), in the
        broadcast shape of the inputs, in currency/year.
    """
    # below zero the price is the upper end's: a group burning more than the plan's
    # mean vessel moves it by the whole saving, one burning as much only by a rise of
    # its energy, and one burning less not at all
    upper = np.select([credit < 0.0, credit == 0.0], [d, np.minimum(d, 0.0)], 0.0)
    return y * np.where(y > 0.0, d, upper)


def _sum_savings(
    vessel: Vessel, values: FloatArray, limit: Sequence[FloatArray], idx: slice
) -> FloatArray:
    """
    Sum what a saving is worth on a vessel type's energy rows and shore-power limits.

    Parameters
    ----------
    vessel
        Vessel type on which the technologies are evaluated.
    values
        Value of the saving on each energy row (``stack_rows``), the row axis first, in
        currency/year.
    limit
        Shore-power limit per port, off and on on its first axis, in GJ/year.
    idx
        Time-steps of the years evaluated.

    Returns
    -------
    FloatArray
        Value of the saving, in the shape of a row's values, in currency/year.
    """
    legs = len(vessel.route.get_legs())
    price_limit = vessel.expectation.shore_power_limit_pi_port.at[idx]

    sea, port = split_rows(values, legs)
    limit_off = [limit_port[0] for limit_port in limit]
    limit_on = [limit_port[1] for limit_port in limit]

    # added as three subtotals: the rows at sea, then those in port, then the limits
    saving_sea = _sum_rows(sea)
    saving_port = _sum_rows(port)
    saving_limit = _sum_limit_savings(limit_on, limit_off, price_limit)

    return np.asarray(saving_sea + saving_port + saving_limit)


def _sum_rows(values: Mapping[EnergyDemandID, FloatArray]) -> FloatLike:
    """Sum values per energy demand type and leg or port, in order (``split_rows``)."""
    total: FloatLike = 0.0

    for rows in values.values():
        for value in rows:
            total = total + value

    return total


def _sum_limit_savings(
    limits: Sequence[FloatArray],
    baselines: Sequence[FloatArray],
    prices: Sequence[FloatArray],
) -> FloatLike:
    """
    Sum the cost saved by moving each port's shore-power limit from its baseline.

    The price of a limit is its shadow price in the expected bunkering solve, a
    change of the cost per GJ the limit rises by, zero or negative, so a limit saves
    the negative of its price per GJ.

    Parameters
    ----------
    limits
        Shore-power limit per port, in GJ/year.
    baselines
        Baseline shore-power limit per port, in GJ/year.
    prices
        Price of the shore-power limit per port, in currency/GJ.

    Returns
    -------
    FloatLike
        Cost saved, in currency/year.
    """
    saving: FloatLike = 0.0

    for limit, baseline, price in zip(limits, baselines, prices, strict=True):
        saving -= price * (limit - baseline)

    return saving
