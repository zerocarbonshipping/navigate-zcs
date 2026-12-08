# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the plants the expected bunkering orders to the producers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID

if TYPE_CHECKING:
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def transfer_orders(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Transfer the capacity each producer orders of each plant type at a year's step.

    Every plant type gets its orders, none where the producer cannot order it at
    the step, so no earlier projection's is left; those of the time step's own year
    are committed (``commit_orders``). An order below the solver's tolerance is
    none, a residual of the solve. Only the expected scope orders.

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
            order = block.order.get((producer.name, plant.name))
            capacity = 0.0 if order is None else alg.model.value(order)

            orders[plant.name][block.idx] = 0.0 if capacity < tolerance else capacity
