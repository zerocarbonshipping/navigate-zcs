# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Price the energy of the energy-conservation rows that need and deliver none."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID, SolveStatusID
from navigate.simulation.bunker._optimize import solve_lp
from navigate.simulation.bunker._year_weights import get_annual_dual

if TYPE_CHECKING:
    from collections.abc import Mapping

    from navigate.simulation.bunker._transfer.dual_solution import (
        EnergyRow,
        RowSolution,
    )
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm

logger = logging.getLogger(__name__)


# in GJ/year: far above the solver's tolerance, so that supplying it costs, and far
# below a vessel's demands, so that it is supplied at the cost of the first GJ
_FIRST_DEMAND = 1.0


def find_rows_without_demand(
    alg: BunkerAlgorithm, solutions: list[RowSolution]
) -> list[EnergyRow]:
    """
    Find the energy rows of a year that need and deliver no energy at the solution.

    A row is without demand where the energy it needs and the energy it delivers
    (``calculate_row_solutions``) are both zero to the solver's tolerance, which is
    the tolerance the solver meets the row's bounds to: no need at the operating
    point, none either at the speed bins the vessel type moved work to, and none
    burnt. Only the expected scope transfers energy prices, so the existing scope
    finds none.

    Parameters
    ----------
    alg
        The algorithm instance.
    solutions
        The year's energy rows at the solution (``calculate_row_solutions``).

    Returns
    -------
    list[EnergyRow]
        The rows without demand.
    """
    if alg.scope != BunkerScopeID.EXPECTED:
        return []

    tolerance = alg.options.solution_tolerance
    rows = []

    for row, need, delivered in solutions:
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
    cost. The LP is solved once more with a GJ a year more demanded on each such
    row, and the rows' duals there are their prices (``_price_rows``). Two kinds of
    row keep the price of the first solve: one that burns energy in its window above
    a zero need, which that energy prices, and one whose need lies below zero, which
    a GJ more would not bring to its first GJ.

    The rows of a year are raised together, so where the cheapest supply left in the
    year is less than what they demand together, their prices are those of the next
    supply, above what each alone would pay.

    The second solve leaves every other price and every value as the first solve
    set them, as it runs once they are transferred. A row that delivers energy so
    keeps the price that belongs to the fuels' prices of its year. Where the LP's
    duals are not unique, as where a fuel is used up exactly, the two solves end at
    two optimal dual solutions: a row without demand is priced at the upper end of
    its interval, the only way its demand can move, and a row with demand anywhere
    in its own, so the fleet values energy added on the one and taken from the
    other across the two. Reading every energy price from the second solve would
    put all of them at the upper end, above what the year's fuel prices say a GJ
    saved is worth.

    The rows of every year are priced in one solve, so where their GJ more takes an
    order of plants that run over several years, the rows of those years share its
    capital charge, each priced below what a GJ more in its year alone would cost.
    Where the solve does not end optimal, as where a row of some year cannot be
    supplied a GJ, each year's rows are priced in a solve of their own, unless they
    are of one year, whose solve that was. Their prices are then what a GJ more in
    that year alone costs, the other years held, so years that share an order each
    count its capital charge in full, and their prices are not one dual solution as
    the joint solve's are. The rows of a year whose solve does not end optimal keep
    the prices of the first solve, which a log line names.

    Parameters
    ----------
    alg
        The algorithm instance.
    rows_without_demand
        The rows without demand of each year, by its date.
    """
    # only a year with such rows is priced on its own
    rows_per_year = {date: rows for date, rows in rows_without_demand.items() if rows}
    every_row = [row for rows in rows_per_year.values() for row in rows]

    if not every_row:
        return

    status = _price_rows(alg, every_row)

    if status == SolveStatusID.OPTIMAL:
        return

    # the status of each year's own solve; the solve of every year was the one
    # year's own where only one has such rows
    if len(rows_per_year) == 1:
        statuses = dict.fromkeys(rows_per_year, status)
    else:
        statuses = {
            date: _price_rows(alg, rows) for date, rows in rows_per_year.items()
        }

    kept = {
        date: year_status
        for date, year_status in statuses.items()
        if year_status != SolveStatusID.OPTIMAL
    }

    if kept:
        logger.info(
            "The expected bunkering LP at %s, solved again with %g GJ a year more on "
            "each energy row without demand of a year, did not end optimal for %s; "
            "the rows of those years keep the prices of its first solve.",
            alg.date,
            _FIRST_DEMAND,
            ", ".join(
                f"{date} ({year_status.name})" for date, year_status in kept.items()
            ),
        )


def _price_rows(alg: BunkerAlgorithm, rows: list[EnergyRow]) -> SolveStatusID:
    """
    Price energy rows at the cost of their first GJ, by a solve with it demanded.

    Raising a right-hand side raises both ends of a row with a window. The
    right-hand sides are set back after the solve, and the rows keep their prices
    where it does not end optimal.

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

    for constraint, value in rhs.items():
        model.set_rhs(constraint, value + _FIRST_DEMAND)

    status = solve_lp(alg)

    for constraint, value in rhs.items():
        model.set_rhs(constraint, value)

    if status == SolveStatusID.OPTIMAL:
        for row in rows:
            dual = get_annual_dual(alg, row.block, row.constraint)
            row.prices[row.block.idx] = dual / row.vessel_count

    return status
