# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer what the LP took of the fuel markets and left of the port limits."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID
from navigate.util import subtract

if TYPE_CHECKING:
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def transfer_fuel_market(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Transfer the fuel markets' solution to the producer, fuel and port expectations.

    The expected scope hands on, per producer and fuel it makes, the fuel its LP took
    from the producer's entry offers, for every time-step from the current one on, so
    no earlier projection's is left. The existing scope hands on the supply and the
    limits its vessels left spare.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    if alg.scope == BunkerScopeID.EXPECTED:
        _transfer_entry_demand(alg, block)
        return

    _transfer_spare_supply(alg, block)
    _transfer_spare_bunkering_limits(alg, block)


def _transfer_entry_demand(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """Write the fuel taken from each producer's entry offers, per fuel it makes."""
    tolerance = alg.options.solution_tolerance

    for producer in alg.producers.values():
        demand = dict.fromkeys(producer.fuels, 0.0)

        for plant in producer.plants:
            key = (producer.name, plant.name)
            if key not in block.entry:
                continue

            taken = alg.model.value(block.entry[key])
            if taken < tolerance:
                continue

            demand[plant.fuel.name] += taken

        producer.expectation.entry_demand.at[block.idx] = demand


def _transfer_spare_supply(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Write the supply of each fuel from producers the vessels left unbunkered.

    Where the supply is used up, the balance and capacity rows make the capacity and
    the bunkered fuel equal to the noise of each variable in them, times its
    coefficient: the vessel count of a bunker variable, one for a supply variable.
    """
    tolerance = alg.options.solution_tolerance

    bunkered = dict.fromkeys(alg.produced_fuels, 0.0)
    counts = dict.fromkeys(alg.produced_fuels, 0.0)

    for (v, _, f), bunker in block.bunker.items():
        if f not in bunkered:
            continue

        count = block.counts[v]
        bunkered[f] += count * alg.model.value(bunker)
        counts[f] += count

    for f, fuel in alg.produced_fuels.items():
        capacities = fuel.expectation.supply_capacity[block.idx]
        noise = tolerance * (counts[f] + capacities.size)

        spare = subtract(capacities.sum(), bunkered[f], tolerance=noise)
        fuel.expectation.spare_supply[block.idx] = max(float(spare), 0.0)


def _transfer_spare_bunkering_limits(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Write what the vessels left of each port's finite bunkering limit of a fuel.

    Where the limit binds, its row makes the limit and the bunkered fuel equal to
    the noise of each bunker variable in it, times its vessel count.
    """
    tolerance = alg.options.solution_tolerance

    bunkered = dict.fromkeys(block.bunkering_limit, 0.0)
    counts = dict.fromkeys(block.bunkering_limit, 0.0)

    for (v, p, f), bunker in block.bunker.items():
        key = (block.vessels[v].route.ports[p].name, f)
        if key not in bunkered:
            continue

        count = block.counts[v]
        bunkered[key] += count * alg.model.value(bunker)
        counts[key] += count

    for key, constraint in block.bunkering_limit.items():
        port_name, f = key
        limit = alg.model.rhs(constraint)
        noise = tolerance * counts[key]

        spare = subtract(limit, bunkered[key], tolerance=noise)
        expectation = alg.ports[port_name].expectation
        expectation.spare_bunkering_limit[f][block.idx] = max(float(spare), 0.0)
