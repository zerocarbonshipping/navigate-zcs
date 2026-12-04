# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The speed bins: the operating points a speed-managed vessel can move to in a time-step.

A bin sails the vessel's reference trip for a year at one mean speed, each condition at
the mean plus its reference speed's offset from the route's mean, within the technical
speed limits (``mean_to_speeds``). The bins lie around the operating point the
time-step starts at, the speeds of the previous time-step, which is the reference bin:
as many on each side, evenly spaced up to the fleet's maximum speed change over the
time-step, or up to the technical mean-speed bounds where the change is unlimited.

A bin's profile is calculated as the operating point's is, through the same functions:
its operations, its operational energy, and its residual energy and shore-power
potential at the vessel type's technology mixes, or at the retrofit ratios for a fleet
that approximates its technology. The reference bin keeps the operating point's speeds
exactly, so its profile is the operating point's. Bins of one mean speed, as clipping
to the limits makes them, are one bin, and a bin demanding more than a converter
delivers is dropped, the reference bin never.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.expectations.speed_bins import SpeedBins
from navigate.simulation.fleet._technology_mix import build_technology_effects
from navigate.simulation.fleet._trip import derive_reference_trip, sum_energy_per_leg
from navigate.simulation.fleet.charter import calculate_ship_year_cost
from navigate.simulation.fleet.operation import calculate_operations
from navigate.simulation.fleet.power import (
    calculate_mean_speed_bounds,
    calculate_speed_limits,
    exceeds_power_capacity,
)
from navigate.simulation.fleet.technology_effect import (
    approximate_residual_energy,
    approximates_technology,
    calculate_operational_energy,
    calculate_residual_energy,
    calculate_retrofit_ratios,
)
from navigate.util import subtract

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.increment import VesselIncrement
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._technology_mix import TechnologyEffects
    from navigate.simulation.fleet._trip import ReferenceTrip
    from navigate.util.types_ import BoolArray, FloatArray

type _RetrofitRatios = tuple[dict[EnergyDemandID, float], dict[EnergyDemandID, float]]


@dataclass(frozen=True)
class SpeedRange:
    """
    The speeds a vessel can sail at in a time-step, from its operating point.

    Attributes
    ----------
    trip
        Reference trip of the vessel's route.
    distribution
        Share of the sea time in each condition at the route's reference speeds, the
        weights of a mean speed.
    mu_route
        Mean of the route's reference speeds, in knots.
    mu_ref
        Mean speed the time-step starts at, in knots.
    deltas_ref
        Reference speed in each condition less the mean of the route's reference
        speeds, in knots.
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
    mu_ref: float
    deltas_ref: FloatArray
    speeds_min: FloatArray
    speeds_max: FloatArray
    mu_low: float
    mu_high: float


def calculate_speed_bins(fleets: dict[str, Fleet], time_step: float, idx: int) -> None:
    """
    Calculate the speed bins of every vessel whose fleet manages its speed.

    A vessel with bins also gets the cost of a ship-year, at which the bunkering LP
    charges the ship-years a bin needs beyond the operating point's for its work.
    Neither of its rates is forecast, so it holds from the time-step on. The vessels
    of a fleet without speed management have no bins.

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
        if fleet.allow_speed_management:
            _calculate_fleet_bins(fleet, ratios, time_step, idx)
            continue

        for vessel in fleet.vessels:
            vessel.expectation.speed_bins = None


def derive_speed_range(vessel: Vessel, idx: int) -> SpeedRange:
    """
    Derive the speeds a vessel can sail at in a time-step from its current state.

    Parameters
    ----------
    vessel
        Vessel whose speed range is derived.
    idx
        Current time-step index.

    Returns
    -------
    SpeedRange
        Speed range of the vessel.
    """
    trip = derive_reference_trip(vessel.route)
    expectation = vessel.expectation

    # the deltas come from the route's reference speeds, which reflect the user's
    # assumptions, and not from the current speeds, which speed management has
    # truncated to the speed limits
    distribution = calculate_operations(vessel, trip, trip.speeds).distribution
    mu_route = float(np.average(trip.speeds, weights=distribution))
    deltas_ref = trip.speeds - mu_route

    # the speed moves from the mean speed set at the previous time-step; before one
    # is first set, the distribution-weighted current speed stands in
    mu_ref = expectation.speed_mean
    if np.isnan(mu_ref):
        speeds_current = np.array(expectation.speeds_condition.at[idx], dtype=float)
        mu_ref = float(np.average(speeds_current, weights=distribution))

    # the speed limits truncate each condition's speed, and those of the conditions
    # that take sea time bound the mean speed
    sailed = trip.sailed
    speeds_min, speeds_max = calculate_speed_limits(vessel, trip)
    mu_low, mu_high = calculate_mean_speed_bounds(
        speeds_min[sailed], speeds_max[sailed], trip.speeds[sailed]
    )

    return SpeedRange(
        trip,
        distribution,
        mu_route,
        mu_ref,
        deltas_ref,
        speeds_min,
        speeds_max,
        mu_low,
        mu_high,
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
    speeds = mu + speed_range.deltas_ref
    return np.clip(speeds, speed_range.speeds_min, speed_range.speeds_max)


def _calculate_fleet_bins(
    fleet: Fleet, ratios: _RetrofitRatios, time_step: float, idx: int
) -> None:
    """
    Calculate the speed bins of every vessel of a fleet that manages its speed.

    Parameters
    ----------
    fleet
        Fleet whose vessels' bins are calculated.
    ratios
        Ratio of residual to operational energy over the retrofit fleets per energy
        demand type, at sea and in port, fraction.
    time_step
        Current time-step size, in years.
    idx
        Current time-step index.
    """
    effects = build_technology_effects(fleet.technologies)
    maximum_change = fleet.maximum_speed_change.get() * time_step
    approximation = ratios if approximates_technology(fleet) else None

    for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
        speed_range = derive_speed_range(vessel, idx)
        mus = _calculate_mean_speeds(speed_range, maximum_change, fleet.speed_bins)
        speeds, reference_idx = _offer_speeds(vessel, speed_range, mus, idx)

        bins = _calculate_bins(
            vessel,
            effects,
            increments,
            approximation,
            speed_range,
            speeds,
            reference_idx,
        )

        expectation = vessel.expectation
        expectation.speed_bins = _drop_overloaded_bins(vessel, bins)
        expectation.ship_year_cost[idx:] = calculate_ship_year_cost(vessel, idx)


def _calculate_mean_speeds(
    speed_range: SpeedRange, maximum_change: float, bin_count: int
) -> FloatArray:
    """
    Calculate the nominal mean speeds of a vessel's bins.

    The mean speed the time-step starts at, held within the technical bounds, is the
    middle one, with as many on each side, evenly spaced up to the maximum change or,
    where the change is unlimited, the bounds. A mean speed beyond the bounds is
    held at them.

    Parameters
    ----------
    speed_range
        Speed range of the vessel.
    maximum_change
        Largest change of the mean speed in the time-step, up or down, in knots.
    bin_count
        Number of bins, odd.

    Returns
    -------
    FloatArray
        Nominal mean speed of each bin, in increasing order, in knots.
    """
    mu_low = speed_range.mu_low
    mu_high = speed_range.mu_high
    mu_ref = float(np.clip(speed_range.mu_ref, mu_low, mu_high))

    half = (bin_count - 1) // 2
    steps = np.arange(-half, half + 1)

    if np.isinf(maximum_change):
        spacings = np.where(steps < 0, mu_ref - mu_low, mu_high - mu_ref) / half
    else:
        spacings = np.full(steps.size, maximum_change / half)

    return np.clip(mu_ref + steps * spacings, mu_low, mu_high)


def _offer_speeds(
    vessel: Vessel, speed_range: SpeedRange, mus: FloatArray, idx: int
) -> tuple[list[FloatArray], int]:
    """
    Choose the speeds of a vessel's bins: one per distinct mean speed.

    The operating point is the reference bin and keeps its own speeds, which the
    previous time-step's limits and route may have set off the nominal mean speeds'.
    Candidates of one mean speed, as clipping to the limits makes them and as the
    middle nominal mean speed lies a rounding residual from the operating point's,
    are one bin: the operating point where it is among them.

    Parameters
    ----------
    vessel
        Vessel whose bins are chosen.
    speed_range
        Speed range of the vessel.
    mus
        Nominal mean speed of each bin, in knots.
    idx
        Current time-step index.

    Returns
    -------
    list[FloatArray]
        Speed in each condition of each bin, in increasing order of mean speed, in
        knots.
    int
        Bin of the operating point.
    """
    operating = np.array(vessel.expectation.speeds_condition.at[idx], dtype=float)
    candidates = [operating] + [mean_to_speeds(mu, speed_range) for mu in mus]
    means = [_calculate_mean_speed(speeds, speed_range) for speeds in candidates]

    chosen: list[int] = []

    for i in np.argsort(means, kind="stable"):
        if not chosen or subtract(means[i], means[chosen[-1]]) != 0.0:
            chosen.append(int(i))
        elif i == 0:
            chosen[-1] = 0

    return [candidates[i] for i in chosen], chosen.index(0)


def _calculate_bins(
    vessel: Vessel,
    effects: TechnologyEffects,
    increments: Sequence[VesselIncrement],
    approximation: _RetrofitRatios | None,
    speed_range: SpeedRange,
    speeds: Sequence[FloatArray],
    reference_idx: int,
) -> SpeedBins:
    """
    Calculate the profile of each of a vessel's bins, as its operating point's.

    Parameters
    ----------
    vessel
        Vessel whose bins are calculated.
    effects
        Effects of the fleet's technologies.
    increments
        Age cohorts of the vessel type.
    approximation
        Ratio of residual to operational energy over the retrofit fleets per energy
        demand type, at sea and in port, where the fleet approximates its
        technology; None where it does not.
    speed_range
        Speed range of the vessel.
    speeds
        Speed in each condition of each bin, in knots.
    reference_idx
        Bin of the operating point.

    Returns
    -------
    SpeedBins
        The bins.
    """
    trip = speed_range.trip
    condition_legs = trip.condition_legs

    operations = [calculate_operations(vessel, trip, column) for column in speeds]
    means = [_calculate_mean_speed(column, speed_range) for column in speeds]

    raw_sea = _stack_per_key([operation.energy_sea for operation in operations])
    raw_port = _stack_per_key([operation.energy_port for operation in operations])
    times_sea = _stack([operation.times_sea for operation in operations])
    times_port = _stack([operation.times_port for operation in operations])

    operational_sea, operational_port = calculate_operational_energy(
        vessel, raw_sea, raw_port
    )
    residual_sea, residual_port, potential = calculate_residual_energy(
        vessel,
        effects,
        increments,
        operational_sea,
        operational_port,
        times_sea,
        times_port,
    )

    if approximation is not None:
        ratio_sea, ratio_port = approximation
        residual_sea, residual_port = approximate_residual_energy(
            operational_sea, operational_port, ratio_sea, ratio_port
        )

    return SpeedBins(
        reference_idx=reference_idx,
        speed_mean=_stack(means),
        speeds_condition=_stack(speeds),
        voyages=_stack([operation.voyages for operation in operations]),
        time_sea_condition=times_sea,
        time_port=times_port,
        cargo_miles=_stack([operation.cargo_miles for operation in operations]),
        cargo_miles_leg=_stack([operation.cargo_miles_leg for operation in operations]),
        cargo_miles_leg_nominal=_stack(
            [operation.cargo_miles_leg_nominal for operation in operations]
        ),
        raw_energy_sea_condition=raw_sea,
        raw_energy_port=raw_port,
        operational_energy_sea_condition=operational_sea,
        operational_energy_sea_leg=sum_energy_per_leg(condition_legs, operational_sea),
        operational_energy_port=operational_port,
        energy_sea_condition=residual_sea,
        energy_sea_leg=sum_energy_per_leg(condition_legs, residual_sea),
        energy_port=residual_port,
        shore_power_potential_port=potential,
    )


def _drop_overloaded_bins(vessel: Vessel, bins: SpeedBins) -> SpeedBins:
    """
    Drop the bins demanding more than a converter of the vessel delivers.

    The bunkering LP takes a bin's energy demand as given, so an overloaded bin
    cannot be sailed. The reference bin is kept: the bunkering checks the operating
    point itself (``verify_power_capacity``).

    Parameters
    ----------
    vessel
        Vessel whose converters serve the bins.
    bins
        Bins of the vessel.

    Returns
    -------
    SpeedBins
        The bins that fit the converters, and the reference bin.
    """
    overloaded = exceeds_power_capacity(
        vessel,
        bins.energy_sea_condition,
        bins.energy_port,
        bins.time_sea_condition,
        bins.time_port,
    )
    overloaded[bins.reference_idx] = False

    if not np.any(overloaded):
        return bins

    kept = ~overloaded

    return SpeedBins(
        reference_idx=int(np.count_nonzero(kept[: bins.reference_idx])),
        speed_mean=bins.speed_mean[..., kept],
        speeds_condition=bins.speeds_condition[..., kept],
        voyages=bins.voyages[..., kept],
        time_sea_condition=bins.time_sea_condition[..., kept],
        time_port=bins.time_port[..., kept],
        cargo_miles=bins.cargo_miles[..., kept],
        cargo_miles_leg=bins.cargo_miles_leg[..., kept],
        cargo_miles_leg_nominal=bins.cargo_miles_leg_nominal[..., kept],
        raw_energy_sea_condition=_keep_per_key(bins.raw_energy_sea_condition, kept),
        raw_energy_port=_keep_per_key(bins.raw_energy_port, kept),
        operational_energy_sea_condition=_keep_per_key(
            bins.operational_energy_sea_condition, kept
        ),
        operational_energy_sea_leg=_keep_per_key(bins.operational_energy_sea_leg, kept),
        operational_energy_port=_keep_per_key(bins.operational_energy_port, kept),
        energy_sea_condition=_keep_per_key(bins.energy_sea_condition, kept),
        energy_sea_leg=_keep_per_key(bins.energy_sea_leg, kept),
        energy_port=_keep_per_key(bins.energy_port, kept),
        shore_power_potential_port=bins.shore_power_potential_port[..., kept],
    )


def _calculate_mean_speed(speeds: FloatArray, speed_range: SpeedRange) -> float:
    """Return the mean of speeds per condition, weighted as a mean speed, in knots."""
    return float(np.average(speeds, weights=speed_range.distribution))


def _stack(values: Sequence[FloatArray] | Sequence[float]) -> FloatArray:
    """Stack the values of the bins on a last axis."""
    return np.stack(values, axis=-1)


def _stack_per_key(
    energies: Sequence[Mapping[EnergyDemandID, FloatArray]],
) -> dict[EnergyDemandID, FloatArray]:
    """Stack the energy of the bins on a last axis, per energy demand type."""
    return {key: _stack([energy[key] for energy in energies]) for key in energies[0]}


def _keep_per_key(
    energies: Mapping[EnergyDemandID, FloatArray], kept: BoolArray
) -> dict[EnergyDemandID, FloatArray]:
    """Keep the energy of the kept bins, per energy demand type."""
    return {key: value[..., kept] for key, value in energies.items()}
