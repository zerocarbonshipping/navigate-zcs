# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer what the LP took of the fuel markets and port limits, and its prices."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID
from navigate.util import subtract

if TYPE_CHECKING:
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def transfer_fuel_market(
    alg: BunkerAlgorithm, prices: dict[tuple[str, str], float]
) -> None:
    """
    Transfer the solution of the fuel markets to the fuel and port expectations.

    The expected scope hands on, per fuel from producers, the fuel its LP took from
    the entry offers, for every time-step from the current one on, so no earlier
    projection's is left. The existing scope hands on the supply and the limits its
    vessels left spare, and records the prices.

    Parameters
    ----------
    alg
        The algorithm instance.
    prices
        Price of each fuel at each port selling it, by port and fuel name, in
        currency/t (calculate_bunker_prices).
    """
    if alg.scope == BunkerScopeID.EXPECTED:
        _transfer_entry_demand(alg)
        return

    _transfer_spare_supply(alg)
    _transfer_spare_bunkering_limits(alg)
    _record_bunker_prices(alg, prices)


def _transfer_entry_demand(alg: BunkerAlgorithm) -> None:
    """Write the fuel taken from the entry offers, per fuel from producers."""
    tolerance = alg.options.solution_tolerance
    demand = dict.fromkeys(alg.produced_fuels, 0.0)

    for producer in alg.producers.values():
        for plant in producer.plants:
            key = (producer.name, plant.name)
            if key not in alg.entry:
                continue

            taken = alg.model.value(alg.entry[key])
            if taken < tolerance:
                continue

            demand[plant.fuel.name] += taken

    for f, fuel in alg.produced_fuels.items():
        fuel.expectation.entry_demand[alg.idx] = demand[f]


def _transfer_spare_supply(alg: BunkerAlgorithm) -> None:
    """
    Write the supply of each fuel from producers the vessels left unbunkered.

    Where the supply is used up, the balance and capacity rows make the capacity and
    the bunkered fuel equal to the noise of each variable in them, times its
    coefficient: the vessel count of a bunker variable, one for a supply variable.
    """
    tolerance = alg.options.solution_tolerance

    bunkered = dict.fromkeys(alg.produced_fuels, 0.0)
    counts = dict.fromkeys(alg.produced_fuels, 0.0)

    for (v, _, f), bunker in alg.bunker.items():
        if f not in bunkered:
            continue

        count = alg.counts[v]
        bunkered[f] += count * alg.model.value(bunker)
        counts[f] += count

    for f, fuel in alg.produced_fuels.items():
        capacities = fuel.expectation.supply_capacity[alg.idx]
        noise = tolerance * (counts[f] + capacities.size)

        spare = subtract(capacities.sum(), bunkered[f], tolerance=noise)
        fuel.expectation.spare_supply[alg.idx] = max(float(spare), 0.0)


def _transfer_spare_bunkering_limits(alg: BunkerAlgorithm) -> None:
    """
    Write what the vessels left of each port's finite bunkering limit of a fuel.

    Where the limit binds, its row makes the limit and the bunkered fuel equal to
    the noise of each bunker variable in it, times its vessel count.
    """
    tolerance = alg.options.solution_tolerance

    bunkered = dict.fromkeys(alg.bunkering_limit, 0.0)
    counts = dict.fromkeys(alg.bunkering_limit, 0.0)

    for (v, p, f), bunker in alg.bunker.items():
        key = (alg.vessels[v].route.ports[p].name, f)
        if key not in bunkered:
            continue

        count = alg.counts[v]
        bunkered[key] += count * alg.model.value(bunker)
        counts[key] += count

    for key, constraint in alg.bunkering_limit.items():
        port_name, f = key
        limit = alg.model.rhs(constraint)
        noise = tolerance * counts[key]

        spare = subtract(limit, bunkered[key], tolerance=noise)
        expectation = alg.ports[port_name].expectation
        expectation.spare_bunkering_limit[f][alg.idx] = max(float(spare), 0.0)


def _record_bunker_prices(
    alg: BunkerAlgorithm, prices: dict[tuple[str, str], float]
) -> None:
    """
    Record the price of each fuel at each port selling it, where it has supply.

    A liquid-market fuel always has; a fuel from producers where its market has a
    tier of supply. The price stays 0 elsewhere.
    """
    for (port_name, f), price in prices.items():
        fuel = alg.fuels[f]
        tiers = fuel.expectation.supply_capacity[alg.idx]

        if fuel.liquid_market or tiers.size > 0:
            alg.ports[port_name].results.bunker_price[f][alg.idx] = price
