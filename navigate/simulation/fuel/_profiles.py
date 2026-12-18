# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The plants of an increment running over time, and the increment of an order.

An increment's plants are spread uniformly over its age span. Pipeline delivery puts
a plant in service at age 0, and decommissioning retires it at the lifetime of the
time-step it runs at, never to return. A plant runs, and uses its feed, from its
delivery until decommissioning retires it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.core.increment import PlantIncrement
from navigate.simulation.cohort import calculate_share_kept, calculate_share_younger

if TYPE_CHECKING:
    from collections.abc import Iterator

    from navigate.core.nodes.plant import Plant
    from navigate.util.types_ import FloatArray


def iterate_increments(
    plants: list[Plant], cohorts: list[list[PlantIncrement]]
) -> Iterator[tuple[int, Plant, PlantIncrement]]:
    """Yield each plant's increments, with the plant and its index."""
    for p, plant in enumerate(plants):
        for increment in cohorts[p]:
            yield p, plant, increment


def calculate_running_share(
    plant: Plant, increment: PlantIncrement, times: FloatArray, first_pending: int
) -> FloatArray:
    """
    Calculate the share of an increment's plants running at each of the times.

    The plants running are the youngest the decommissioning keeps, from the age at
    which they are delivered on.

    Parameters
    ----------
    plant
        Plant type of the increment.
    increment
        Increment of the plant type.
    times
        Times of the time-steps, from the current one on, in years.
    first_pending
        Step of the horizon from which the decommissioning is still to run.

    Returns
    -------
    FloatArray
        Share of the increment's plants running at each of the times.
    """
    pending = np.s_[first_pending:]
    steps = times[pending]
    lifetimes = plant.lifetime.get(steps)

    kept = np.ones_like(times)
    kept[pending] = calculate_share_kept(increment, steps, lifetimes, steps, lifetimes)
    undelivered = calculate_share_younger(increment, 0.0, times)

    # plants not yet delivered are younger than any lifetime, so they lie inside kept
    return kept - undelivered


def build_order_increment(
    plant: Plant,
    count: float,
    time: float,
    gap: float,
    origin: int,
    *,
    capex_factor: float = 1.0,
) -> PlantIncrement:
    """
    Build the increment of plants ordered at a time, delivered one lead time ahead.

    The order stands for the decisions over a gap of years, and its plants are
    delivered uniformly over the gap up to its delivery.

    Parameters
    ----------
    plant
        Plant type of the plants.
    count
        Number of plants.
    time
        Time the plants are ordered at, in years.
    gap
        Years the order stands for: the time step it is ordered in, or in the
        expected bunkering the gap of the held date it is ordered at.
    origin
        Index of the time step they are ordered at.
    capex_factor
        Factor on the capital cost of the plants, from the site tiers they take.

    Returns
    -------
    PlantIncrement
        The increment, in the pipeline until its delivery.
    """
    return PlantIncrement(
        count=count,
        entered=time + plant.lead_time.get(time),
        age_span=gap,
        origin=origin,
        decided=time,
        capex_factor=capex_factor,
    )
