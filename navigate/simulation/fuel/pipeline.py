# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Plants moving through the pipeline: the orders committed to it, and delivery.

The plants of a type with site tiers take sites as they are committed, and keep
them after they retire.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.cohort import (
    calculate_share_younger,
    find_insertion_index,
    split_at_age,
)
from navigate.simulation.fuel._profiles import build_order_increment
from navigate.util import divide_nonzero, drop_negligible, subtract

if TYPE_CHECKING:
    from navigate.core.nodes.plant import Plant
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
    producer: Producer,
    timeline: FloatArray,
    time_step: float,
    idx: int,
    tolerance: float,
) -> None:
    """
    Commit the plants the expected bunkering ordered at the step to the pipeline.

    Each order is a capacity in t/year, made by as many plants of the step's vintage
    as it takes. The orders enter the pipeline one lead time ahead, delivered over
    the step, as they ran in the expected bunkering (``build_order_increment``), so
    that the plants committed are those it foresaw. The plants of a type with site
    tiers take their sites for good, at the factor on their capital of the tiers
    their order took. The step's delivery and decommissioning follow, so that plants
    delivered within the step run, and retire, from it.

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
    tolerance
        Primal feasibility tolerance of the expected bunkering LP, in its rows' units.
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

        capex_factor = 1.0

        if plant.has_site_tiers:
            order = expectation.orders[plant.name][idx]
            _take_sites(plant, count, order, idx, tolerance)
            capex_factor = _calculate_capex_factor(plant, idx)

        increment = build_order_increment(
            plant, count, time, time_step, idx, capex_factor=capex_factor
        )
        index = find_insertion_index(pipeline, increment.entered)
        pipeline.insert(index, increment)

    producer.results.development[idx] = np.sum(counts)


def _take_sites(
    plant: Plant, count: float, order: float, idx: int, tolerance: float
) -> None:
    """
    Take the sites of the plants committed of a type from the room of its site tiers.

    Each tier gives the plants the share of their nameplate capacity the LP's order
    took at its sites, whatever share of the order the commitment kept, and the room
    it has left falls by that from the step on.

    Parameters
    ----------
    plant
        Plant type of the plants.
    count
        Number of plants committed.
    order
        Capacity the LP ordered, of which the plants are committed, in t/year.
    idx
        Current time-step index.
    tolerance
        Primal feasibility tolerance of the LP, in t/day on its site rows.
    """
    expectation = plant.expectation
    nameplate = count * expectation.size[idx]
    tiers = zip(expectation.site_room, expectation.site_orders, strict=True)

    for room, site_order in tiers:
        if math.isinf(room[idx]):
            continue

        use = nameplate * site_order[idx] / order

        # the LP holds the site row only to its tolerance, and its scaling can leave
        # noise past that, so a use past the room is set onto it, and a room left
        # within the tolerance is none, the exact zero results read as a full tier
        left = subtract(room[idx], use, tolerance=tolerance)
        room[idx:] = np.maximum(left, 0.0)


def _calculate_capex_factor(plant: Plant, idx: int) -> float:
    """
    Calculate the factor on the capital of the plants of a type ordered at the step.

    It is the factors of the site tiers weighted by the capacity the order took in
    each, 1 where it took none, as an order kept at the LP's tolerance may.

    Parameters
    ----------
    plant
        Plant type of the plants.
    idx
        Current time-step index.

    Returns
    -------
    float
        The factor on the capital cost of the plants.
    """
    site_orders = np.array(plant.expectation.site_orders.at[idx])
    factors = np.array(plant.site_capex_factor)

    return float(
        divide_nonzero(factors @ site_orders, np.sum(site_orders), default=1.0)
    )
