# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that carry each producer's EPC capacity to the next held date."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._epc import iterate_epc_sectors, list_capacity_terms
from navigate.simulation.bunker._solver import set_row

if TYPE_CHECKING:
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._solver import Terms
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_epc_capacity_change_constraints(
    alg: BunkerAlgorithm, block: DateBlock, following: DateBlock
) -> None:
    r"""
    Add the rows that carry each producer's EPC capacity from a held date to the next.

    For each producer g whose EPC sector carries its capacity on from a held date h
    to the held date after it, h^+ (``_epc``):

        E_{g,h^+} - \beta_h E_{g,h} + \sum_\sigma \Lambda_{h,\sigma} V_{g,h,\sigma}
            - \Delta_h I_{g,h} = 0

    where E is the capacity, V the capacity idle in band \sigma and I the capacity
    added a year over the gap of h, in the sector's unit F_g, \beta_h the share of
    capacity the gap keeps with nothing idle, \Lambda_{h,\sigma} what a unit of the
    band held idle over it costs of the next capacity, and \Delta_h its length, in
    years. The row belongs to the block of h and holds the capacity column of the
    block of h^+.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block the rows belong to.
    following
        The date block after it, built.
    """
    rows = block.epc_capacity_change

    for producer, layout in iterate_epc_sectors(alg, block):
        if not layout.carries_on(block.idx):
            continue

        name = producer.name
        expectation = producer.expectation
        kept = expectation.epc_kept[block.idx]
        losses = expectation.epc_idle_loss.at[block.idx]

        capacity_terms, rhs = list_capacity_terms(block, producer, layout, -kept)
        terms: Terms = [(following.epc_capacity[name], 1.0), *capacity_terms]

        for band, loss in enumerate(losses):
            terms.append((block.epc_idle[name, band], loss))

        investment = block.epc_investment.get(name)
        if investment is not None:
            terms.append((investment, -block.gap))

        constraint = add_constraint(alg, block, rows, name, "==", "epc_capacity_change")
        set_row(alg.model, constraint, terms, rhs)
