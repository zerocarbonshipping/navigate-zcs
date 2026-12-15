# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The producer at simulation start: its plants, its decided pipeline and EPC sector."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.increment import PlantIncrement
from navigate.simulation.cohort import split_by_age
from navigate.simulation.fuel.epc import initialize_epc_sector
from navigate.util import find_nearest_index, is_negligible, step_lengths

if TYPE_CHECKING:
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray

logger = logging.getLogger(__name__)


def initialize_existing_producer(
    producer: Producer, timeline: FloatArray, discount_rate: float
) -> None:
    """
    Initialize the existing producer, splitting its plants into increments by age.

    The plants in place and in the pipeline take no capacity of its EPC sector,
    which is calibrated here.

    Parameters
    ----------
    producer
        Producer to initialize.
    timeline
        Simulation timeline, in years.
    discount_rate
        Rate per year the expected bunkering discounts later years at.
    """
    producer.increments = _build_initial_increments(producer, timeline)
    producer.pipeline = _build_existing_pipeline(producer, timeline)

    _record_initial_development(producer)
    initialize_epc_sector(producer, timeline, discount_rate)


def _build_initial_increments(
    producer: Producer, timeline: FloatArray
) -> list[list[PlantIncrement]]:
    """
    Build the initial increments of every plant type from its initial capacity.

    Parameters
    ----------
    producer
        Producer whose initial capacity is split.
    timeline
        Simulation timeline, in years.

    Returns
    -------
    list[list[PlantIncrement]]
        The increments of each plant type, oldest first.
    """
    plant_count = len(producer.plants)
    return [_build_plant_increments(producer, p, timeline) for p in range(plant_count)]


def _build_plant_increments(
    producer: Producer, plant_idx: int, timeline: FloatArray
) -> list[PlantIncrement]:
    """
    Build the initial increments of one plant type, one per age bin.

    Where the type's initial age distribution is a number, its plants are spread
    evenly over the plant lifetime. A bin without plants gets no increment.

    Parameters
    ----------
    producer
        Producer the plants belong to.
    plant_idx
        Index of the plant type in the producer.
    timeline
        Simulation timeline, in years.

    Returns
    -------
    list[PlantIncrement]
        The increments of the type, oldest first.
    """
    plant = producer.plants[plant_idx]
    initial_capacity = producer.initial_capacity[plant_idx].get()
    total_count = _calculate_initial_count(producer, plant, initial_capacity)
    distribution = producer.initial_age_distribution[plant_idx]
    lifetime = plant.lifetime.get()
    lead_time = plant.lead_time.get()
    start = timeline[0]

    # a NaN count, such as from an expression dividing by zero, builds no cohorts
    if not total_count > 0.0:
        return []

    # only positive counts are kept, to reduce overhead and to avoid round-off errors
    # in the increment average properties
    increments: list[PlantIncrement] = []
    for age, span, count in split_by_age(total_count, distribution, lifetime):
        if count > 0.0:
            entered = start - float(age)
            increment = _build_initial_increment(
                count, entered, float(span), lead_time, timeline
            )
            increments.append(increment)

    return increments


def _calculate_initial_count(
    producer: Producer, plant: Plant, initial_capacity: float
) -> float:
    """
    Return the number of plants of a type that make up its initial capacity.

    Parameters
    ----------
    producer
        Producer the plants belong to.
    plant
        Plant type of the plants.
    initial_capacity
        Initial capacity of the type, in tons/day.

    Returns
    -------
    float
        Number of plants, zero where the plant capacity is zero.
    """
    capacity = plant.capacity.get()

    if capacity > 0.0:
        return initial_capacity / capacity

    logger.warning(
        "%s: Unable to initialize a capacity of %s tons/day (plant %s) as the plant "
        "capacity is zero.",
        producer,
        initial_capacity,
        plant,
    )

    return 0.0


def _build_existing_pipeline(
    producer: Producer, timeline: FloatArray
) -> list[list[PlantIncrement]]:
    """
    Build the increments of every plant type from its existing pipeline.

    Parameters
    ----------
    producer
        Producer whose existing pipelines are split.
    timeline
        Simulation timeline, in years.

    Returns
    -------
    list[list[PlantIncrement]]
        The increments of each plant type, earliest delivery first.
    """
    plant_count = len(producer.plants)
    return [_build_plant_pipeline(producer, p, timeline) for p in range(plant_count)]


def _build_plant_pipeline(
    producer: Producer, plant_idx: int, timeline: FloatArray
) -> list[PlantIncrement]:
    """
    Build the increments of one plant type, one per date its pipeline adds capacity.

    Parameters
    ----------
    producer
        Producer the plants belong to.
    plant_idx
        Index of the plant type in the producer.
    timeline
        Simulation timeline, in years.

    Returns
    -------
    list[PlantIncrement]
        The increments of the type, earliest delivery first; none without a
        pipeline.
    """
    plant = producer.plants[plant_idx]
    pipeline = producer.existing_pipelines[plant.name]

    if pipeline is None:
        return []

    capacity = plant.capacity.get()
    lead_time = plant.lead_time.get()

    # interpolating on the timeline makes the deliveries overlap the simulation
    # dates exactly, and each adds the plants of the time step ending at it
    capacities = np.interp(timeline, pipeline.x, pipeline.y)
    added = np.diff(capacities, prepend=0.0)
    is_delivery = added > 0.0

    deliveries = timeline[is_delivery]
    counts = added[is_delivery] / capacity
    spans = step_lengths(timeline)[is_delivery]

    increments: list[PlantIncrement] = []
    for count, delivery, span in zip(counts, deliveries, spans, strict=True):
        increment = _build_initial_increment(count, delivery, span, lead_time, timeline)
        increments.append(increment)

    return increments


def _build_initial_increment(
    count: float, entered: float, span: float, lead_time: float, timeline: FloatArray
) -> PlantIncrement:
    """
    Build an initial increment of plants, decided one lead time before its delivery.

    It carries the attributes of the time step nearest its decision. A decision
    within rounding of that step lies on it, so that an attribute that changes at
    that date reads its new value: a lead time taken off a delivery leaves the
    rounding of the larger of the two.

    Parameters
    ----------
    count
        Number of plants in the increment.
    entered
        Time the increment's last plant is delivered, in years.
    span
        Width of the increment's age bin, in years.
    lead_time
        Plant lead time, in years.
    timeline
        Simulation timeline, in years.

    Returns
    -------
    PlantIncrement
        The increment.
    """
    decided = entered - lead_time
    origin = find_nearest_index(timeline, decided)

    offset = decided - timeline[origin]
    if is_negligible(offset, max(abs(entered), lead_time)):
        decided = timeline[origin]

    return PlantIncrement(
        count=count, entered=entered, age_span=span, origin=origin, decided=decided
    )


def _record_initial_development(producer: Producer) -> None:
    """
    Record the plants in the producer's pipeline at the start as its development.

    The pipeline holds the plants under construction at the start too.

    Parameters
    ----------
    producer
        Producer whose pipeline is read.
    """
    total = 0.0

    for increments in producer.pipeline:
        total += sum(increment.count for increment in increments)

    producer.results.development[0] = total
