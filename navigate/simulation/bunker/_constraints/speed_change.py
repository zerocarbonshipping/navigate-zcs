# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the rows that hold a held date's speed within its limit of the one before."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._moved_work import get_moved_work
from navigate.util import DAYS_PER_YEAR

if TYPE_CHECKING:
    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._solver import Terms
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


def add_speed_change_constraints(
    alg: BunkerAlgorithm, previous: DateBlock, block: DateBlock
) -> None:
    r"""
    Add the rows that hold a held date's speed within its limit of the one before.

    The speed of a vessel type at held date j is the mean speed of its work, linear
    in the work moved (_moved_work), with the mean speed of the operating point's work

        \mu_op = \sum_k o_k C_k \mu_k / C_op

    The speed is a vessel's: the type's vessels share the work a block moves, so the
    speed at j moves from the operating point's by \sum_k c_k w_{k,j} / n_j, with
    c_k = (\mu_k - \mu_op) / D the change of a vessel's speed per day of its work
    moved to bin k and n_j the type's count at j. The operating point is the same at
    every held date, so two blocks compare whichever bins each may sail. The rows
    hold the type's moved work at j against that at the held date before, j^-,
    brought to j's count, so that the count scales their right-hand sides as in the
    type's other rows (vessel index omitted):

        \sum_k c_k w_{k,j} - (n_j / n_{j^-}) \sum_k c_k w_{k,j^-} <= n_j R_j
        \sum_k c_k w_{k,j} - (n_j / n_{j^-}) \sum_k c_k w_{k,j^-} >= -n_j R_j

    where R_j, in knots, is the change the fleet's MaximumSpeedChange allows over
    the gap \Delta_j of block j: the limit at the date of each time step of the gap
    times the step's length, summed, as the reach of the speed bins sums them
    (``calculate_reaches`` in navigate.simulation.fleet). A bin a block cannot sail
    has no w_k in the rows, and a block that can move no work has none: it sails the
    operating point's speed. The rows hold the moved-work columns of both blocks,
    and belong to the later. A vessel type has none where the later block can move
    no work, as then neither can the block before, nor where its change is
    unlimited. The first block of the LP has none: its bins lie within its change of
    the speed the time-step starts at.

    Parameters
    ----------
    alg
        The algorithm instance.
    previous
        The date block before.
    block
        The later date block.
    """
    model = alg.model

    for v, vessel in block.vessels.items():
        if v not in previous.vessels:
            continue

        terms = _list_speed_terms(previous, block, vessel)
        if not terms:
            continue

        fleet = alg.fleets[vessel.fleet_assignment]
        limit = _calculate_speed_reach(fleet, alg.timeline, previous.idx, block.idx)
        if not math.isfinite(limit):
            continue

        count = block.counts[v]
        rise = add_constraint(alg, block, block.speed_rise, v, "<=", "speed_rise")
        fall = add_constraint(alg, block, block.speed_fall, v, ">=", "speed_fall")
        model.set_rhs(rise, count * limit)
        model.set_rhs(fall, -count * limit)

        for constraint in (rise, fall):
            for variable, coefficient in terms:
                model.set_coefficient(constraint, variable, coefficient)


def _calculate_speed_reach(
    fleet: Fleet, timeline: FloatArray, previous_idx: int, idx: int
) -> float:
    """
    Calculate the change a fleet's mean speed may make over the gap of a held date.

    Parameters
    ----------
    fleet
        Fleet whose vessels' speeds change.
    timeline
        Simulation timeline, in years.
    previous_idx
        Index of the time step of the held date before, where the gap starts.
    idx
        Index of the time step of the held date, where the gap ends.

    Returns
    -------
    float
        The change, up or down, in knots.
    """
    reach = 0.0

    for i in range(previous_idx + 1, idx + 1):
        length = timeline[i] - timeline[i - 1]
        reach += float(fleet.maximum_speed_change.get(timeline[i])) * length

    return reach


def _list_speed_terms(previous: DateBlock, block: DateBlock, vessel: Vessel) -> Terms:
    """List the moved work of a block, and of the block before at the block's count."""
    # a block may sail every bin the block before may, so where it can move no work,
    # neither can the block before
    moved = get_moved_work(block, vessel)
    if moved is None:
        return []

    v = vessel.name
    moved_previous = get_moved_work(previous, vessel)
    changes = _calculate_speed_changes(moved.bins)
    terms: Terms = []

    for k, variable in moved.variables.items():
        terms.append((variable, changes[k]))

    # a block that can move no work sails the operating point's speed, of no terms
    if moved_previous is not None:
        ratio = block.counts[v] / previous.counts[v]

        for k, variable in moved_previous.variables.items():
            terms.append((variable, -ratio * changes[k]))

    return terms


def _calculate_speed_changes(bins: SpeedBins) -> FloatArray:
    """Calculate the change of the speed per day moved to each bin, in knots/day."""
    work_op = bins.operating_shares * bins.cargo_miles
    speed_op = work_op @ bins.speed_mean / work_op.sum()
    changes: FloatArray = (bins.speed_mean - speed_op) / DAYS_PER_YEAR
    return changes
