# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The speeds a vessel can sail at, and the speed in each condition a mean speed sets.

A mean speed mu sets the speed in each sailing condition at mu plus the condition's
reference speed less the route's mean mu_route, within the condition's technical
speed limits (``mean_to_speeds``). A mean speed weights the speeds of the conditions
by the share of the sea time in each at the route's reference speeds
(``calculate_mean_speed``), so the mean of the speeds mu sets is mu where no limit
clips a condition. The technical limits of the conditions that take sea time bound
the mean speeds, from mu_low to mu_high.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.fleet._trip import derive_reference_trip
from navigate.simulation.fleet.operation import calculate_operations
from navigate.simulation.fleet.power import (
    calculate_mean_speed_bounds,
    calculate_speed_limits,
)

if TYPE_CHECKING:
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._trip import ReferenceTrip
    from navigate.util.types_ import FloatArray


@dataclass(frozen=True)
class SpeedRange:
    """
    The speeds a vessel can sail at, by its route and its technical speed limits.

    Attributes
    ----------
    trip
        Reference trip of the vessel's route.
    distribution
        Share of the sea time in each condition at the route's reference speeds, the
        weights of a mean speed.
    mu_route
        Mean of the route's reference speeds, in knots.
    deltas
        Reference speed in each condition less mu_route, in knots.
    speeds_min
        Technical minimum speed in each condition, in knots.
    speeds_max
        Technical maximum speed in each condition, in knots.
    mu_low
        Lowest mean speed the technical limits allow, in knots.
    mu_high
        Highest mean speed the technical limits allow, in knots.
    """

    trip: ReferenceTrip
    distribution: FloatArray
    mu_route: float
    deltas: FloatArray
    speeds_min: FloatArray
    speeds_max: FloatArray
    mu_low: float
    mu_high: float


def derive_speed_range(vessel: Vessel) -> SpeedRange:
    """
    Derive the speeds a vessel can sail at from its route and its loads.

    Parameters
    ----------
    vessel
        Vessel whose speed range is derived.

    Returns
    -------
    SpeedRange
        Speed range of the vessel.
    """
    trip = derive_reference_trip(vessel.route)

    # the deltas come from the route's reference speeds, which reflect the user's
    # assumptions, and not from the speeds sailed, which the limits may clip
    distribution = calculate_operations(vessel, trip, trip.speeds).distribution
    mu_route = float(np.average(trip.speeds, weights=distribution))
    deltas = trip.speeds - mu_route

    # the speed limits clip each condition's speed, and those of the conditions that
    # take sea time bound the mean speed
    sailed = trip.sailed
    speeds_min, speeds_max = calculate_speed_limits(vessel, trip)
    mu_low, mu_high = calculate_mean_speed_bounds(
        speeds_min[sailed], speeds_max[sailed], trip.speeds[sailed]
    )

    return SpeedRange(
        trip, distribution, mu_route, deltas, speeds_min, speeds_max, mu_low, mu_high
    )


def mean_to_speeds(mu: float, speed_range: SpeedRange) -> FloatArray:
    """
    Convert a mean speed to a speed per condition, within the speed limits.

    Parameters
    ----------
    mu
        Mean speed, in knots.
    speed_range
        Speed range of the vessel.

    Returns
    -------
    FloatArray
        Speed in each condition, in knots.
    """
    speeds = mu + speed_range.deltas
    return np.clip(speeds, speed_range.speeds_min, speed_range.speeds_max)


def calculate_mean_speed(speeds: FloatArray, speed_range: SpeedRange) -> float:
    """
    Calculate the mean of speeds per condition, weighted as a mean speed.

    Parameters
    ----------
    speeds
        Speed in each condition, in knots.
    speed_range
        Speed range of the vessel.

    Returns
    -------
    float
        Mean speed, in knots.
    """
    return float(np.average(speeds, weights=speed_range.distribution))
