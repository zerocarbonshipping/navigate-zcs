# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Plants moving through the pipeline: the orders committed to it, and delivery."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.cohort import (
    calculate_share_younger,
    find_insertion_index,
    split_at_age,
)
from navigate.simulation.fuel._profiles import build_order_increment
from navigate.util import divide_nonzero, drop_negligible

if TYPE_CHECKING:
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray


def perform_pipeline_delivery(producer: Producer, time: float) -> None:
    """
    Deliver plants from the pipeline that have passed their lead time.

    A pipeline increment enters service at its delivery, so its age is negative
    until then. An increment whose delivery the time reaches, to rounding, transfers
    whole to active production, and one whose age span reaches past the time is
    split.

    Parameters
    ----------
    producer
        The producer.
    time
        Current time, in years.
    """
    for p, pipeline in enumerate(producer.pipeline):
        operating = producer.increments[p]
        waiting = []

        for increment in pipeline:
            share = calculate_share_younger(increment, 0.0, time)

            if share == 0.0:
                # a delivery carries the rounding of the lead time it was ordered
                # ahead by, so one past the time only to rounding is delivered now
                increment.entered = min(increment.entered, time)
                operating.append(increment)

            elif share == 1.0:
                waiting.append(increment)

            else:
                # plants enter uniformly over the age span, so the part past the time
                # is delivered now and the rest keeps its span up to its delivery
                pending, delivered = split_at_age(increment, 0.0, time)
                operating.append(delivered)
                waiting.append(pending)

        producer.pipeline[p] = waiting


def commit_orders(
    producer: Producer, timeline: FloatArray, time_step: float, idx: int
) -> None:
    """
    Commit the plants the expected bunkering ordered at the step to the pipeline.

    Each order is a capacity in t/year, made by as many plants of the step's vintage
    as it takes. The orders enter the pipeline one lead time ahead, delivered over
    the step, as they ran in the expected bunkering (``build_order_increment``), so
    that the plants committed are those it foresaw. The step's delivery and
    decommissioning follow, so that plants delivered within the step run, and retire,
    from it.

    Parameters
    ----------
    producer
        The producer to commit for.
    timeline
        Simulation timeline, in years.
    time_step
        Current time-step size, in years.
    idx
        Current time-step index.
    """
    expectation = producer.expectation
    counts = np.zeros(len(producer.plants))

    for p, plant in enumerate(producer.plants):
        orders = expectation.orders[plant.name][idx]
        counts[p] = divide_nonzero(orders, plant.expectation.production[idx])

    # the LP holds the orders to the ordering slot only to its tolerance, so plants
    # past the slot by that noise are set onto it
    slot = expectation.ordering_slots[idx]
    total = np.sum(counts)

    if total > slot:
        counts *= slot / total

    # a count negligible against the producer's plants, operating or in the pipeline,
    # is no plant, a residue of the LP's tolerance, so no cohort is built from it
    groups = [*producer.increments, *producer.pipeline]
    stock = sum(increment.count for group in groups for increment in group)
    counts = drop_negligible(counts, stock + np.sum(counts))

    time = timeline[idx]
    additions = zip(producer.plants, producer.pipeline, counts, strict=True)

    for plant, pipeline, count in additions:
        if count == 0.0:
            continue

        increment = build_order_increment(plant, count, time, time_step, idx)
        index = find_insertion_index(pipeline, increment.entered)
        pipeline.insert(index, increment)

    producer.results.development[idx] = np.sum(counts)
