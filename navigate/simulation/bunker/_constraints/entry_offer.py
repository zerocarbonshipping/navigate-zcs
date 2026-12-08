# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Update the constraints that hold the fuel taken from entry offers to the offers."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import get_constraint
from navigate.util import divide_nonzero

if TYPE_CHECKING:
    from navigate.core.nodes.producer import Producer
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def update_entry_offer_constraints(alg: BunkerAlgorithm) -> None:
    r"""
    Update the constraints that hold the fuel taken from entry offers to the offers.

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
    step has N P = 0 and no term in the development row. Only the expected scope has
    entry variables, and the bunker reads the dual of none of the constraints.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    for producer in alg.producers.values():
        if _has_entry(alg, producer):
            _update_capacity_rows(alg, producer)
            _update_development_row(alg, producer)
            _update_feed_gap_rows(alg, producer)


def is_feed_limited(alg: BunkerAlgorithm, producer_name: str, feed_name: str) -> bool:
    """
    Check whether a feed limits a producer's entry offers at the algorithm's step.

    Parameters
    ----------
    alg
        The algorithm instance.
    producer_name
        Name of the producer.
    feed_name
        Name of the feed.

    Returns
    -------
    bool
        True if the feed gap of the producer's entry offers is finite.
    """
    gaps = alg.producers[producer_name].expectation.entry_feed_gap

    return math.isfinite(gaps[feed_name][alg.idx])


def _has_entry(alg: BunkerAlgorithm, producer: Producer) -> bool:
    """Check whether any plant type of a producer has an entry variable."""
    return any((producer.name, plant.name) in alg.entry for plant in producer.plants)


def _update_capacity_rows(alg: BunkerAlgorithm, producer: Producer) -> None:
    """Update the rows that hold each plant type's entry to the plants offered."""
    expectation = producer.expectation
    model = alg.model

    for plant in producer.plants:
        key = (producer.name, plant.name)
        if key not in alg.entry:
            continue

        count = expectation.entry_count[plant.name][alg.idx]
        production = expectation.entry_production[plant.name][alg.idx]

        constraint = get_constraint(
            alg, alg.entry_capacity, key, "<=", "entry_capacity"
        )
        model.set_rhs(constraint, count * production)
        model.set_coefficient(constraint, alg.entry[key], 1.0)


def _update_development_row(alg: BunkerAlgorithm, producer: Producer) -> None:
    """Update the row that holds the plants entering to the producer's development."""
    expectation = producer.expectation
    model = alg.model

    rows = alg.entry_development
    constraint = get_constraint(alg, rows, producer.name, "<=", "entry_development")
    model.set_rhs(constraint, expectation.entry_development[alg.idx])

    for plant in producer.plants:
        key = (producer.name, plant.name)
        if key not in alg.entry:
            continue

        production = expectation.entry_production[plant.name][alg.idx]
        plants_per_ton = float(divide_nonzero(1.0, production))

        model.set_coefficient(constraint, alg.entry[key], plants_per_ton)


def _update_feed_gap_rows(alg: BunkerAlgorithm, producer: Producer) -> None:
    """Update the rows that hold the feed the plants entering take to its gap."""
    expectation = producer.expectation
    model = alg.model

    for feed_name, gaps in expectation.entry_feed_gap.items():
        if not is_feed_limited(alg, producer.name, feed_name):
            continue

        key = (producer.name, feed_name)
        constraint = get_constraint(
            alg, alg.entry_feed_gap, key, "<=", "entry_feed_gap"
        )
        model.set_rhs(constraint, gaps[alg.idx])

        for plant in producer.plants:
            entry_key = (producer.name, plant.name)
            if entry_key not in alg.entry:
                continue

            conversion = expectation.entry_feed_conversion[plant.name, feed_name]
            model.set_coefficient(constraint, alg.entry[entry_key], conversion[alg.idx])
