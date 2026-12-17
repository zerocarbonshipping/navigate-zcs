# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that a vessel type moves at most its year's work to bins."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._moved_work import get_moved_work
from navigate.util import DAYS_PER_YEAR

if TYPE_CHECKING:
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_moved_work_within_year_constraints(
    alg: BunkerAlgorithm, block: YearBlock, vessel: Vessel
) -> None:
    r"""
    Add the constraint that a vessel type moves at most its year's work to bins.

    For a vessel type that can move work to speed bins (vessel index omitted):

        \sum_k w_k <= n D

    where w_k is the work the type moves to bin k, in ship-days of the operating
    point's year, n the type's count and D the days of a year (_moved_work). The
    work left at the operating point is what the constraint leaves. A type that
    cannot move work has no such constraint.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel whose constraint is added.
    """
    moved = get_moved_work(block, vessel)
    if moved is None:
        return

    v = vessel.name
    count = block.counts[v]
    rows = block.moved_work_within_year
    model = alg.model

    constraint = add_constraint(alg, block, rows, v, "<=", "moved_work_within_year")
    model.set_rhs(constraint, count * DAYS_PER_YEAR)

    for variable in moved.variables.values():
        model.set_coefficient(constraint, variable, 1.0)
