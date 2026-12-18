# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the shore-power solution to the vessel expectations or results."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID, ExpenseID
from navigate.simulation.bunker._costs import calculate_shore_power_costs
from navigate.simulation.bunker._vessel_totals import get_vessel_value

if TYPE_CHECKING:
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def transfer_shore_power(alg: BunkerAlgorithm, block: DateBlock) -> None:
    """
    Transfer the shore-power solution to the vessel expectations or results.

    The existing fleet's solution goes to the vessel and levy results, any other
    scope's to the vessel expectations. A vessel draws its share of its type's shore
    power (``get_vessel_value``).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    if alg.scope == BunkerScopeID.EXISTING:
        _transfer_existing(alg, block)
    else:
        _transfer_expected(alg, block)


def _transfer_existing(alg: BunkerAlgorithm, block: DateBlock) -> None:
    """Write the shore-power energy, expenses, emissions and levies to the results."""
    idx = block.idx

    for (v, p), shore_power in block.shore_power.items():
        energy = get_vessel_value(alg, block, v, shore_power)
        if energy == 0.0:
            continue

        vessel = block.vessels[v]
        port = vessel.route.ports[p]
        expectation = port.expectation
        results = vessel.results
        count = block.counts[v]
        costs = calculate_shore_power_costs(port, v, idx)

        expenses = costs[ExpenseID.SHORE_POWER] * energy
        levy_expenses = costs[ExpenseID.SHORE_POWER_LEVY] * energy

        results.shore_power_energy[idx] += energy
        results.shore_power_expenses[idx] += expenses
        results.shore_power_levy_expenses[idx] += levy_expenses

        for emission_name in alg.emissions:
            wtw = expectation.shore_power_wtt[emission_name][idx]
            results.shore_power_emission[emission_name][idx] += wtw * energy

        for levy in port.imposed_levies:
            levy_cost = levy.expectation.shore_power_cost[v, port.name][idx]
            collected = levy_cost * energy
            rate = levy.expectation.rate[idx]

            levy.results.collected[idx] += collected * count

            if rate > 0.0:
                results.levy_units[levy.name][idx] += collected / rate


def _transfer_expected(alg: BunkerAlgorithm, block: DateBlock) -> None:
    """Add the shore-power energy and expenses to the expectations."""
    idx = block.idx

    for (v, p), shore_power in block.shore_power.items():
        energy = get_vessel_value(alg, block, v, shore_power)
        if energy == 0.0:
            continue

        vessel = block.vessels[v]
        port = vessel.route.ports[p]
        expectation = vessel.expectation
        costs = calculate_shore_power_costs(port, v, idx)

        expectation.total_energy[idx] += energy

        for expense, cost in costs.items():
            expectation.expenses[expense][idx] += cost * energy
