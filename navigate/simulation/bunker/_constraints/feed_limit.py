# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that the plants ordered use no more feed than is left."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.core.nodes.producer import Producer
    from navigate.simulation.bunker._solver import Terms
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_feed_limit_constraints(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Add the constraints that the plants ordered use no more feed than is left.

    For each producer g and feed \nu with a finite gap in the year j that the plants
    of its orders running then use (``_orders``):

        \sum_{u,h} \alpha_{u,h,\nu} \theta_{u,h}(j) \xi_{g,u,h} <= G_{g,\nu}(j)

    where \alpha is the feed a ton of the fuel of plant type u decided at step h
    takes, \theta the share of the capacity \xi ordered at h running in the year, and
    G the gap the plants in service and in the pipeline leave of the feed's limit
    then, in t/year. A plant uses its feed while it runs, whether it produces or
    not. The row holds the order columns of the block and of earlier ones.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    rows = block.feed_limit
    model = alg.model

    for producer in alg.producers.values():
        gaps = producer.expectation.feed_gap

        for feed_name in producer.feed_limits:
            gap = gaps[feed_name][block.idx]
            if not math.isfinite(gap):
                continue

            terms = _list_feed_terms(block, producer, feed_name)
            if not terms:
                continue

            key = (producer.name, feed_name)
            constraint = add_constraint(alg, block, rows, key, "<=", "feed_limit")
            model.set_rhs(constraint, gap)

            for order, coefficient in terms:
                model.set_coefficient(constraint, order, coefficient)


def _list_feed_terms(block: YearBlock, producer: Producer, feed_name: str) -> Terms:
    """List each running order of a producer using a feed, with the feed per t/year."""
    terms: Terms = []

    for running in block.running_orders:
        if running.producer is not producer:
            continue

        conversion = running.plant.expectation.feed_conversion[feed_name]
        feed = float(conversion[running.ordered_at.idx]) * running.share

        if feed > 0.0:
            terms.append((running.order, feed))

    return terms
