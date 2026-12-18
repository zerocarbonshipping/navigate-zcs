# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the bunkered fuel and its prices to the vessel, port and levy results."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID, ExpenseID
from navigate.simulation.bunker._costs import calculate_levy_cost
from navigate.simulation.bunker._vessel_totals import get_vessel_value

if TYPE_CHECKING:
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def transfer_bunker(
    alg: BunkerAlgorithm, block: DateBlock, prices: dict[tuple[str, str], float]
) -> None:
    """
    Transfer the bunker solution to the vessel expectations or results.

    The existing fleet's solution goes to the vessel, port and levy results, the
    ports' with the price and WTT of each fuel they sell; any other scope's goes to
    the vessel expectations. A vessel bunkers its share of its type's fuel
    (``get_vessel_value``), and a port sells that times the count.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    prices
        Price of each fuel at each port selling it, by port and fuel name, in
        currency/t (calculate_bunker_prices).
    """
    if alg.scope == BunkerScopeID.EXISTING:
        _transfer_existing(alg, block, prices)
        _record_fuels_on_sale(alg, block, prices)
    else:
        _transfer_expected(alg, block, prices)


def _transfer_existing(
    alg: BunkerAlgorithm, block: DateBlock, prices: dict[tuple[str, str], float]
) -> None:
    """Write the bunkered mass, expenses, WTT emissions and levies to the results."""
    idx = block.idx

    for (v, p, f), bunker in block.bunker.items():
        mass = get_vessel_value(alg, block, v, bunker)
        if mass == 0.0:
            continue

        vessel = block.vessels[v]
        port = vessel.route.ports[p]
        results = vessel.results
        count = block.counts[v]

        price = prices[port.name, f]
        levy_cost = calculate_levy_cost(port, v, f, idx)

        results.consumed_mass[f][idx] += mass
        results.converter_mass[vessel.primary_fuel_type][f][idx] += mass
        results.fuel_expenses[f][idx] += price * mass
        results.levy_expenses[f][idx] += levy_cost * mass
        port.results.bunker_mass[f][idx] += count * mass

        for emission_name in alg.emissions:
            wtt = port.expectation.bunker_wtt[f, emission_name][idx]
            results.wtt[emission_name][idx] += wtt * mass

        for levy in port.imposed_levies:
            cost = levy.expectation.cost[v, port.name, f][idx]
            collected = cost * mass
            rate = levy.expectation.rate[idx]

            levy.results.collected[idx] += collected * count

            if rate > 0.0:
                results.levy_units[levy.name][idx] += collected / rate


def _record_fuels_on_sale(
    alg: BunkerAlgorithm, block: DateBlock, prices: dict[tuple[str, str], float]
) -> None:
    """
    Record the price and WTT of each fuel at each port selling it, where it has supply.

    A liquid-market fuel always has; a fuel from producers where its market has a
    tier of supply. Both stay 0 elsewhere.
    """
    idx = block.idx

    for (port_name, f), price in prices.items():
        fuel = alg.fuels[f]
        tiers = fuel.expectation.supply_capacity[idx]

        if not fuel.liquid_market and tiers.size == 0:
            continue

        port = alg.ports[port_name]
        port.results.bunker_price[f][idx] = price

        for emission_name in alg.emissions:
            key = (f, emission_name)
            port.results.bunker_wtt[key][idx] = port.expectation.bunker_wtt[key][idx]


def _transfer_expected(
    alg: BunkerAlgorithm, block: DateBlock, prices: dict[tuple[str, str], float]
) -> None:
    """Add the bunkered energy and expenses to the expectations."""
    idx = block.idx

    for (v, p, f), bunker in block.bunker.items():
        mass = get_vessel_value(alg, block, v, bunker)
        if mass == 0.0:
            continue

        vessel = block.vessels[v]
        port = vessel.route.ports[p]
        expectation = vessel.expectation

        energy = alg.fuels[f].lower_heating_value.get() * mass
        price = prices[port.name, f]
        levy_cost = calculate_levy_cost(port, v, f, idx)

        expectation.total_energy[idx] += energy
        expectation.expenses[ExpenseID.FUEL][idx] += price * mass
        expectation.expenses[ExpenseID.FUEL_LEVY][idx] += levy_cost * mass
