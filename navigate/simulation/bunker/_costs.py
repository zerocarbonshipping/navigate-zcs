# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The costs of fuel and shore power, for the LP objective, and the prices it settles.

A port charges its handling cost for a ton of fuel, and its fuel price for a ton of a
liquid-market fuel. A fuel from producers costs what its market settles in the LP,
and a limited port's fuel the rent of the limit on top.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import ExpenseID
from navigate.simulation.bunker._block_weights import get_period_dual

if TYPE_CHECKING:
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.port import Port
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def calculate_port_charge(port: Port, fuel: Fuel, idx: int) -> float:
    """
    Calculate what a port charges for a ton of fuel bunkered there.

    Parameters
    ----------
    port
        Port the fuel is bunkered at.
    fuel
        The bunkered fuel.
    idx
        Time-step index of the charge.

    Returns
    -------
    float
        The port's handling cost, plus its fuel price for a liquid-market fuel, in
        currency/t.
    """
    expectation = port.expectation
    charge = expectation.handling_cost[fuel.name][idx]

    if fuel.liquid_market:
        charge += expectation.fuel_price[fuel.name][idx]

    return float(charge)


def calculate_levy_cost(
    port: Port, vessel_name: str, fuel_name: str, idx: int
) -> float:
    """
    Calculate the levies on a ton of fuel a vessel bunkers at a port.

    Parameters
    ----------
    port
        Port the fuel is bunkered at.
    vessel_name
        Name of the bunkering vessel.
    fuel_name
        Name of the bunkered fuel.
    idx
        Time-step index of the cost.

    Returns
    -------
    float
        The summed cost of the levies the port imposes, in currency/t.
    """
    key = (vessel_name, port.name, fuel_name)
    levies = port.imposed_levies

    return float(sum(levy.expectation.cost[key][idx] for levy in levies))


def calculate_bunker_prices(
    alg: BunkerAlgorithm, block: DateBlock
) -> dict[tuple[str, str], float]:
    """
    Calculate the price of a ton of each fuel at each port selling it, as the LP set it.

    The price is what the port charges, plus the market price of a fuel from
    producers and the rent of the port's bunkering limit, each minus the annual dual
    of its constraint at the last solution (fuel_balance, bunkering_limit). Levies
    are not part of it.

    Parameters
    ----------
    alg
        The algorithm instance, solved.
    block
        The date block.

    Returns
    -------
    dict[tuple[str, str], float]
        Price per port name and fuel name the port sells, in currency/t.
    """
    prices: dict[tuple[str, str], float] = {}

    for port_name, port in alg.ports.items():
        for f, fuel in alg.fuels.items():
            if not port.expectation.on_sale[f][block.idx]:
                continue

            key = (port_name, f)
            price = calculate_port_charge(port, fuel, block.idx)

            if f in block.fuel_balance:
                price -= get_period_dual(alg, block, block.fuel_balance[f])

            if key in block.bunkering_limit:
                price -= get_period_dual(alg, block, block.bunkering_limit[key])

            prices[key] = price

    return prices


def calculate_shore_power_costs(
    port: Port, vessel_name: str, idx: int
) -> dict[ExpenseID, float]:
    """
    Calculate the cost of a GJ of shore power a vessel draws at a port, per expense.

    Parameters
    ----------
    port
        Port the shore power is drawn at.
    vessel_name
        Name of the drawing vessel.
    idx
        Time-step index of the cost.

    Returns
    -------
    dict[ExpenseID, float]
        The port's shore-power price and the summed cost of its imposed levies, in
        currency/GJ.
    """
    key = (vessel_name, port.name)
    levies = port.imposed_levies

    price = port.expectation.shore_power_price[idx]
    levy_cost = sum(levy.expectation.shore_power_cost[key][idx] for levy in levies)

    return {ExpenseID.SHORE_POWER: price, ExpenseID.SHORE_POWER_LEVY: levy_cost}
