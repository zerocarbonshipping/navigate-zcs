# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that hold the EPC investment to its share of capacity."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._epc import iterate_epc_sectors, list_capacity_terms
from navigate.simulation.bunker._solver import set_row

if TYPE_CHECKING:
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_epc_growth_constraints(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Add the rows that hold the EPC investment to its share of the capacity.

    For each producer g whose EPC sector invests at the block's step h (``_epc``):

        I_{g,h} - \chi E_{g,h} <= 0

    where I is the capacity added a year over the step ending at h and E the
    capacity, in the sector's unit F_g, and \chi the sector's growth limit, per
    year.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    rows = block.epc_growth

    for producer, layout in iterate_epc_sectors(alg, block):
        name = producer.name
        investment = block.epc_investment.get(name)
        if investment is None:
            continue

        growth = layout.sector.maximum_growth
        capacity_terms, rhs = list_capacity_terms(block, producer, layout, -growth)
        terms = [(investment, 1.0), *capacity_terms]

        constraint = add_constraint(alg, block, rows, name, "<=", "epc_growth")
        set_row(alg.model, constraint, terms, rhs)
