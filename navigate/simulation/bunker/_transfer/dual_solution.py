# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the energy prices and the energy delivered, and the shore-power prices."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.bunker._solver import evaluate

if TYPE_CHECKING:
    from navigate.simulation.bunker._solver import Constraint
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


class EnergyRow(NamedTuple):
    """An energy-conservation row of a vessel, with the paths its solution goes to."""

    constraint: Constraint
    vessel_count: float
    prices: FloatArray
    delivered: FloatArray


def transfer_dual_solution(alg: BunkerAlgorithm) -> None:
    """
    Transfer the energy prices and the energy delivered, and the shore-power prices.

    The energy price is the dual of the energy-conservation row: the change of the
    total cost per GJ more demand. A row that delivers no energy is priced again
    after the transfer (``update_energy_prices_without_demand``). The objective
    scales each vessel's terms by its number of vessels, so the dual divided by that
    number is the price per vessel.

    The energy delivered is what fuel and shore power cover in the row, per vessel:
    its right-hand side, the operating point's energy demand, changed by the work
    the vessel type moved to its speed bins (``_moved_work``).

    The price of a shore-power limit is the dual of its row, divided likewise: the
    change of the cost per GJ the limit rises by. It is zero or negative, and zero
    at a stop where the vessel has no such row, as it cannot draw shore power there.

    A vessel type outside the LP gets nothing: its prices and energies at the time
    step stay zero, as ``reset_expected_bunkering`` left them.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    if alg.scope != BunkerScopeID.EXPECTED:
        return

    idx = alg.idx
    model = alg.model

    for row in list_energy_rows(alg):
        row.prices[idx] = model.dual(row.constraint) / row.vessel_count
        row.delivered[idx] = _calculate_delivered(alg, row.constraint)

    limits = alg.shore_power_limit

    for v, vessel in alg.vessels.items():
        expectation = vessel.expectation

        for p in vessel.route.get_stops():
            limit = limits.get((v, p))
            pi = 0.0 if limit is None else model.dual(limit) / alg.counts[v]
            expectation.shore_power_limit_pi_port[p][idx] = pi


def list_energy_rows(alg: BunkerAlgorithm) -> list[EnergyRow]:
    """
    List the energy-conservation rows of the LP, sea rows first.

    Parameters
    ----------
    alg
        The algorithm instance.

    Returns
    -------
    list[EnergyRow]
        Each row with its vessel's count and the paths of its price and energy
        delivered.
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

        rows.append(EnergyRow(constraint, alg.counts[v], prices, delivered))

    for (v, p, demand_type), constraint in alg.energy_conservation_port.items():
        expectation = alg.vessels[v].expectation
        prices = expectation.energy_conservation_pi_port[demand_type][p]
        delivered = expectation.energy_delivered_port[demand_type][p]

        rows.append(EnergyRow(constraint, alg.counts[v], prices, delivered))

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
