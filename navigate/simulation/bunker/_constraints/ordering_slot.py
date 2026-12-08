# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that a producer orders no more plants than it may at a step."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.core.nodes.producer import Producer
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_ordering_slot_constraints(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Add the constraints that a producer orders no more plants than it may at a step.

    For each producer g that can order a plant type at the block's step h
    (``_orders``):

        \sum_u \xi_{g,u,h} / P_{u,h} <= \sigma_{g,h}

    where \xi is the capacity of plant type u ordered, in t/year, P the production
    of one plant of the type decided at the step, in t/year, and \sigma the plants
    the producer's development limit lets it order over the step, for all its plant
    types together.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    for producer in alg.producers.values():
        if _orders_at(block, producer):
            _add_slot_row(alg, block, producer)


def _orders_at(block: YearBlock, producer: Producer) -> bool:
    """Check whether a producer can order any plant type at the block's step."""
    return any((producer.name, plant.name) in block.order for plant in producer.plants)


def _add_slot_row(alg: BunkerAlgorithm, block: YearBlock, producer: Producer) -> None:
    """Add the row that holds the plants a producer orders to its ordering slot."""
    rows = block.ordering_slot
    model = alg.model
    slots = producer.expectation.ordering_slots

    key = producer.name
    constraint = add_constraint(alg, block, rows, key, "<=", "ordering_slot")
    model.set_rhs(constraint, slots[block.idx])

    for plant in producer.plants:
        order = block.order.get((producer.name, plant.name))
        if order is None:
            continue

        production = plant.expectation.production[block.idx]
        model.set_coefficient(constraint, order, 1.0 / production)
