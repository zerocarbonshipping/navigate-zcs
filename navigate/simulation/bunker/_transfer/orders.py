# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the plants the expected bunkering orders to the producers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID

if TYPE_CHECKING:
    from navigate.core.nodes.plant import Plant
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def transfer_orders(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Transfer the capacity each producer orders of each plant type at a year's step.

    Every plant type gets its orders, and the part of each at the sites of each of
    its site tiers, none where the producer cannot order it at the step, so no
    earlier projection's is left; those of the time step's own year are committed
    (``commit_orders``). An order below the solver's tolerance is none, a residual
    of the solve, and so are its site orders. Only the expected scope orders.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    if alg.scope != BunkerScopeID.EXPECTED:
        return

    tolerance = alg.options.solution_tolerance

    for producer in alg.producers.values():
        orders = producer.expectation.orders

        for plant in producer.plants:
            key = (producer.name, plant.name)
            order = block.order.get(key)
            value = 0.0 if order is None else alg.model.value(order)
            capacity = 0.0 if value < tolerance else value

            site_orders = _list_site_orders(alg, block, key, plant, capacity)

            orders[plant.name][block.idx] = capacity
            plant.expectation.site_orders.at[block.idx] = site_orders


def _list_site_orders(
    alg: BunkerAlgorithm,
    block: YearBlock,
    key: tuple[str, str],
    plant: Plant,
    capacity: float,
) -> list[float]:
    """
    List the capacity an order takes at the sites of each tier of its plant type.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    key
        Producer and plant type of the order.
    plant
        Plant type of the order.
    capacity
        Capacity ordered, zero where none is, in t/year.

    Returns
    -------
    list[float]
        Capacity ordered at the sites of each site tier, in t/year.
    """
    tiers = range(len(plant.site_capacity))

    if capacity == 0.0 or not plant.has_site_tiers:
        return [0.0 for _ in tiers]

    site_orders = [block.site_order[*key, tier] for tier in tiers]

    # the site orders of a kept order are its split, so each is kept whole, but for
    # a negative residual
    return [max(alg.model.value(site_order), 0.0) for site_order in site_orders]
