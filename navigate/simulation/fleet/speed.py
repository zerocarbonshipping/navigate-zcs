# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Speed management: the speeds a vessel sails, as the bunkering LP chooses them.

A time-step starts at the speeds the vessel sailed the time-step before
(``update_operations``). Where its fleet manages its speed, the fleet offers the
expected bunkering speed bins around it (``speed_bins``), and the expected bunkering
of each year may move the vessel type's work to them at the cost of the ship-years
they take. The choice of the time-step's own year becomes the year's operation
(``apply_speed_decisions``), which the fleet evolution sizes the fleet to. The
existing bunkering is offered the bins again around that choice, and the mean speed
it sails is where the next time-step starts (``record_speed_decisions``).

Where the fleet takes the route's speed as optimal, a ship-year costs a calibrated
offset beyond its charter (``calibrate_ship_year_costs``), so that the route's speed
is optimal at the prices of the vessel type's first decision.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.fleet._speed_mix import calculate_speed_mix, mix_per_key
from navigate.simulation.fleet._trip import derive_reference_trip
from navigate.simulation.fleet.charter import calculate_ship_charter
from navigate.simulation.fleet.operation import (
    Operations,
    calculate_operations,
    transfer_operations,
)
from navigate.simulation.fleet.power import calculate_speed_limits
from navigate.simulation.fleet.shore_power import calculate_shore_power_limit
from navigate.simulation.fleet.speed_bins import (
    awaits_calibration,
    calculate_calibration_bins,
    derive_speed_range,
    mean_to_speeds,
)
from navigate.simulation.fleet.technology_effect import calculate_retrofit_ratios
from navigate.util import HOUR_TO_DAY, divide_nonzero

if TYPE_CHECKING:
    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.util.types_ import FloatArray

logger = logging.getLogger(__name__)


def update_operations(fleet: Fleet, vessel: Vessel, idx: int) -> None:
    """
    Update a vessel's operational profile at the speeds the time-step starts at.

    Under speed management, the vessel starts at the speeds of the nominal mean speed
    it sailed the time-step before (``SpeedBins``). Otherwise, until it has sailed
    one, and while it awaits the calibration of its cost of a ship-year, which takes
    the route's speed as optimal (``calibrate_ship_year_costs``), it sails its
    route's speeds, held to its technical limits, as a route's reference speed may
    exceed the propulsion converter's power capacity or fall below its minimum load,
    and its speed bins lie around the route's.

    Parameters
    ----------
    fleet
        Fleet of the vessel.
    vessel
        Vessel whose operational profile is updated.
    idx
        Current time-step index.
    """
    trip = derive_reference_trip(vessel.route)
    expectation = vessel.expectation
    speed_mean = expectation.speed_mean_nominal

    sails_route = (
        not fleet.allow_speed_management
        or np.isnan(speed_mean)
        or awaits_calibration(fleet, vessel)
    )

    if sails_route:
        expectation.speed_mean_nominal = np.nan

        speeds_min, speeds_max = calculate_speed_limits(vessel, trip)
        speeds = np.clip(trip.speeds, speeds_min, speeds_max)

    else:
        speeds = mean_to_speeds(speed_mean, derive_speed_range(vessel))

    operations = calculate_operations(vessel, trip, speeds)
    transfer_operations(vessel, trip, operations, idx)


def calibrate_ship_year_costs(
    fleets: dict[str, Fleet], time_step: float, idx: int
) -> None:
    """
    Calibrate the cost of a ship-year of each vessel type that awaits its calibration.

    A vessel type awaits it where its fleet takes the route's speed as optimal
    (``awaits_calibration``), and is calibrated at the first time-step the expected
    bunkering of the time-step's own year holds it, at that bunkering's prices
    (``_calibrate_ship_year_cost``). The offset of the cost over the charter is then
    held for the rest of the run. The vessel type sails the route's speed at that
    time-step, as neither bunkering offered it bins.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    time_step
        Current time-step size, in years.
    idx
        Current time-step index.
    """
    ratios = calculate_retrofit_ratios(fleets, idx)

    for fleet in fleets.values():
        if not fleet.allow_speed_management:
            continue

        counts = fleet.expectation.count

        for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
            is_held = counts[vessel.name, BunkerScopeID.EXPECTED][idx] > 0.0

            if not is_held or not awaits_calibration(fleet, vessel):
                continue

            bins = calculate_calibration_bins(
                fleet, vessel, increments, ratios, time_step, idx
            )
            cost = _calibrate_ship_year_cost(vessel, bins, idx)
            charter = calculate_ship_charter(vessel, idx)

            vessel.expectation.ship_year_cost_offset = cost - charter


def apply_speed_decisions(fleets: dict[str, Fleet], idx: int) -> None:
    """
    Make the speeds the expected bunkering of the time-step chose the year's operation.

    The operating point of a vessel type with speed bins becomes the mix of the bins
    the expected bunkering of the time-step's own year moved its work to
    (``calculate_speed_mix``): each value of its operations a ship-year has, its
    times, voyages, cargo-miles and converter output, is the bins', each weighted by
    the share of the year a ship sails it. A ship of the mix carries less work where
    the mix is slower, so the fleet evolution sizes the fleet to carry its trade at
    the mix.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    idx
        Current time-step index.
    """
    for fleet in fleets.values():
        for vessel in fleet.vessels:
            expectation = vessel.expectation
            bins = expectation.speed_bins

            if bins is None:
                continue

            mix = calculate_speed_mix(bins, expectation.speed_bin_shares[idx])

            trip = derive_reference_trip(vessel.route)
            operations = _mix_operations(bins, mix.time_shares)

            transfer_operations(vessel, trip, operations, idx)


def record_speed_decisions(fleets: dict[str, Fleet], idx: int) -> None:
    """
    Record the speeds the existing bunkering sailed, where the next time-step starts.

    The existing bunkering may move the work of the operating point, the mix the
    expected bunkering chose, to the bins again (``calculate_speed_mix``). Its mean
    speed is the mean of the bins' mean speeds, each weighted by the share of the
    year a ship sails it, and the next time-step starts at the speeds its nominal
    mean speed, weighted alike, sets (``update_operations``): a bin's own where it
    sailed one, whose mean speed differs from its nominal one where the speed limits
    clip a condition.
    The operations stay what was decided: the cargo-miles of a ship are the work it
    carries, and the bunkering's energy, mass and emissions per ship include the
    ship-years the work took. A vessel type without bins, awaiting the calibration
    of its cost of a ship-year, sails its route's speeds, and the next time-step
    starts at them (``update_operations``).

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    idx
        Current time-step index.
    """
    for fleet in fleets.values():
        if not fleet.allow_speed_management:
            continue

        for vessel in fleet.vessels:
            _record_vessel_speeds(vessel, idx)


def _calibrate_ship_year_cost(vessel: Vessel, bins: SpeedBins, idx: int) -> float:
    r"""
    Calibrate the cost of a ship-year at which the operating point's speed is optimal.

    With c_k what a ship-year at bin k costs at the prices of the expected bunkering
    of the time-step (``_price_bins``), C_k its cargo-miles and r the operating
    point's bin, the bunkering keeps the work of a ship-year at r rather than moving
    it to bin k while

        (C_r / C_k) (c_k + K) >= c_r + K

    with K the cost of a ship-year (``_moved_work`` in navigate.simulation.bunker).
    That bounds K by

        (c_k C_r - c_r C_k) / (C_k - C_r)

    from above for a faster bin, which carries more, and from below for a slower one.
    K is the midpoint of the bounds the bins next to the operating point set: the
    route's speed is then optimal at these prices, with equal slack in the cost of a
    ship-year to either side. A load table is linear between its speeds, so where
    both bins lie between the same two the bounds are equal and there is no slack:
    every speed between those two then costs the same, and the speed moves to one of
    them once a price or the charter changes. Where the bounds cross, as loads that
    are not convex make them, no K makes the route's speed optimal; the midpoint is
    taken and a warning logged.

    Where the operating point is at a technical limit, only the bin on the other
    side bounds K, and K is the charter held to that bound: the speed cannot move
    past the limit, so it takes no offset beyond what keeps it from moving away.
    Without a bin to either side, K is the charter.

    Parameters
    ----------
    vessel
        Vessel type calibrated.
    bins
        Its calibration bins, the operating point's the reference bin.
    idx
        Current time-step index.

    Returns
    -------
    float
        Cost of a ship-year, in currency/year.
    """
    costs = _price_bins(vessel, bins, idx)
    cargo_miles = bins.cargo_miles
    shares = bins.operating_shares

    cost_ref = costs @ shares
    cargo_miles_ref = cargo_miles @ shares

    excess = costs * cargo_miles_ref - cost_ref * cargo_miles
    gain = cargo_miles - cargo_miles_ref

    faster = gain > 0.0
    slower = gain < 0.0

    upper = float(np.min(excess[faster] / gain[faster], initial=np.inf))
    lower = float(np.max(excess[slower] / gain[slower], initial=-np.inf))

    if not (np.isfinite(lower) and np.isfinite(upper)):
        charter = calculate_ship_charter(vessel, idx)
        return float(np.clip(charter, lower, upper))

    if lower > upper:
        logger.warning(
            "%s: No cost of a ship-year makes the route's speed optimal, as the "
            "loads are not convex there: a slower speed bounds it from below at "
            "%.6g and a faster one from above at %.6g. The midpoint is taken.",
            vessel,
            lower,
            upper,
        )

    return (lower + upper) / 2.0


def _price_bins(vessel: Vessel, bins: SpeedBins, idx: int) -> FloatArray:
    """
    Price a ship-year at each bin at the prices of the expected bunkering.

    The prices are those of the expected bunkering of the time-step's own year: of
    the energy each leg and port needs and of the shore-power limit in each port,
    the latter zero or negative (``transfer_dual_solution`` in
    navigate.simulation.bunker).

    Parameters
    ----------
    vessel
        Vessel type priced.
    bins
        Its bins.
    idx
        Current time-step index.

    Returns
    -------
    FloatArray
        Cost of a ship-year at each bin, in currency/year.
    """
    expectation = vessel.expectation

    prices_sea = expectation.energy_conservation_pi_sea.at[idx]
    prices_port = expectation.energy_conservation_pi_port.at[idx]
    prices_limit = np.asarray(expectation.shore_power_limit_pi_port.at[idx])

    potential = bins.shore_power_potential_port
    limits = np.asarray(calculate_shore_power_limit(vessel, potential, idx))

    costs = prices_limit @ limits

    for key, prices in prices_sea.items():
        costs = costs + np.asarray(prices) @ bins.energy_sea_leg[key]

    for key, prices in prices_port.items():
        costs = costs + np.asarray(prices) @ bins.energy_port[key]

    return costs


def _mix_operations(bins: SpeedBins, time_shares: FloatArray) -> Operations:
    """
    Calculate the operational profile of a ship sailing a mix of bins.

    Each value a ship-year has is the bins' weighted by the share of the year a ship
    sails each. The speed in a condition is the sea miles over the sea time sailed
    in it, and the distribution the share of the sea time in each condition.

    Parameters
    ----------
    bins
        Bins of the vessel.
    time_shares
        Share of the year a ship sails each bin, fraction.

    Returns
    -------
    Operations
        Operational profile of the mix.
    """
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


def _record_vessel_speeds(vessel: Vessel, idx: int) -> None:
    """
    Record the speeds a vessel type sailed in the existing bunkering.

    The lowest and highest speeds are those of the conditions taking sea time in the
    bins sailed, and the minimum and maximum speeds their technical limits.

    Parameters
    ----------
    vessel
        Vessel type recorded.
    idx
        Current time-step index.
    """
    expectation = vessel.expectation
    bins = expectation.speed_bins
    speed_range = derive_speed_range(vessel)
    sailed = speed_range.trip.sailed

    if bins is None:
        speeds = np.array(expectation.speeds_condition.at[idx], dtype=float)
        speeds_sailed = speeds[:, np.newaxis]
        speed_mean = float(np.average(speeds, weights=speed_range.distribution))
        ship_years = 1.0

    else:
        mix = calculate_speed_mix(bins, expectation.speed_bin_shares[idx])
        time_shares = mix.time_shares

        speeds_sailed = bins.speeds_condition[:, time_shares > 0.0]
        speed_mean = float(bins.speed_mean @ time_shares)
        ship_years = mix.ship_years

        expectation.speed_mean_nominal = float(bins.speed_mean_nominal @ time_shares)

    results = vessel.results

    results.minimum_speed[idx] = np.min(speed_range.speeds_min[sailed])
    results.maximum_speed[idx] = np.max(speed_range.speeds_max[sailed])
    results.actual_speed[idx] = speed_mean
    results.lowest_speed[idx] = np.min(speeds_sailed[sailed])
    results.highest_speed[idx] = np.max(speeds_sailed[sailed])
    results.ship_years[idx] = ship_years
