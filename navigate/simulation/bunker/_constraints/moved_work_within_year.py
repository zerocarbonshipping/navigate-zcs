# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Update the constraints that a vessel type moves at most its year's work to bins."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import get_constraint
from navigate.simulation.bunker._moved_work import (
    get_moved_work,
    set_moved_work_coefficient,
)
from navigate.util import DAYS_PER_YEAR

if TYPE_CHECKING:
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def update_moved_work_within_year_constraints(
    alg: BunkerAlgorithm, vessel: Vessel
) -> None:
    r"""
    Update the constraint that a vessel type moves at most its year's work to bins.

    For a vessel type that can move work to speed bins (vessel index omitted):

        \sum_k w_k <= D

    where w_k is the work moved to bin k, in days of the operating point's year, and
    D the days of a year (_moved_work). The work left at the operating point is what
    the constraint leaves. A type that cannot move work has no such constraint.

    Parameters
    ----------
    alg
        The algorithm instance.
    vessel
        Vessel whose constraint is updated.
    """
    moved = get_moved_work(alg, vessel)
    if moved is None:
        return

    constraint = get_constraint(
        alg, alg.moved_work_within_year, vessel.name, "<=", "moved_work_within_year"
    )
    alg.model.set_rhs(constraint, DAYS_PER_YEAR)

    for variable in moved.variables.values():
        set_moved_work_coefficient(alg, constraint, variable, 1.0)
