# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that hold a year's speed within its limit of the year before."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._moved_work import get_moved_work
from navigate.util import DAYS_PER_YEAR

if TYPE_CHECKING:
    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._solver import Terms
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


def add_speed_change_constraints(
    alg: BunkerAlgorithm, previous: YearBlock, block: YearBlock
) -> None:
    r"""
    Add the constraints that hold a year's speed within its limit of the year before.

    The speed of a vessel type's year is the mean speed of its work, linear in the
    work moved (_moved_work), with the mean speed of the operating point's work

        \mu_op = \sum_k o_k C_k \mu_k / C_op

    The speed is a vessel's: the type's vessels share the work a year moves, so a
    year's speed moves from the operating point's by \sum_k c_k w_{k,j} / n_j, with
    c_k = (\mu_k - \mu_op) / D the change of a vessel's speed per day of its work
    moved to bin k and n_j the type's count in year j. The operating point is the
    same in every year, so two years compare whichever bins each may sail. The rows
    hold the type's moved work of year j against that of the year before, j - 1,
    brought to year j's count, so that the count scales their right-hand sides as in
    the type's other rows (vessel index omitted):

        \sum_k c_k w_{k,j} - (n_j / n_{j-1}) \sum_k c_k w_{k,j-1}
            <= n_j L_j (\tau_j - \tau_{j-1})
        \sum_k c_k w_{k,j} - (n_j / n_{j-1}) \sum_k c_k w_{k,j-1}
            >= -n_j L_j (\tau_j - \tau_{j-1})

    where L_j is the fleet's MaximumSpeedChange at the date \tau_j of year j, in
    knots/year, with the dates in years (_year_weights). A bin a year cannot sail has
    no w_k in the rows, and a year that can move no work has none: it sails the
    operating point's speed. The rows hold the moved-work columns of both blocks, and
    belong to the later. A vessel type has none where the later year can move no
    work, as then neither can the year before, nor where its change is unlimited.
    The first year of the LP has none: its bins lie within its change of the speed
    the time-step starts at.

    Parameters
    ----------
    alg
        The algorithm instance.
    previous
        The year block before.
    block
        The later year block.
    """
    model = alg.model
    date = alg.timeline[block.idx]
    length = date - alg.timeline[previous.idx]

    for v, vessel in block.vessels.items():
        if v not in previous.vessels:
            continue

        terms = _list_speed_terms(previous, block, vessel)
        if not terms:
            continue

        fleet = alg.fleets[vessel.fleet_assignment]
        limit = float(fleet.maximum_speed_change.get(date)) * length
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


def _list_speed_terms(previous: YearBlock, block: YearBlock, vessel: Vessel) -> Terms:
    """List the moved work of a year, and of the year before at the year's count."""
    # a year may sail every bin the year before may, so where it can move no work,
    # neither can the year before
    moved = get_moved_work(block, vessel)
    if moved is None:
        return []

    v = vessel.name
    moved_previous = get_moved_work(previous, vessel)
    changes = _calculate_speed_changes(moved.bins)
    terms: Terms = []

    for k, variable in moved.variables.items():
        terms.append((variable, changes[k]))

    # a year that can move no work sails the operating point's speed, of no terms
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
