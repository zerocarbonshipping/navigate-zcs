# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Power capacity checks and technical speed limits of vessels."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core import Expression, Scalar
from navigate.core.enum_ import PORT_ENERGY_DEMANDS, EnergyDemandID
from navigate.core.node_type import is_surface, is_variable
from navigate.exceptions import PowerCapacityError
from navigate.simulation.fleet._trip import derive_reference_trip
from navigate.util import (
    drop_negligible,
    energy_to_power,
    power_to_energy,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.nodes.converter import Converter
    from navigate.core.nodes.curve import Curve
    from navigate.core.nodes.route import Route
    from navigate.core.nodes.surface import Surface
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._trip import ReferenceTrip
    from navigate.util.types_ import BoolArray, FloatArray, FloatLike


class _SailedDemands(NamedTuple):
    """The energy demands of an operating point, their times and their labels."""

    energies_sea: Mapping[EnergyDemandID, Sequence[float] | FloatArray]
    energies_port: Mapping[EnergyDemandID, Sequence[float] | FloatArray]
    times_sea: Sequence[float] | FloatArray
    times_port: Sequence[float] | FloatArray
    labels_sea: list[str]
    labels_port: list[str]


def calculate_mean_speed_bounds(
    speeds_min: FloatArray,
    speeds_max: FloatArray,
    speeds: FloatArray,
) -> tuple[float, float]:
    """
    Calculate a vessel's minimum and maximum mean speed from its speed limits.

    Only the conditions that take sea time are passed: a condition with a zero time
    share bounds no speed.

    Parameters
    ----------
    speeds_min
        Minimum speed per sailed condition, in knots.
    speeds_max
        Maximum speed per sailed condition, in knots.
    speeds
        Speed per sailed condition, in knots.

    Returns
    -------
    tuple[float, float]
        Minimum and maximum mean speed achievable by the vessel, in knots.
    """
    low = np.min(speeds_min)
    high = np.max(speeds_max)

    if np.isfinite(low) and np.isfinite(high) and low < high:
        return low, high

    # limits that are infinite or inverted fall back on the envelope of the given speeds
    return np.min(speeds), np.max(speeds)


def calculate_speed_limits(
    vessel: Vessel, trip: ReferenceTrip
) -> tuple[FloatArray, FloatArray]:
    """
    Calculate a vessel's minimum and maximum speed in each sailing condition.

    The propulsion load sets the limits. Where it sets no minimum speed above 0 knots,
    the lowest reference speed of the conditions the route sails is the minimum
    instead, up to the maximum: a leg sailed at 0 knots or below takes no sea time and
    costs nothing, so a search for the cheapest speed would leave it out rather than
    sail it.

    Parameters
    ----------
    vessel
        Vessel whose speed limits are calculated.
    trip
        Reference trip holding the sailing conditions.

    Returns
    -------
    tuple[FloatArray, FloatArray]
        Minimum and maximum speed per condition, in knots.
    """
    speeds_min, speeds_max = _calculate_technical_speed_limits(vessel, trip)
    speeds_lowest = np.minimum(np.min(trip.speeds[trip.sailed]), speeds_max)

    return np.where(speeds_min > 0.0, speeds_min, speeds_lowest), speeds_max


def verify_power_capacity(vessels: list[Vessel], idx: int) -> None:
    """
    Verify converter power capacity of each vessel at a time step.

    Checking at the current time-step alone covers every LP built from it: a
    vessel-expectation write at a time-step broadcasts over the remaining horizon, so
    each future expected-bunkering build reads the same demands and times.

    Parameters
    ----------
    vessels
        Vessels entering a bunkering LP of the time-step.
    idx
        Current time-step index.

    Raises
    ------
    PowerCapacityError
        If any vessel has an energy demand that exceeds what its serving converter
        can deliver.
    """
    for vessel in vessels:
        _verify_vessel_power_capacity(vessel, idx)


def _verify_vessel_power_capacity(vessel: Vessel, idx: int) -> None:
    """
    Verify that installed converter power covers every energy demand of a vessel.

    Each demand is compared per sailing condition and per port: the energy a converter
    delivers over a step cannot exceed its power capacity times the time spent on that
    step. Since speed, and thus load, is constant within a condition, the comparison
    per condition bounds the load at every operating speed. Port demands must fit the
    onboard converter alone; shore power gives no allowance. A route-wide condition
    overloaded alike on several legs is reported once.

    A vessel with speed bins sails each bin its operating point holds a share of the
    year at, and is verified at each: the operating point, a mix of them, may fit the
    converters where one of them does not.

    Parameters
    ----------
    vessel
        Vessel whose energy demands are verified.
    idx
        Current time-step index.

    Raises
    ------
    PowerCapacityError
        If any energy demand exceeds what the serving converter can deliver.
    """
    overloads: list[str] = []

    for demands in _list_sailed_demands(vessel, idx):
        overloads += _find_demand_overloads(vessel, demands)

    if overloads:
        details = "\n".join(dict.fromkeys(overloads))
        raise PowerCapacityError(
            f"{vessel}: energy demand exceeds installed converter power:\n{details}"
        )


def _list_sailed_demands(vessel: Vessel, idx: int) -> list[_SailedDemands]:
    """
    List the energy demands a vessel sails at a time-step, with their labels.

    Parameters
    ----------
    vessel
        Vessel whose demands are listed.
    idx
        Current time-step index.

    Returns
    -------
    list[_SailedDemands]
        The demands of the operating point, or of each speed bin it sails.
    """
    expectation = vessel.expectation
    bins = expectation.speed_bins

    labels_sea = _name_conditions(vessel.route)
    labels_port = [f"port {port}" for port in vessel.route.ports]

    if bins is None:
        operating_point = _SailedDemands(
            expectation.energy_sea_condition.at[idx],
            expectation.energy_port.at[idx],
            expectation.time_sea_condition.at[idx],
            expectation.time_port.at[idx],
            labels_sea,
            labels_port,
        )
        return [operating_point]

    sailed = []

    for k, share in enumerate(bins.operating_shares):
        if share == 0.0:
            continue

        speed = f" at a mean speed of {bins.speed_mean[k]:.2f} knots"

        bin_k = _SailedDemands(
            _select_bin(bins.energy_sea_condition, k),
            _select_bin(bins.energy_port, k),
            bins.time_sea_condition[..., k],
            bins.time_port[..., k],
            [label + speed for label in labels_sea],
            [label + speed for label in labels_port],
        )
        sailed.append(bin_k)

    return sailed


def _find_demand_overloads(vessel: Vessel, demands: _SailedDemands) -> list[str]:
    """
    Find the energy demands of an operating point that exceed a converter's power.

    Parameters
    ----------
    vessel
        Vessel whose converters serve the demands.
    demands
        Energy demands of the operating point, with their times and labels.

    Returns
    -------
    list[str]
        One message per overloaded step.
    """
    places = (
        (demands.energies_sea, demands.times_sea, demands.labels_sea, EnergyDemandID),
        (
            demands.energies_port,
            demands.times_port,
            demands.labels_port,
            PORT_ENERGY_DEMANDS,
        ),
    )

    overloads: list[str] = []

    for energies, times, labels, demand_types in places:
        for demand_type in demand_types:
            converter = vessel.get_converter(demand_type)
            demand = energies[demand_type]
            overloads += _find_overloads(converter, demand_type, demand, times, labels)

    return overloads


def _select_bin(
    energies: Mapping[EnergyDemandID, FloatArray], k: int
) -> dict[EnergyDemandID, FloatArray]:
    """Select the energy of one speed bin per energy demand type."""
    return {key: value[..., k] for key, value in energies.items()}


def exceeds_power_capacity(
    vessel: Vessel,
    energies_sea: Mapping[EnergyDemandID, FloatArray],
    energies_port: Mapping[EnergyDemandID, FloatArray],
    times_sea: FloatArray,
    times_port: FloatArray,
) -> BoolArray:
    """
    Check whether operating points of a vessel demand more than its converters deliver.

    The check ``verify_power_capacity`` makes, for operating points stacked on the
    last axis of the demands and times.

    Parameters
    ----------
    vessel
        Vessel whose converters serve the demands.
    energies_sea
        Energy demand at sea per energy demand type, the condition axis first, in
        GJ/year.
    energies_port
        Energy demand in port per energy demand type, the port axis first, in
        GJ/year.
    times_sea
        Time at sea in each condition, the condition axis first, in days/year.
    times_port
        Time in each port, the port axis first, in days/year.

    Returns
    -------
    BoolArray
        Whether each operating point demands more than a converter delivers on a
        condition or in a port.
    """
    places = (
        (energies_sea, times_sea, EnergyDemandID),
        (energies_port, times_port, PORT_ENERGY_DEMANDS),
    )

    overloaded = np.zeros(times_sea.shape[1:], dtype=bool)

    for energies, times, demand_types in places:
        for demand_type in demand_types:
            converter = vessel.get_converter(demand_type)
            exceeds = _exceeds_deliverable(converter, energies[demand_type], times)
            overloaded |= np.any(exceeds, axis=0)

    return overloaded


def verify_speed_limits(vessels: list[Vessel]) -> None:
    """
    Verify that each vessel's propulsion converter moves it in every condition it sails.

    Parameters
    ----------
    vessels
        Vessels whose technical speed limits are verified.

    Raises
    ------
    PowerCapacityError
        If any vessel's maximum speed is 0 in a condition it sails.
    """
    for vessel in vessels:
        _verify_vessel_speed_limits(vessel)


def _verify_vessel_speed_limits(vessel: Vessel) -> None:
    """
    Verify that a vessel's propulsion converter moves it in every condition it sails.

    The reverse lookup of the power capacity clamps to the load's lowest speed, so where
    the load at speed 0 already reaches the power capacity, the maximum speed is 0, at
    which the vessel covers no distance.

    Parameters
    ----------
    vessel
        Vessel whose technical speed limits are verified.

    Raises
    ------
    PowerCapacityError
        If the maximum speed is 0 in a condition the vessel sails.
    """
    trip = derive_reference_trip(vessel.route)
    _, speeds_max = _calculate_technical_speed_limits(vessel, trip)

    stalled = trip.sailed & (speeds_max <= 0.0)

    if not np.any(stalled):
        return

    converter = vessel.propulsion_converter
    power_capacity = converter.power_capacity.get()
    labels = _name_conditions(vessel.route)

    details = "\n".join(f"  {labels[index]}" for index in np.flatnonzero(stalled))
    raise PowerCapacityError(
        f"{vessel}: {converter} with {power_capacity:.2f} MW installed propels the"
        f" vessel at no speed above 0 knots on:\n{details}"
    )


def get_total_power_capacity(vessel: Vessel) -> float:
    """
    Return the total installed converter power capacity of a vessel.

    Parameters
    ----------
    vessel
        Vessel whose converters are summed.

    Returns
    -------
    float
        Total installed power across the converters, in MW.
    """
    return sum(converter.power_capacity.get() for converter in vessel.get_converters())


def _calculate_technical_speed_limits(
    vessel: Vessel, trip: ReferenceTrip
) -> tuple[FloatArray, FloatArray]:
    """
    Calculate a vessel's minimum and maximum achievable speed from its propulsion load.

    Only the propulsion load sets the limits: a minimum load on the electrical or heat
    converter is ignored, although in extreme cases it could bind the speed.

    Parameters
    ----------
    vessel
        Vessel whose speed limits are calculated.
    trip
        Reference trip holding the sailing conditions.

    Returns
    -------
    tuple[FloatArray, FloatArray]
        Minimum and maximum speed per condition, in knots.
    """
    load = vessel.propulsion_load

    # a scalar or variable load has no speed to look up, and an expression can only
    # be evaluated, not read as a table
    if isinstance(load, Expression | Scalar) or is_variable(load):
        return _unbounded_speed_limits(trip)

    # the load is a Curve or a Surface
    converter = vessel.propulsion_converter
    minimum_load = converter.minimum_load
    power_max = converter.power_capacity.get()

    # the power capacity may cap the speed below the load's largest speed
    speed_max = _calculate_speed_at_power(load, power_max, trip)
    speed_min = None

    if minimum_load is not None:
        power_min = minimum_load.get() * power_max
        speed_min = _calculate_speed_at_power(load, power_min, trip)

    # without a minimum load, or when the reverse lookup returns None for a load that
    # is not strictly increasing, the load's own speed range applies
    if speed_min is None:
        speed_min = load.x[0]

    if speed_max is None:
        speed_max = load.x[-1]

    # the limits are per condition, as the capacity utilization moves the power limit
    return (
        _expand_speed_to_conditions(trip, speed_min),
        _expand_speed_to_conditions(trip, speed_max),
    )


def _unbounded_speed_limits(trip: ReferenceTrip) -> tuple[FloatArray, FloatArray]:
    """
    Give a vessel no technical speed limit, expanded to one value per condition.

    Parameters
    ----------
    trip
        Reference trip holding the sailing conditions.

    Returns
    -------
    tuple[FloatArray, FloatArray]
        Minimum and maximum speed per condition, both unbounded.
    """
    return (
        _expand_speed_to_conditions(trip, -np.inf),
        _expand_speed_to_conditions(trip, np.inf),
    )


def _calculate_speed_at_power(
    load: Curve | Surface, power: float, trip: ReferenceTrip
) -> FloatLike | None:
    """
    Calculate the vessel speed at which a given power is reached.

    Parameters
    ----------
    load
        Propulsion load of the vessel.
    power
        Minimum or maximum power of the converter, in MW.
    trip
        Reference trip holding the capacity utilizations.

    Returns
    -------
    FloatLike | None
        The speed at which the power is reached, in knots, one per capacity utilization
        for a surface, or `None` when the load is not strictly increasing.
    """
    if is_surface(load):
        return load.reverse_lookup(power, y=trip.utilizations)

    return load.reverse_lookup(power)


def _expand_speed_to_conditions(trip: ReferenceTrip, speed: FloatLike) -> FloatArray:
    """
    Give a speed as one value per sailing condition.

    Parameters
    ----------
    trip
        Reference trip holding the sailing conditions.
    speed
        One speed for every condition, or one speed per condition, in knots.

    Returns
    -------
    FloatArray
        Speed per condition, in knots.
    """
    return np.full(len(trip.speeds), speed, dtype=float)


def _find_overloads(
    converter: Converter,
    demand_type: EnergyDemandID,
    energies: Sequence[float] | FloatArray,
    times: Sequence[float] | FloatArray,
    labels: list[str],
) -> list[str]:
    """
    Find the steps where an energy demand exceeds a converter's deliverable energy.

    Parameters
    ----------
    converter
        Converter serving the demand.
    demand_type
        Energy demand type being verified.
    energies
        Energy demand per step, in GJ/year.
    times
        Time spent on each step, in days/year.
    labels
        Name of each step, used in the overload messages.

    Returns
    -------
    list[str]
        One message per overloaded step.
    """
    power_capacity = converter.power_capacity.get()
    demand_name = demand_type.name.lower()
    overloads = []

    for label, energy, time in zip(labels, energies, times, strict=True):
        if not _exceeds_deliverable(converter, energy, time):
            continue

        implied_power = energy_to_power(energy, time) if time > 0.0 else np.inf
        overloads.append(
            f"  {demand_name} demand on {label} requires "
            f"{implied_power:.2f} MW but {converter} has "
            f"{power_capacity:.2f} MW installed."
        )

    return overloads


def _exceeds_deliverable(
    converter: Converter, energies: FloatLike, times: FloatLike
) -> BoolArray:
    """
    Check whether energy demands exceed what a converter delivers over their times.

    Parameters
    ----------
    converter
        Converter serving the demands.
    energies
        Energy demand of each step, in GJ/year.
    times
        Time spent on each step, in days/year.

    Returns
    -------
    BoolArray
        Whether each demand exceeds the converter's power capacity over its time, in
        the shape of the demands (0-d for a scalar demand).
    """
    deliverable = power_to_energy(converter.power_capacity.get(), times)
    return drop_negligible(energies - deliverable, deliverable) > 0.0


def _name_conditions(route: Route) -> list[str]:
    """
    Name each sailing condition of a route as its deck states it.

    A condition that is the only one on its leg is that leg, named by its ports; any
    other condition is named by its entry in the leg's speed Curve.

    Parameters
    ----------
    route
        Route holding the sailing conditions.

    Returns
    -------
    list[str]
        Name of each condition, in the order of `Route.get_conditions`.
    """
    legs = route.get_legs()
    ports = route.ports

    names = []
    for leg, entry in route.get_conditions():
        origin, destination = legs[leg]
        leg_name = f"the leg from {ports[origin]} to {ports[destination]}"

        if route.conditions_per_leg[leg] == 1:
            names.append(leg_name)
        else:
            names.append(f"condition {entry} on {leg_name}")

    return names
