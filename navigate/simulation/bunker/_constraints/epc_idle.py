# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that split the EPC capacity left unused into the idle bands."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._epc import iterate_epc_sectors, list_capacity_terms
from navigate.simulation.bunker._solver import set_row

if TYPE_CHECKING:
    from navigate.core.nodes.producer import Producer
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._epc import EpcLayout
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_epc_idle_constraints(alg: BunkerAlgorithm, block: DateBlock) -> None:
    r"""
    Add the rows that split the EPC capacity left unused into the idle bands.

    For each producer g whose EPC sector carries its capacity on from the block's
    step h, and each of its idle bands \sigma (``_epc``):

        E_{g,h} - \sum_q U_{g,h,q} - \sum_\sigma V_{g,h,\sigma} <= 0
        V_{g,h,\sigma} - X_\sigma E_{g,h} <= 0

    where E is the capacity, U the slots delivered a year in tier q and V the
    capacity idle in band \sigma, in the sector's unit F_g, and X the band's share
    of the capacity. The idle bands so hold at least the capacity the slots leave,
    each filled up to its share.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    for producer, layout in iterate_epc_sectors(alg, block):
        if not layout.carries_on(block.idx):
            continue

        _add_split_row(alg, block, producer, layout)
        _add_band_rows(alg, block, producer, layout)


def _add_split_row(
    alg: BunkerAlgorithm, block: DateBlock, producer: Producer, layout: EpcLayout
) -> None:
    """Add the row that holds the capacity to the slots and the idle bands."""
    rows = block.epc_idle_split
    name = producer.name
    terms, rhs = list_capacity_terms(block, producer, layout, 1.0)

    for tier in range(layout.sector.tiers):
        terms.append((block.epc_slots[name, tier], -1.0))

    for band in range(len(layout.sector.idle_shares)):
        terms.append((block.epc_idle[name, band], -1.0))

    constraint = add_constraint(alg, block, rows, name, "<=", "epc_idle_split")
    set_row(alg.model, constraint, terms, rhs)


def _add_band_rows(
    alg: BunkerAlgorithm, block: DateBlock, producer: Producer, layout: EpcLayout
) -> None:
    """Add the rows that hold each idle band to its share of the capacity."""
    rows = block.epc_idle_band

    for band, share in enumerate(layout.sector.idle_shares):
        key = (producer.name, band)
        capacity_terms, rhs = list_capacity_terms(block, producer, layout, -share)
        terms = [(block.epc_idle[key], 1.0), *capacity_terms]

        constraint = add_constraint(alg, block, rows, key, "<=", "epc_idle_band")
        set_row(alg.model, constraint, terms, rhs)
