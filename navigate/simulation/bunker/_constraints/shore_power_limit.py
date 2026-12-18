# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that the shore power drawn at each port fits its limit."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import EnergyDemandID
from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._moved_work import (
    get_moved_work,
    set_moved_work_coefficients,
)

if TYPE_CHECKING:
    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


def add_shore_power_limit_constraints(
    alg: BunkerAlgorithm, block: DateBlock, vessel: Vessel
) -> None:
    r"""
    Add the constraints that the shore power drawn at each port fits its limit.

    For each port p where the vessel has a shore-power variable (vessel index
    omitted):

        s_p <= n L_p

    where s is the shore power the type's vessels draw in GJ/year, n the type's
    count and L the most a vessel can take there, by the port's availability and the
    vessel's shore-power capacity, in GJ/year. A vessel type that can move work to
    speed bins takes the moved work's terms on the left-hand side, so that the limit
    is that of the mix of its operating point and its bins; L stays the operating
    point's (_moved_work). Its dual, zero or negative, is the change of the cost per
    GJ more of limit (dual_solution). A vessel without capacity has the constraint
    too, at a limit of zero, so that the capacity it lacks has a price.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    vessel
        Vessel whose constraints are added.
    """
    v = vessel.name
    route = vessel.route
    count = block.counts[v]
    limits = vessel.expectation.shore_power_limit_port.at[block.idx]
    moved = get_moved_work(block, vessel)

    rows = block.shore_power_limit
    shore_power = block.shore_power
    model = alg.model

    for p, limit in enumerate(limits):
        key = (v, p)
        if key not in shore_power:
            continue

        constraint = add_constraint(
            alg, block, rows, key, "<=", "shore_power_limit", route
        )
        model.set_rhs(constraint, count * limit)
        model.set_coefficient(constraint, shore_power[key], 1.0)

        if moved is not None:
            limit_bins = _calculate_limit_bins(vessel, moved.bins, p, block.idx)
            set_moved_work_coefficients(model, constraint, moved, limit_bins, limit)


def _calculate_limit_bins(
    vessel: Vessel, bins: SpeedBins, p: int, idx: int
) -> FloatArray:
    """
    Calculate the shore-power limit of each speed bin of a vessel at a stop.

    The limit is the port's availability times the bin's shore-power potential, as
    the fleet forms the operating point's (``calculate_shore_power_limit`` in
    navigate.simulation.fleet). The fleet stores the bins' potentials and not
    their limits, so the bunker, which reads them, derives the limits
    (ARCHITECTURE.md, Data-flow invariants).

    Parameters
    ----------
    vessel
        Vessel calling at the port.
    bins
        Speed bins of the vessel.
    p
        Stop index of the port on the vessel's route.
    idx
        Time-step index the availability is read at.

    Returns
    -------
    FloatArray
        Shore-power limit of each bin, in GJ/year.
    """
    port = vessel.route.ports[p]
    availability = port.expectation.shore_power_availability[idx]

    limits: FloatArray = availability * bins.shore_power_potential_port[p]
    return limits


def can_draw_shore_power(vessel: Vessel, p: int, idx: int) -> bool:
    """
    Check whether a vessel can draw shore power at a stop of its route.

    It can where the port offers shore power and the vessel has an electrical demand
    there. The vessel's shore-power capacity plays no part: its limit holds the
    vessel to it.

    The port offers shore power where its availability is positive at any time-step,
    not only at the given one. At a step without availability the vessel so keeps
    its shore power with a limit of zero, whose price says what a GJ more of limit
    there would save, as at a step with availability (dual_solution).

    The demand is that of the given step: with no demand to cover, the shore-power
    limit and the energy-conservation row bind only together, and which of the two
    carries the price is the solver's choice.

    Parameters
    ----------
    vessel
        Vessel calling at the port.
    p
        Stop index of the port on the vessel's route.
    idx
        Time-step index the electrical demand is read at.

    Returns
    -------
    bool
        True if the port's availability is positive at any time-step and the
        vessel's electrical demand at the stop is positive at the given one.
    """
    port = vessel.route.ports[p]
    availability = port.expectation.shore_power_availability
    energy_port = vessel.expectation.energy_port[EnergyDemandID.ELECTRICAL]

    return bool(np.any(availability > 0.0) and energy_port[p][idx] > 0.0)
