# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Price the energy of the energy-conservation rows that need and deliver none."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID, SolveStatusID
from navigate.simulation.bunker._block_weights import get_period_dual
from navigate.simulation.bunker._optimize import solve_lp
from navigate.util import calculate_total_tolerance

if TYPE_CHECKING:
    from collections.abc import Mapping

    from navigate.simulation.bunker._transfer.dual_solution import (
        EnergyRow,
        RowSolution,
    )
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm

logger = logging.getLogger(__name__)


# in GJ/year per vessel: far above the solver's tolerance, so that supplying it
# costs, and far below a vessel's demands, so that it is supplied at the cost of the
# first GJ
_FIRST_DEMAND = 1.0


def find_rows_without_demand(
    alg: BunkerAlgorithm, solutions: list[RowSolution]
) -> list[EnergyRow]:
    """
    Find the energy rows of a year that need and deliver no energy at the solution.

    A row is without demand where the energy it needs and delivers
    (``calculate_row_solutions``) are both zero, within the tolerance of the vessel
    type's total (``calculate_total_tolerance`` in navigate.util): no need at the
    operating point, none either at the speed bins the type moved work to, and none
    burnt. Only the expected scope transfers energy prices, so the existing scope
    finds none.

    Parameters
    ----------
    alg
        The algorithm instance.
    solutions
        The block's energy rows at the solution (``calculate_row_solutions``).

    Returns
    -------
    list[EnergyRow]
        The rows without demand.
    """
    if alg.scope != BunkerScopeID.EXPECTED:
        return []

    rows = []

    for row, need, delivered in solutions:
        tolerance = calculate_total_tolerance(alg.options.solution_tolerance, row.count)

        if abs(need) < tolerance and delivered < tolerance:
            rows.append(row)

    return rows


def transfer_energy_prices_without_demand(
    alg: BunkerAlgorithm, rows_without_demand: Mapping[str, list[EnergyRow]]
) -> None:
    """
    Price the energy of the rows without demand at the cost of their first GJ.

    Every price of a row without demand (``find_rows_without_demand``) up to the
    cost of the first GJ is an optimal dual of the row, and the solve may end at any
    of them, zero included; the fleet reads the price as what a GJ more there would
    cost. The LP is solved once more with a GJ a year more demanded of each vessel
    on each such row, and the rows' duals there are their prices (``_price_rows``).
    Two kinds of row keep the price of the first solve: one that burns energy in its
    window above a zero need, which that energy prices, and one whose need lies
    below zero, which a GJ more would not bring to its first GJ.

    The rows of a block are raised together, so where the cheapest supply left at its
    date is less than what they demand together, their prices are those of the next
    supply, above what each alone would pay.

    The second solve leaves every other price and every value as the first solve
    set them, as it runs once they are transferred. A row that delivers energy so
    keeps the price that belongs to the fuels' prices of its block. Where the LP's
    duals are not unique, as where a fuel is used up exactly, the two solves end at
    two optimal dual solutions: a row without demand is priced at the upper end of
    its interval, the only way its demand can move, and a row with demand anywhere
    in its own, so the fleet values energy added on the one and taken from the
    other across the two. Reading every energy price from the second solve would
    put all of them at the upper end, above what the block's fuel prices say a GJ
    saved is worth.

    The rows of every block are priced in one solve, so where the energy they demand
    more takes an order of plants that run at several held dates, the rows of those
    blocks share its capital charge, each priced below what a GJ more in its block
    alone would cost. Where the solve does not end optimal, as where a row of some
    block cannot be supplied what it demands more, each block's rows are priced in a
    solve of their own, unless they are of one block, whose solve that was. Their
    prices are then what a GJ more in that block alone costs, the other blocks held,
    so blocks that share an order each count its capital charge in full, and their
    prices are not one dual solution as the joint solve's are. The rows of a block
    whose solve does not end optimal keep the prices of the first solve, which a log
    line names.

    Parameters
    ----------
    alg
        The algorithm instance.
    rows_without_demand
        The rows without demand of each block, by its date.
    """
    # only a block with such rows is priced on its own
    rows_per_block = {date: rows for date, rows in rows_without_demand.items() if rows}
    every_row = [row for rows in rows_per_block.values() for row in rows]

    if not every_row:
        return

    status = _price_rows(alg, every_row)

    if status == SolveStatusID.OPTIMAL:
        return

    # the status of each block's own solve; the solve of every block was the one
    # block's own where only one has such rows
    if len(rows_per_block) == 1:
        statuses = dict.fromkeys(rows_per_block, status)
    else:
        statuses = {
            date: _price_rows(alg, rows) for date, rows in rows_per_block.items()
        }

    kept = {
        date: block_status
        for date, block_status in statuses.items()
        if block_status != SolveStatusID.OPTIMAL
    }

    if kept:
        logger.info(
            "The expected bunkering LP at %s, solved again with %g GJ a year more per "
            "vessel on each energy row without demand of a block, did not end optimal "
            "for %s; the rows of those dates keep the prices of its first solve.",
            alg.date,
            _FIRST_DEMAND,
            ", ".join(
                f"{date} ({block_status.name})" for date, block_status in kept.items()
            ),
        )


def _price_rows(alg: BunkerAlgorithm, rows: list[EnergyRow]) -> SolveStatusID:
    """
    Price energy rows at the cost of their first GJ, by a solve with it demanded.

    Each row is raised by the first GJ of each of its vessels. Raising a right-hand
    side raises both ends of a row with a window. The right-hand sides are set back
    after the solve, and the rows keep their prices where it does not end optimal.

    Parameters
    ----------
    alg
        The algorithm instance.
    rows
        Energy rows to price.

    Returns
    -------
    SolveStatusID
        Status of the solve.
    """
    model = alg.model
    rhs = {row.constraint: model.rhs(row.constraint) for row in rows}

    for row in rows:
        demand = row.count * _FIRST_DEMAND
        model.set_rhs(row.constraint, rhs[row.constraint] + demand)

    status = solve_lp(alg)

    for constraint, value in rhs.items():
        model.set_rhs(constraint, value)

    if status == SolveStatusID.OPTIMAL:
        for row in rows:
            dual = get_period_dual(alg, row.block, row.constraint)
            row.prices[row.block.idx] = dual

    return status
