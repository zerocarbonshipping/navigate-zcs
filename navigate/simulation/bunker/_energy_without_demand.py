# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Price the energy of the energy-conservation rows that deliver none."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID, SolveStatusID
from navigate.simulation.bunker._optimize import solve_lp
from navigate.simulation.bunker._transfer.dual_solution import list_energy_rows

if TYPE_CHECKING:
    from navigate.simulation.bunker._transfer.dual_solution import EnergyRow
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm

logger = logging.getLogger(__name__)


def update_energy_prices_without_demand(alg: BunkerAlgorithm) -> None:
    """
    Price the energy of the rows that deliver none at the cost of their first GJ.

    A row delivers no energy where the energy ``transfer_dual_solution`` wrote for
    it is zero to the solver's tolerance, which is the tolerance the solver meets
    the row's demand to: no demand at the operating point, and none either at the
    speed bins the vessel type moved work to. Every price up to the cost of the
    first GJ is then an optimal dual of the row, and the solve may end at any of
    them, zero included; the fleet reads the price as what a GJ more there would
    cost. The LP is solved once more with a GJ a year more demanded on each such
    row of every year, and the rows' duals there are their prices. The right-hand
    sides are set back after it.

    The rows of a year are raised together, so where the cheapest supply left in the
    year is less than what they demand together, their prices are those of the next
    supply, above what each alone would pay. A year's rows share no supply with
    another year's.

    The second solve leaves every other price and every value as the first solve
    set them, as it runs once they are transferred. A row that delivers energy so
    keeps the price that belongs to the fuels' prices of its year. Where the LP's
    duals are not unique, as where a fuel is used up exactly, the two solves end at
    two optimal dual solutions: a row without demand is priced at the upper end of
    its interval, the only way its demand can move, and a row with demand anywhere
    in its own, so the fleet values energy added on the one and taken from the
    other across the two. Reading every energy price from the second solve would
    put all of them at the upper end, above what the year's fuel prices say a GJ
    saved is worth. Where the second solve does not end optimal, as where a row of
    any year cannot be supplied a GJ, the rows of every year keep the prices of the
    first solve, and a log line says so. Only the expected scope transfers energy
    prices.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    if alg.scope != BunkerScopeID.EXPECTED:
        return

    tolerance = alg.options.solution_tolerance
    rows: list[EnergyRow] = []

    for block in alg.blocks:
        for row in list_energy_rows(block):
            if row.delivered[row.idx] < tolerance:
                rows.append(row)

    if not rows:
        return

    model = alg.model
    rhs = {row.constraint: model.rhs(row.constraint) for row in rows}

    # in GJ/year: far above the solver's tolerance, so that supplying it costs, and
    # far below a vessel's demands, so that it is supplied at the cost of the first GJ
    first_demand = 1.0

    for constraint, value in rhs.items():
        model.set_rhs(constraint, value + first_demand)

    status = solve_lp(alg)

    for constraint, value in rhs.items():
        model.set_rhs(constraint, value)

    if status != SolveStatusID.OPTIMAL:
        years = {row.idx for row in rows}

        logger.info(
            "The expected bunkering LP at %s, solved again with %g GJ a year more on "
            "each of its %d energy rows without demand, in %d of its years, ended %s; "
            "those rows keep the prices of its first solve.",
            alg.blocks[0].date,
            first_demand,
            len(rows),
            len(years),
            status.name,
        )

        return

    for row in rows:
        row.prices[row.idx] = model.dual(row.constraint) / row.vessel_count
