# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Feed availability: what each feed limit leaves for the plants still to be ordered."""

from __future__ import annotations

import itertools
import logging
from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.fuel._profiles import (
    calculate_running_share,
    iterate_increments,
)
from navigate.util import drop_negligible

if TYPE_CHECKING:
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray

logger = logging.getLogger(__name__)


def calculate_feed_availability(
    producer: Producer, timeline: FloatArray, idx: int, *, decommissioning_pending: bool
) -> None:
    """
    Calculate the gap between each feed's limit and the feed in use, over time.

    A plant uses its feed while it runs, from its delivery until decommissioning
    retires it. The gap at each step from the current one on is the limit then, less
    the feed of the plants in service and in the pipeline running then, and at least
    zero: what the plants still to be ordered can use.

    Parameters
    ----------
    producer
        The producer.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    decommissioning_pending
        Whether this time-step's decommissioning is still to run. If not, it has run
        or, at the first time-step, does not run.
    """
    first_pending = 0 if decommissioning_pending else 1
    times = timeline[idx:]

    for feed_name, limit in producer.feed_limits.items():
        if limit is None:
            continue

        supply = limit.get(times)
        used = _calculate_cohort_feed(producer, feed_name, times, first_pending)

        # the supply may be unbounded, so the finite use scales the gap
        gap = drop_negligible(supply - used, used)

        # an initial capacity of plants using more feed than the limit allows
        # over-demands the feed, an issue in the input data that the warning flags;
        # the gap is floored at zero
        # TODO: Remove if scrapping for negatives gets implemented
        if gap[0] < 0.0:
            logger.warning(
                "%s: %s tons/year more '%s' feed is being used than is available.",
                producer,
                round(-gap[0]),
                feed_name,
            )

        producer.expectation.feed_gap[feed_name][idx:] = np.maximum(gap, 0.0)


def _calculate_cohort_feed(
    producer: Producer, feed_name: str, times: FloatArray, first_pending: int
) -> FloatArray:
    """
    Calculate the feed the plants in service and in the pipeline use at each time.

    Each increment uses the feed of its vintage while its plants run.

    Parameters
    ----------
    producer
        The producer.
    feed_name
        Name of the feed.
    times
        Times of the time-steps, from the current one on, in years.
    first_pending
        Step of the horizon from which the decommissioning is still to run.

    Returns
    -------
    FloatArray
        Feed used at each of the times, in tons/year.
    """
    plants = producer.plants
    used = np.zeros_like(times)

    increments = itertools.chain(
        iterate_increments(plants, producer.increments),
        iterate_increments(plants, producer.pipeline),
    )

    for _, plant, increment in increments:
        production = plant.expectation.production[increment.origin]
        conversion = plant.expectation.feed_conversion[feed_name][increment.origin]
        share = calculate_running_share(plant, increment, times, first_pending)

        used += production * conversion * increment.count * share

    return used
