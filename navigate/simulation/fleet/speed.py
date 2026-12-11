# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Speed management: the speeds a vessel sails, as the bunkering LP chooses them.

A time-step's speeds pass through these steps, in order:

1. The time-step starts at the speeds the existing bunkering sailed the time-step
   before, or at the route's speeds (``update_operations``).
2. Where its fleet manages its speed, the vessel type gets speed bins around them
   (``calculate_speed_bins``), and the expected bunkering of each year may move its
   work to those the year can reach at the cost of the ship-years they take
   (``ship_year_cost``).
3. The choice of the time-step's own year becomes the year's operation
   (``apply_speed_decisions``), which the fleet evolution sizes the fleet to.
4. The energy demand and the bins are rebuilt at the technology the evolution left,
   the bins around that choice (``rebuild_energy_demand``), and the existing
   bunkering may move the work again.
5. The mean speed it sailed is where the next time-step starts
   (``record_speed_decisions``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.fleet._speed_mix import calculate_vessel_mix, mix_per_key
from navigate.simulation.fleet.operation import (
    Operations,
    calculate_operations,
    transfer_operations,
)
from navigate.simulation.fleet.ship_year_cost import awaits_calibration
from navigate.simulation.fleet.speed_bins import (
    build_speed_bins,
    calculate_reaches,
    rebuild_bins,
)
from navigate.simulation.fleet.speed_range import calculate_mean_speed, mean_to_speeds
from navigate.simulation.fleet.technology_effect import (
    FleetTechnology,
    approximates_technology,
    calculate_retrofit_ratios,
    derive_fleet_technology,
    transfer_booked_energy,
    transfer_residual_energy,
    update_fleet_energy_demand,
)
from navigate.util import HOUR_TO_DAY, divide_nonzero

if TYPE_CHECKING:
    from collections.abc import Mapping

    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._speed_mix import SpeedMix
    from navigate.simulation.fleet.speed_range import SpeedLimits, SpeedRange
    from navigate.simulation.fleet.technology_effect import RetrofitRatios
    from navigate.util.types_ import FloatArray


def update_operations(
    fleets: dict[str, Fleet],
    speed_limits: Mapping[str, SpeedLimits],
    speed_ranges: Mapping[str, SpeedRange],
    idx: int,
) -> None:
    """
    Update every vessel's operational profile to the speeds its time-step starts at.

    A vessel starts at the speeds its carried-over mean speed sets
    (``_find_start_mean``), or else at its route's speeds, held to its technical
    limits, as a route's reference speed may exceed the propulsion converter's power
    capacity or fall below its minimum load.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    speed_limits
        Speed limits of each vessel at the time-step, by its name.
    speed_ranges
        Speed range of each vessel whose fleet manages its speed at the time-step, by
        its name.
    idx
        Current time-step index.
    """
    for fleet in fleets.values():
        for vessel in fleet.vessels:
            limits = speed_limits[vessel.name]
            trip = limits.trip
            mu_start = _find_start_mean(fleet, vessel)

            if mu_start is None:
                speeds = np.clip(trip.speeds, limits.speeds_min, limits.speeds_max)

            else:
                speeds = mean_to_speeds(mu_start, speed_ranges[vessel.name])

            operations = calculate_operations(vessel, trip, speeds)
            transfer_operations(vessel, trip, operations, idx)


def calculate_speed_bins(
    fleets: dict[str, Fleet],
    speed_ranges: Mapping[str, SpeedRange],
    timeline: FloatArray,
    idx: int,
) -> None:
    """
    Calculate the speed bins of every vessel for the expected bunkering.

    A vessel whose fleet manages its speed gets bins around the operating point it
    starts at, out to the speeds the last year can reach, unless it awaits the
    calibration of its cost of a ship-year (``awaits_calibration``). Every other
    vessel has none.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    speed_ranges
        Speed range of each vessel whose fleet manages its speed at the time-step, by
        its name.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    ratios = calculate_retrofit_ratios(fleets, idx)

    for fleet in fleets.values():
        if fleet.allow_speed_management:
            _calculate_fleet_bins(fleet, ratios, speed_ranges, timeline, idx)
            continue

        for vessel in fleet.vessels:
            vessel.expectation.speed_bins = None


def apply_speed_decisions(
    fleets: dict[str, Fleet], speed_limits: Mapping[str, SpeedLimits], idx: int
) -> None:
    """
    Make the speeds the expected bunkering of the time-step chose the year's operation.

    The operating point of a vessel type with speed bins becomes the mix of the bins
    the expected bunkering of the time-step's own year moved its work to: each value
    of its operations a ship-year has, its times, voyages, cargo-miles and converter
    output, is the bins', each weighted by the share of the year a ship sails it. A
    ship of the mix carries less work where the mix is slower, so the fleet evolution
    sizes the fleet to carry its trade at the mix.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    speed_limits
        Speed limits of each vessel at the time-step, by its name.
    idx
        Current time-step index.
    """
    for fleet in fleets.values():
        for vessel in fleet.vessels:
            mix = calculate_vessel_mix(vessel, idx)

            if mix is None:
                continue

            trip = speed_limits[vessel.name].trip
            operations = _mix_operations(mix)

            transfer_operations(vessel, trip, operations, idx)


def rebuild_energy_demand(
    fleets: dict[str, Fleet], speed_ranges: Mapping[str, SpeedRange], idx: int
) -> None:
    """
    Rebuild every vessel's energy demand at the technology the time-step left.

    A fleet's energy demand is updated at its operating points
    (``update_fleet_energy_demand``), and its speed bins are rebuilt. The bins keep
    their speeds, with the operating point the mix the expected bunkering chose
    (``apply_speed_decisions``). Its residual energy and shore-power potential become
    the same mix of the rebuilt bins', so that the existing bunkering takes it as
    exactly a mix of its bins: where a technology saturates, the residual of a mix
    differs from the mix of residuals. The fleets that approximate their technology
    follow the others, whose rebuilt operating points set the retrofit ratios that
    each of their vessels takes, with bins or without.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    speed_ranges
        Speed range of each vessel whose fleet manages its speed at the time-step, by
        its name.
    idx
        Current time-step index.
    """
    for fleet in fleets.values():
        if not approximates_technology(fleet):
            technology = derive_fleet_technology(fleet, None)
            update_fleet_energy_demand(fleet, technology, idx)
            _rebuild_fleet_bins(fleet, technology, speed_ranges, idx)

    ratios = calculate_retrofit_ratios(fleets, idx)

    for fleet in fleets.values():
        if approximates_technology(fleet):
            technology = derive_fleet_technology(fleet, ratios)
            update_fleet_energy_demand(fleet, technology, idx)
            _rebuild_fleet_bins(fleet, technology, speed_ranges, idx)


def record_speed_decisions(
    fleets: dict[str, Fleet], speed_ranges: Mapping[str, SpeedRange], idx: int
) -> None:
    """
    Record the speeds the existing bunkering sailed, and carry them to the next step.

    The operations stay what was decided: the cargo-miles of a ship are the work it
    carries, and the bunkering's energy, mass and emissions per ship include the
    ship-years the work took.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    speed_ranges
        Speed range of each vessel whose fleet manages its speed at the time-step, by
        its name.
    idx
        Current time-step index.
    """
    for fleet in fleets.values():
        for vessel in fleet.vessels:
            mix = calculate_vessel_mix(vessel, idx)

            _carry_over_speed(vessel, mix)

            if fleet.allow_speed_management:
                speed_range = speed_ranges[vessel.name]
                _record_speed_results(vessel, speed_range, mix, idx)


def _find_start_mean(fleet: Fleet, vessel: Vessel) -> float | None:
    """
    Find the unclipped mean speed a vessel's time-step starts at.

    Under speed management, a vessel starts at the unclipped mean speed of the bins
    it sailed the time-step before (``_carry_over_speed``). It starts at its
    route's speeds where its fleet does not manage its speed, where it sailed no
    bins the time-step before, and while it awaits the calibration of its cost of a
    ship-year, which takes the route's speeds as optimal (``awaits_calibration``).

    Parameters
    ----------
    fleet
        Fleet of the vessel.
    vessel
        Vessel whose start is found.

    Returns
    -------
    float | None
        Unclipped mean speed, in knots; None where the vessel starts at its route's
        speeds.
    """
    if not fleet.allow_speed_management or awaits_calibration(fleet, vessel):
        return None

    mu_carried = vessel.expectation.speed_mean_unclipped
    return None if np.isnan(mu_carried) else mu_carried


def _calculate_fleet_bins(
    fleet: Fleet,
    ratios: RetrofitRatios,
    speed_ranges: Mapping[str, SpeedRange],
    timeline: FloatArray,
    idx: int,
) -> None:
    """
    Calculate the speed bins of every vessel of a fleet that manages its speed.

    The bins of a vessel starting at its route's speeds lie around the route's mean
    speed.

    Parameters
    ----------
    fleet
        Fleet whose vessels' bins are calculated.
    ratios
        Ratio of residual to operational energy over the retrofit fleets per energy
        demand type, at sea and in port, fraction.
    speed_ranges
        Speed range of each vessel whose fleet manages its speed at the time-step, by
        its name.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    technology = derive_fleet_technology(fleet, ratios)
    reaches = calculate_reaches(fleet, timeline, idx)

    for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
        expectation = vessel.expectation

        if awaits_calibration(fleet, vessel):
            expectation.speed_bins = None
            continue

        speed_range = speed_ranges[vessel.name]
        mu_carried = _find_start_mean(fleet, vessel)
        mu_start = speed_range.mu_route if mu_carried is None else mu_carried

        expectation.speed_bins = build_speed_bins(
            vessel,
            technology,
            increments,
            speed_range,
            mu_start,
            reaches,
            fleet.speed_bins,
            idx,
        )


def _rebuild_fleet_bins(
    fleet: Fleet,
    technology: FleetTechnology,
    speed_ranges: Mapping[str, SpeedRange],
    idx: int,
) -> None:
    """
    Rebuild the speed bins of every vessel of a fleet around the mix chosen.

    Parameters
    ----------
    fleet
        Fleet whose vessels' bins are rebuilt.
    technology
        How the fleet's technology acts on the energy of its vessels.
    speed_ranges
        Speed range of each vessel whose fleet manages its speed at the time-step, by
        its name.
    idx
        Current time-step index.
    """
    for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
        mix = calculate_vessel_mix(vessel, idx)

        if mix is None:
            continue

        speed_range = speed_ranges[vessel.name]
        bins = rebuild_bins(
            vessel, technology, increments, speed_range, mix.bins, mix.time_shares
        )

        vessel.expectation.speed_bins = bins
        _transfer_mixed_operating_energy(vessel, bins, idx)


def _transfer_mixed_operating_energy(vessel: Vessel, bins: SpeedBins, idx: int) -> None:
    """
    Write the operating point's energies and potential as the mix of its bins'.

    The energies are the residual energy and the energy the bunkering LP books.

    Parameters
    ----------
    vessel
        Vessel whose operating point is written.
    bins
        Bins of the vessel, of which the operating point is a mix.
    idx
        Current time-step index.
    """
    shares = bins.operating_shares

    sea = mix_per_key(bins.energy_sea_condition, shares)
    sea_leg = mix_per_key(bins.energy_sea_leg, shares)
    port = mix_per_key(bins.energy_port, shares)
    potential = bins.shore_power_potential_port @ shares

    booked_sea_leg = mix_per_key(bins.booked_energy_sea_leg, shares)
    booked_port = mix_per_key(bins.booked_energy_port, shares)

    transfer_residual_energy(vessel, sea, sea_leg, port, idx)
    transfer_booked_energy(vessel, booked_sea_leg, booked_port, idx)
    vessel.expectation.shore_power_potential_port.at[idx:] = potential


def _mix_operations(mix: SpeedMix) -> Operations:
    """
    Calculate the operational profile of a ship sailing a mix of bins.

    Each value a ship-year has is the bins' weighted by the share of the year a ship
    sails each. The speed in a condition is the sea miles over the sea time sailed
    in it, and the distribution the share of the sea time in each condition.

    Parameters
    ----------
    mix
        Mix of the vessel's bins.

    Returns
    -------
    Operations
        Operational profile of the mix.
    """
    bins = mix.bins
    time_shares = mix.time_shares

    hours_sea = bins.time_sea_condition / HOUR_TO_DAY
    sea_miles = (hours_sea * bins.speeds_condition) @ time_shares
    times_sea = bins.time_sea_condition @ time_shares

    operations = Operations()

    operations.speeds = divide_nonzero(sea_miles, hours_sea @ time_shares)
    operations.distribution = times_sea / np.sum(times_sea)
    operations.distances = sea_miles
    operations.times_sea = times_sea
    operations.times_port = bins.time_port @ time_shares
    operations.voyages = float(bins.voyages @ time_shares)

    operations.cargo_miles = float(bins.cargo_miles @ time_shares)
    operations.cargo_miles_leg = bins.cargo_miles_leg @ time_shares
    operations.cargo_miles_leg_nominal = bins.cargo_miles_leg_nominal @ time_shares

    operations.energy_sea = mix_per_key(bins.raw_energy_sea_condition, time_shares)
    operations.energy_port = mix_per_key(bins.raw_energy_port, time_shares)

    return operations


def _carry_over_speed(vessel: Vessel, mix: SpeedMix | None) -> None:
    """
    Carry the unclipped mean speed a vessel sailed over to the next time-step.

    The unclipped mean speed of a mix is its bins', each weighted by the share of
    the year a ship sails it: a bin's own where it sailed one, whose mean speed
    differs from its unclipped one where the speed limits clip a condition. A vessel
    that sailed no bins carries none over, and the next time-step starts it at its
    route's speeds (``_find_start_mean``).

    Parameters
    ----------
    vessel
        Vessel type whose speed is carried over.
    mix
        Mix of its bins the existing bunkering sailed; None where it had none.
    """
    if mix is None:
        mu_sailed = np.nan
    else:
        mu_sailed = float(mix.bins.speed_mean_unclipped @ mix.time_shares)

    vessel.expectation.speed_mean_unclipped = mu_sailed


def _record_speed_results(
    vessel: Vessel, speed_range: SpeedRange, mix: SpeedMix | None, idx: int
) -> None:
    """
    Record the speeds a vessel type sailed in the existing bunkering.

    The mean speed of a mix is the bins' mean speeds, each weighted by the share of
    the year a ship sails it. The lowest and highest speeds are those of the
    conditions taking sea time in the bins sailed, and the minimum and maximum
    speeds their technical limits.

    Parameters
    ----------
    vessel
        Vessel type recorded.
    speed_range
        Speed range of the vessel type at the time-step.
    mix
        Mix of its bins the existing bunkering sailed; None where it had none.
    idx
        Current time-step index.
    """
    limits = speed_range.limits
    sailed = limits.trip.sailed

    if mix is None:
        speeds = np.array(vessel.expectation.speeds_condition.at[idx], dtype=float)
        speeds_sailed = speeds[:, np.newaxis]
        speed_mean = calculate_mean_speed(speeds, speed_range)
        ship_years = 1.0

    else:
        bins = mix.bins
        speeds_sailed = bins.speeds_condition[:, mix.time_shares > 0.0]
        speed_mean = float(bins.speed_mean @ mix.time_shares)
        ship_years = mix.ship_years

    results = vessel.results

    results.minimum_speed[idx] = np.min(limits.speeds_min[sailed])
    results.maximum_speed[idx] = np.max(limits.speeds_max[sailed])
    results.actual_speed[idx] = speed_mean
    results.lowest_speed[idx] = np.min(speeds_sailed[sailed])
    results.highest_speed[idx] = np.max(speeds_sailed[sailed])
    results.ship_years[idx] = ship_years
