# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that the capital a producer orders take its EPC slots."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._epc import (
    calculate_capital_intensity,
    iterate_epc_sectors,
)
from navigate.simulation.bunker._solver import set_row

if TYPE_CHECKING:
    from navigate.core.nodes.producer import Producer
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._epc import EpcLayout
    from navigate.simulation.bunker._solver import Terms
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_epc_slot_constraints(alg: BunkerAlgorithm, block: DateBlock) -> None:
    r"""
    Add the rows that make the capital a producer orders at a step take its EPC slots.

    For each producer g with an EPC sector at the block's step h (``_epc``):

        \sum_u (B_{u,h} / P_{u,h}) \xi_{g,u,h} - \Delta_h \sum_q U_{g,h,q} = 0

    where \xi is the capacity of plant type u ordered and P the production of one
    plant of the type decided at the step, in t/year, B the capital to build it and
    U the slots delivered a year in tier q, in the sector's unit F_g, and \Delta_h
    the length of the step ending at h, in years. A step at which the producer can
    order no plant has its slots held to none.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    rows = block.epc_slot
    length = block.step_length

    for producer, layout in iterate_epc_sectors(alg, block):
        name = producer.name
        terms = _list_order_terms(block, producer, layout)

        for tier in range(layout.sector.tiers):
            terms.append((block.epc_slots[name, tier], -length))

        constraint = add_constraint(alg, block, rows, name, "==", "epc_slot")
        set_row(alg.model, constraint, terms, 0.0)


def _list_order_terms(block: DateBlock, producer: Producer, layout: EpcLayout) -> Terms:
    """List each order of a producer at the block's step, with its capital per unit."""
    terms: Terms = []

    for plant in producer.plants:
        order = block.order.get((producer.name, plant.name))

        if order is not None:
            intensity = calculate_capital_intensity(plant, block.idx)
            terms.append((order, intensity / layout.unit))

    return terms
