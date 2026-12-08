# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the energy prices and the energy delivered, and the shore-power prices."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, NamedTuple

from navigate.core.enum_ import BunkerScopeID, SolveStatusID, TimingID
from navigate.simulation.bunker._solver import evaluate
from navigate.util import timed

if TYPE_CHECKING:
    from navigate.simulation.bunker._solver import Constraint
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray

logger = logging.getLogger(__name__)

# the demand put on an energy-conservation row without demand to price its energy,
# in GJ/year: far above the solver's tolerance, so that supplying it costs, and far
# below a vessel's demands, so that it is supplied at the cost of the first GJ
_FIRST_DEMAND = 1.0


class _EnergyRow(NamedTuple):
    """An energy-conservation row of a vessel, with the paths its solution goes to."""

    vessel_name: str
    constraint: Constraint
    prices: FloatArray
    delivered: FloatArray


def transfer_dual_solution(alg: BunkerAlgorithm) -> None:
    """
    Transfer the energy prices and the energy delivered, and the shore-power prices.

    The energy price is the dual of the energy-conservation row: the change of the
    total cost per GJ more demand. Where the cost has a kink there, it is the
    optimal dual the solve ended at, either end of the interval or between them. A
    row that delivers no energy has every price up to the cost of its first GJ as
    an optimal dual, and is priced at that cost by a second solve
    (``_price_first_energy``). The objective scales each vessel's terms by its
    number of vessels, so the dual divided by that number is the price per vessel.

    The energy delivered is what fuel and shore power cover in the row, per vessel:
    its right-hand side, the operating point's energy demand, changed by the work
    the vessel type moved to its speed bins (``_moved_work``).

    The price of a shore-power limit is the dual of its row, divided likewise: the
    change of the cost per GJ the limit rises by, the optimal dual the solve ended
    at where the cost has a kink there. It is zero or negative, and zero at a stop
    where the vessel has no such row, as it cannot draw shore power there.

    A vessel type outside the LP gets nothing: its prices and energies at the time
    step stay zero, as ``reset_expected_bunkering`` left them.

    The second solve leaves the model at its own solution, so this is the last
    transfer of a time step (``BunkerAlgorithm.transfer``).

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    if alg.scope != BunkerScopeID.EXPECTED:
        return

    idx = alg.idx
    model = alg.model
    rows = _list_energy_rows(alg)

    for row in rows:
        row.prices[idx] = model.dual(row.constraint) / alg.counts[row.vessel_name]
        row.delivered[idx] = _calculate_delivered(alg, row.constraint)

    limits = alg.shore_power_limit

    for v, vessel in alg.vessels.items():
        expectation = vessel.expectation

        for p in vessel.route.get_stops():
            if (v, p) in limits:
                pi = alg.model.dual(limits[v, p]) / alg.counts[v]
            else:
                pi = 0.0
            expectation.shore_power_limit_pi_port[p][idx] = pi

    tolerance = alg.options.solution_tolerance
    rows_without_demand = [row for row in rows if row.delivered[idx] <= tolerance]

    if rows_without_demand:
        _price_first_energy(alg, rows_without_demand)


def _list_energy_rows(alg: BunkerAlgorithm) -> list[_EnergyRow]:
    """
    List the energy-conservation rows of the LP, sea rows first.

    Parameters
    ----------
    alg
        The algorithm instance.

    Returns
    -------
    list[_EnergyRow]
        Each row with its vessel and the paths of its price and energy delivered.
    """
    rows = []

    # the sea rows are keyed by a leg's stops, the expectation by its route position
    leg_positions: dict[str, dict[tuple[int, int], int]] = {}

    for v, vessel in alg.vessels.items():
        legs = vessel.route.get_legs()
        leg_positions[v] = {(i, e): leg for leg, (i, e) in enumerate(legs)}

    for (v, i, e, demand_type), constraint in alg.energy_conservation_sea.items():
        expectation = alg.vessels[v].expectation
        leg = leg_positions[v][i, e]
        prices = expectation.energy_conservation_pi_sea[demand_type][leg]
        delivered = expectation.energy_delivered_sea[demand_type][leg]

        rows.append(_EnergyRow(v, constraint, prices, delivered))

    for (v, p, demand_type), constraint in alg.energy_conservation_port.items():
        expectation = alg.vessels[v].expectation
        prices = expectation.energy_conservation_pi_port[demand_type][p]
        delivered = expectation.energy_delivered_port[demand_type][p]

        rows.append(_EnergyRow(v, constraint, prices, delivered))

    return rows


def _calculate_delivered(alg: BunkerAlgorithm, constraint: Constraint) -> float:
    """
    Calculate the energy fuel and shore power delivered in an energy-conservation row.

    The moved work's terms stand on the left-hand side beside the fuel and shore
    power, so these deliver the right-hand side less the terms' value; a row
    without moved work delivers its right-hand side.

    Parameters
    ----------
    alg
        The algorithm instance.
    constraint
        The energy-conservation row.

    Returns
    -------
    float
        Energy delivered, in GJ/year.
    """
    rhs = alg.model.rhs(constraint)
    terms = alg.moved_work_energy_terms.get(constraint)

    if terms is None:
        return rhs

    return rhs - evaluate(alg.model, terms)


def _price_first_energy(alg: BunkerAlgorithm, rows: list[_EnergyRow]) -> None:
    """
    Price the energy of the rows that deliver none at the cost of their first GJ.

    A row delivers no energy where the energy it delivered is zero to the solver's
    tolerance, which is the tolerance the solver meets the row's demand to: no
    demand at the operating point, and none either at the speed bins the vessel
    type moved work to. Every price up to the cost of the first GJ is then an
    optimal dual of the row, and the solve may end at any of them, zero included;
    the fleet reads the price as what a GJ more there would cost. The LP is solved
    once more with a GJ a year more demanded on each such row, and the rows' duals
    there are their prices. The right-hand sides are set back after it.

    The second solve leaves every other price and every value as the first solve
    set them, as it runs once they are transferred. Where it does not end optimal,
    as where a row cannot be supplied a GJ, the rows keep the duals of the first
    solve, and a log line says so.

    Parameters
    ----------
    alg
        The algorithm instance.
    rows
        The rows that deliver no energy.
    """
    idx = alg.idx
    model = alg.model
    rhs = {row.constraint: model.rhs(row.constraint) for row in rows}

    for constraint, value in rhs.items():
        model.set_rhs(constraint, value + _FIRST_DEMAND)

    status = _solve(alg)

    for constraint, value in rhs.items():
        model.set_rhs(constraint, value)

    if status != SolveStatusID.OPTIMAL:
        year = alg.dateline[idx].astype("datetime64[Y]")

        logger.info(
            "The %s bunkering LP of %s, solved again with a GJ a year on each of its "
            "%d energy rows without demand, ended %s; those rows keep the prices of "
            "its first solve.",
            alg.scope.name.lower(),
            year,
            len(rows),
            status.name,
        )

        return

    for row in rows:
        row.prices[idx] = model.dual(row.constraint) / alg.counts[row.vessel_name]


@timed(TimingID.LP_SOLVE)
def _solve(alg: BunkerAlgorithm) -> SolveStatusID:
    """Solve the LP of the algorithm and return the status of the solve."""
    alg.model.solve()
    return alg.model.status
