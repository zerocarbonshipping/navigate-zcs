# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that hold each tier's EPC slots to its share of capacity."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._epc import iterate_epc_sectors, list_capacity_terms
from navigate.simulation.bunker._solver import set_row

if TYPE_CHECKING:
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_epc_tier_constraints(alg: BunkerAlgorithm, block: DateBlock) -> None:
    r"""
    Add the rows that hold each tier's slots to its share of the EPC capacity.

    For each producer g with an EPC sector at the block's step h and each of its J
    utilization tiers q (``_epc``):

        U_{g,h,q} - E_{g,h} / J <= 0

    where U is the slots delivered a year in the tier and E the capacity, in the
    sector's unit F_g; at the LP's own step the capacity is held on the right-hand
    side.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    rows = block.epc_tier

    for producer, layout in iterate_epc_sectors(alg, block):
        tiers = layout.sector.tiers
        capacity_terms, rhs = list_capacity_terms(block, producer, layout, -1.0 / tiers)

        for tier in range(tiers):
            key = (producer.name, tier)
            terms = [(block.epc_slots[key], 1.0), *capacity_terms]

            constraint = add_constraint(alg, block, rows, key, "<=", "epc_tier")
            set_row(alg.model, constraint, terms, rhs)
