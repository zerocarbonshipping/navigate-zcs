# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that hold the fuel taken from entry offers to the offers."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint
from navigate.util import divide_nonzero

if TYPE_CHECKING:
    from navigate.core.nodes.producer import Producer
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_entry_offer_constraints(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Add the constraints that hold the fuel taken from entry offers to the offers.

    For each producer r with an entry variable y_{r,l} for a plant type l, the fuel
    the plants of the type entering by the time-step make, in t/year:

        y_{r,l} <= N_{r,l} P_{r,l}                          (entry_capacity)
        \sum_l y_{r,l} / P_{r,l} <= D_r                     (entry_development)
        \sum_l a_{r,l,e} y_{r,l} <= G_{r,e}                 (entry_feed_gap)

    where N is the most plants of the type the producer can still order and have in
    service at the step, delivered and not yet retired, P the production of one, D
    the plants its development limit lets it have in service for all its plant types
    together, a the feed e one ton of the fuel takes and G the gap of the feed, for
    each feed with a finite gap. A plant type the producer offers none of at the
    step has no entry variable, and only the expected scope has entry variables.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    for producer in alg.producers.values():
        if _has_entry(block, producer):
            _add_capacity_rows(alg, block, producer)
            _add_development_row(alg, block, producer)
            _add_feed_gap_rows(alg, block, producer)


def _has_entry(block: YearBlock, producer: Producer) -> bool:
    """Check whether any plant type of a producer has an entry variable."""
    return any((producer.name, plant.name) in block.entry for plant in producer.plants)


def _add_capacity_rows(
    alg: BunkerAlgorithm, block: YearBlock, producer: Producer
) -> None:
    """Add the rows that hold each plant type's entry to the plants offered."""
    expectation = producer.expectation
    model = alg.model

    for plant in producer.plants:
        key = (producer.name, plant.name)
        if key not in block.entry:
            continue

        count = expectation.entry_count[plant.name][block.idx]
        production = expectation.entry_production[plant.name][block.idx]

        constraint = add_constraint(
            alg, block, block.entry_capacity, key, "<=", "entry_capacity"
        )
        model.set_rhs(constraint, count * production)
        model.set_coefficient(constraint, block.entry[key], 1.0)


def _add_development_row(
    alg: BunkerAlgorithm, block: YearBlock, producer: Producer
) -> None:
    """Add the row that holds the plants entering to the producer's development."""
    expectation = producer.expectation
    model = alg.model

    rows = block.entry_development
    constraint = add_constraint(
        alg, block, rows, producer.name, "<=", "entry_development"
    )
    model.set_rhs(constraint, expectation.entry_development[block.idx])

    for plant in producer.plants:
        key = (producer.name, plant.name)
        if key not in block.entry:
            continue

        production = expectation.entry_production[plant.name][block.idx]
        plants_per_ton = float(divide_nonzero(1.0, production))

        model.set_coefficient(constraint, block.entry[key], plants_per_ton)


def _add_feed_gap_rows(
    alg: BunkerAlgorithm, block: YearBlock, producer: Producer
) -> None:
    """Add the rows that hold the feed the plants entering take to its gap."""
    expectation = producer.expectation
    model = alg.model

    for feed_name, gaps in expectation.entry_feed_gap.items():
        if not math.isfinite(gaps[block.idx]):
            continue

        key = (producer.name, feed_name)
        constraint = add_constraint(
            alg, block, block.entry_feed_gap, key, "<=", "entry_feed_gap"
        )
        model.set_rhs(constraint, gaps[block.idx])

        for plant in producer.plants:
            entry_key = (producer.name, plant.name)
            if entry_key not in block.entry:
                continue

            conversion = expectation.entry_feed_conversion[plant.name, feed_name]
            model.set_coefficient(
                constraint, block.entry[entry_key], conversion[block.idx]
            )
