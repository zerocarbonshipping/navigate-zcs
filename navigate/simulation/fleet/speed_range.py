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

The speed limits and the speed range read only a vessel's route, loads, converters
and nominal capacity, which only the events before a time-step change, and
calculators whose time the time-step assigns at its start. Derived after that, they
hold for the whole time-step, so a time-step derives them once
(``derive_speed_limits``, ``derive_speed_ranges``) and passes them to what reads
them.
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
    from collections.abc import Mapping

    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._trip import ReferenceTrip
    from navigate.util.types_ import FloatArray


@dataclass(frozen=True)
class SpeedLimits:
    """
    The speeds a vessel can sail each condition of its route at.

    Attributes
    ----------
    trip
        Reference trip of the vessel's route.
    speeds_min
        Technical minimum speed in each condition, in knots.
    speeds_max
        Technical maximum speed in each condition, in knots.
    """

    trip: ReferenceTrip
    speeds_min: FloatArray
    speeds_max: FloatArray


@dataclass(frozen=True)
class SpeedRange:
    """
    The mean speeds a vessel can sail at, by its route and its speed limits.

    Attributes
    ----------
    limits
        Speed limits of the vessel.
    distribution
        Share of the sea time in each condition at the route's reference speeds, the
        weights of a mean speed.
    mu_route
        Mean of the route's reference speeds, in knots.
    deltas
        Reference speed in each condition less mu_route, in knots.
    mu_low
        Lowest mean speed the technical limits allow, in knots.
    mu_high
        Highest mean speed the technical limits allow, in knots.
    """

    limits: SpeedLimits
    distribution: FloatArray
    mu_route: float
    deltas: FloatArray
    mu_low: float
    mu_high: float


def derive_speed_limits(fleets: dict[str, Fleet]) -> dict[str, SpeedLimits]:
    """
    Derive the speed limits of every vessel of the fleets for a time-step.

    The limits read the route, the propulsion load and the propulsion converter's
    power capacity and minimum load (``calculate_speed_limits``). Every vessel has
    them, as its operations start each time-step at speeds held to them.

    Parameters
    ----------
    fleets
        All fleets in the simulation.

    Returns
    -------
    dict[str, SpeedLimits]
        Speed limits of each vessel, by its name.
    """
    speed_limits = {}

    for fleet in fleets.values():
        for vessel in fleet.vessels:
            trip = derive_reference_trip(vessel.route)
            speeds_min, speeds_max = calculate_speed_limits(vessel, trip)
            speed_limits[vessel.name] = SpeedLimits(trip, speeds_min, speeds_max)

    return speed_limits


def derive_speed_ranges(
    fleets: dict[str, Fleet], speed_limits: Mapping[str, SpeedLimits]
) -> dict[str, SpeedRange]:
    """
    Derive the speed range of every vessel whose fleet manages its speed.

    Beside the speed limits, a range sails the route's reference speeds as they are
    (``calculate_operations``), which reads the vessel's nominal capacity and
    evaluates its propulsion, electrical and heat loads at those speeds. Only a fleet
    that manages its speed chooses a mean speed, so only its vessels have a range:
    a reference speed beyond a load's table is read for no other vessel.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    speed_limits
        Speed limits of each vessel at the time-step, by its name.

    Returns
    -------
    dict[str, SpeedRange]
        Speed range of each vessel whose fleet manages its speed, by its name.
    """
    speed_ranges = {}

    for fleet in fleets.values():
        if not fleet.allow_speed_management:
            continue

        for vessel in fleet.vessels:
            limits = speed_limits[vessel.name]
            speed_ranges[vessel.name] = _derive_speed_range(vessel, limits)

    return speed_ranges


def _derive_speed_range(vessel: Vessel, limits: SpeedLimits) -> SpeedRange:
    """
    Derive the mean speeds a vessel can sail at from its route and its speed limits.

    Parameters
    ----------
    vessel
        Vessel whose speed range is derived.
    limits
        Speed limits of the vessel.

    Returns
    -------
    SpeedRange
        Speed range of the vessel.
    """
    trip = limits.trip

    # the deltas come from the route's reference speeds, which reflect the user's
    # assumptions, and not from the speeds sailed, which the limits may clip
    distribution = calculate_operations(vessel, trip, trip.speeds).distribution
    mu_route = float(np.average(trip.speeds, weights=distribution))
    deltas = trip.speeds - mu_route

    # the limits of the conditions that take sea time bound the mean speed
    sailed = trip.sailed
    mu_low, mu_high = calculate_mean_speed_bounds(
        limits.speeds_min[sailed], limits.speeds_max[sailed], trip.speeds[sailed]
    )

    return SpeedRange(limits, distribution, mu_route, deltas, mu_low, mu_high)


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
    limits = speed_range.limits
    speeds = mu + speed_range.deltas

    return np.clip(speeds, limits.speeds_min, limits.speeds_max)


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
