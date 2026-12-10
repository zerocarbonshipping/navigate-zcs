# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that the plants ordered take no more sites than are left."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.core.nodes.plant import Plant
    from navigate.simulation.bunker._solver import Terms
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_site_capacity_constraints(alg: BunkerAlgorithm) -> None:
    r"""
    Add the constraints that the plants ordered take no more sites than are left.

    For each producer g, plant type u and site tier \ell with finite sites left at
    the LP's step that orders of some step take sites in (``_orders``):

        \sum_h n_{u,h} \zeta_{g,u,h,\ell} <= K_{u,\ell}

    where \zeta is the capacity ordered at step h at the sites of the tier, in t/year,
    n the nameplate capacity a plant decided at h has per t/year it produces, in
    (t/day)/(t/year), and K the sites the plants committed before the LP's step leave
    in the tier, in t/day. A site stays taken once ordered, so the row holds the
    site-order columns of every block, and belongs to the first.

    Parameters
    ----------
    alg
        The algorithm instance, every year block built.
    """
    first = alg.blocks[0]
    rows = first.site_capacity
    model = alg.model

    for producer in alg.producers.values():
        for plant in producer.plants:
            sites_left = plant.expectation.site_room.at[first.idx]

            for tier, left in enumerate(sites_left):
                if not math.isfinite(left):
                    continue

                key = (producer.name, plant.name, tier)
                terms = _list_site_terms(alg.blocks, plant, key)
                if not terms:
                    continue

                constraint = add_constraint(
                    alg, first, rows, key, "<=", "site_capacity"
                )
                model.set_rhs(constraint, left)

                for site_order, coefficient in terms:
                    model.set_coefficient(constraint, site_order, coefficient)


def _list_site_terms(
    blocks: list[YearBlock], plant: Plant, key: tuple[str, str, int]
) -> Terms:
    """List each site order of a plant type in a tier, with its nameplate per t/year."""
    expectation = plant.expectation
    terms: Terms = []

    for block in blocks:
        site_order = block.site_order.get(key)

        if site_order is not None:
            nameplate = expectation.size[block.idx] / expectation.production[block.idx]
            terms.append((site_order, nameplate))

    return terms
