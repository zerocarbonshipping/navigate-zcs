# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that split an order over the site tiers of its plant type."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.core.nodes.plant import Plant
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_site_split_constraints(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Add the constraints that split an order over the site tiers of its plant type.

    For each order of plant type u by producer g at the block's step h whose type
    has site tiers (``_orders``):

        \xi_{g,u,h} - \sum_\ell \zeta_{g,u,h,\ell} = 0

    where \xi is the capacity ordered and \zeta the part of it at the sites of tier
    \ell, both in t/year.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    for producer in alg.producers.values():
        for plant in producer.plants:
            key = (producer.name, plant.name)

            if key in block.order and plant.has_site_tiers:
                _add_split_row(alg, block, key, plant)


def _add_split_row(
    alg: BunkerAlgorithm, block: YearBlock, key: tuple[str, str], plant: Plant
) -> None:
    """Add the row that splits an order over the site tiers of its plant type."""
    model = alg.model
    constraint = add_constraint(alg, block, block.site_split, key, "==", "site_split")

    model.set_rhs(constraint, 0.0)
    model.set_coefficient(constraint, block.order[key], 1.0)

    for tier in range(len(plant.site_capacity)):
        model.set_coefficient(constraint, block.site_order[*key, tier], -1.0)
