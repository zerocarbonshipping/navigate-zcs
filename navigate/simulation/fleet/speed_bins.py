# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The speed bins: the operating points a speed-managed vessel can move to in a time-step.

A bin sails the vessel's reference trip for a year at one nominal mean speed, each
condition at the mean plus its reference speed's offset from the route's mean, within
the technical speed limits (``mean_to_speeds``); its mean speed differs from the
nominal one where a limit clips a condition. The bins lie around the operating point
the time-step starts at, set by the nominal mean speed the previous time-step sailed,
which is one of them: their nominal mean speeds as many on each side, evenly spaced up
to the fleet's maximum speed change over the time-step, or up to the technical
mean-speed bounds where the change is unlimited.

A bin's profile is calculated as the operating point's is, through the same functions:
its operations, its operational energy, and its residual energy and shore-power
potential at the vessel type's technology mixes, or at the retrofit ratios for a fleet
that approximates its technology. The operating point's bin keeps its speeds exactly,
so its profile is the operating point's. Bins whose mean speeds lie closer than a
hundredth of their nominal spacing are one bin, the operating point's where it is
among them: clipping to the limits makes bins of one mean speed, and a mean speed a
hair from a bound makes two whose difference the bunkering LP cannot resolve, as the
work moved between them changes its costs by less than its precision. A bin demanding
more than a converter delivers is dropped, never one the operating point sails.

A time-step builds three kinds of table:

- the expected bunkering's (``calculate_speed_bins``), around the operating point the
  time-step starts at;
- the existing bunkering's (``rebuild_speed_bins``): the same bins at the technology
  the time-step's decisions left, the operating point being the mix of them the
  expected bunkering chose;
- the calibration table of a vessel type (``calculate_calibration_bins``): the
  operating point and the bins next to it, at which the cost of a ship-year is
  calibrated where the fleet takes the route's speed as optimal. A vessel type
  awaiting that calibration is offered no bins.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core.expectations.speed_bins import SpeedBins
from navigate.simulation.fleet._speed_mix import calculate_speed_mix, mix_per_key
from navigate.simulation.fleet._technology_mix import build_technology_effects
from navigate.simulation.fleet._trip import (
    bind_conditions_to_legs,
    derive_reference_trip,
    sum_energy_per_leg,
)
from navigate.simulation.fleet.charter import calculate_ship_charter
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
    transfer_residual_energy,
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
        Nominal mean speed the time-step starts at, which sets its speeds
        (``mean_to_speeds``), in knots.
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


class _Technology(NamedTuple):
    """How a fleet's technology acts on the energy of its vessels' bins."""

    effects: TechnologyEffects
    approximation: _RetrofitRatios | None


class _NominalSpeeds(NamedTuple):
    """The nominal mean speeds of a vessel's bins, and their spacing."""

    means: FloatArray
    spacing: float


class _BinSpeeds(NamedTuple):
    """The speeds of a vessel's bins, and the nominal mean speed that set each."""

    nominal_means: list[float]
    speeds: list[FloatArray]


class _ResidualEnergy(NamedTuple):
    """The residual energy and shore-power potential of a vessel's bins."""

    sea: dict[EnergyDemandID, FloatArray]
    sea_leg: dict[EnergyDemandID, FloatArray]
    port: dict[EnergyDemandID, FloatArray]
    potential: FloatArray


def calculate_speed_bins(fleets: dict[str, Fleet], time_step: float, idx: int) -> None:
    """
    Calculate the speed bins the expected bunkering offers every vessel.

    A vessel whose fleet manages its speed gets bins around its operating point, and
    the cost of a ship-year at which the bunkering LP charges the ship-years a bin
    needs beyond the operating point's for its work. Neither of the cost's rates is
    forecast, so it holds from the time-step on. A vessel whose fleet does not manage
    its speed has no bins, nor does one awaiting the calibration of that cost
    (``awaits_calibration``).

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


def rebuild_speed_bins(fleets: dict[str, Fleet], idx: int) -> None:
    """
    Rebuild every vessel's speed bins for the existing bunkering, around the mix chosen.

    The bins keep their speeds and operations, and their residual energy and
    shore-power potential follow the technology the time-step's decisions left. The
    operating point is the mix of the bins the expected bunkering of the time-step
    chose, whose operations ``apply_speed_decisions`` wrote. Its residual energy and
    shore-power potential are rewritten as that mix of the bins', which the residual
    energy of the mixed operational energy is not where a technology saturates, so
    that the existing bunkering takes the operating point as exactly a mix of the bins
    it is offered. The shore-power limits read the potential, so they follow. The cost
    of a ship-year takes the technology charge the time-step's decisions left.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    idx
        Current time-step index.
    """
    ratios = calculate_retrofit_ratios(fleets, idx)

    for fleet in fleets.values():
        if not fleet.allow_speed_management:
            continue

        technology = _derive_technology(fleet, ratios)

        for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
            expectation = vessel.expectation
            bins = expectation.speed_bins

            if bins is None:
                continue

            mix = calculate_speed_mix(bins, expectation.speed_bin_shares[idx])
            bins = _rebuild_bins(vessel, technology, increments, bins, mix.time_shares)
            cost = _calculate_ship_year_cost(fleet, vessel, idx)

            expectation.speed_bins = bins
            expectation.ship_year_cost[idx:] = cost
            _transfer_operating_energy(vessel, bins, idx)


def calculate_calibration_bins(
    fleet: Fleet,
    vessel: Vessel,
    increments: Sequence[VesselIncrement],
    ratios: _RetrofitRatios,
    time_step: float,
    idx: int,
) -> SpeedBins:
    """
    Calculate the bins at which a vessel type's cost of a ship-year is calibrated.

    The bins are the operating point and the bins next to it, a nominal spacing
    slower and faster, at the technology the expected bunkering ran with.

    Parameters
    ----------
    fleet
        Fleet of the vessel type.
    vessel
        Vessel type whose bins are calculated.
    increments
        Age cohorts of the vessel type.
    ratios
        Ratio of residual to operational energy over the retrofit fleets per energy
        demand type, at sea and in port, fraction.
    time_step
        Current time-step size, in years.
    idx
        Current time-step index.

    Returns
    -------
    SpeedBins
        The bins, with the operating point's as the reference bin.
    """
    technology = _derive_technology(fleet, ratios)
    maximum_change = fleet.maximum_speed_change.get() * time_step

    speed_range = derive_speed_range(vessel)
    nominal = _calculate_nominal_speeds(speed_range, maximum_change, fleet.speed_bins)

    middle = nominal.means.size // 2
    neighbours = _NominalSpeeds(nominal.means[middle - 1 : middle + 2], nominal.spacing)

    return _offer_bins(vessel, technology, increments, speed_range, neighbours, idx)


def awaits_calibration(fleet: Fleet, vessel: Vessel) -> bool:
    """
    Check whether a vessel type's cost of a ship-year awaits its calibration.

    Parameters
    ----------
    fleet
        Fleet of the vessel type.
    vessel
        Vessel type checked.

    Returns
    -------
    bool
        Whether the fleet takes the route's speed as optimal and the vessel type's
        offset of the cost of a ship-year is not yet set.
    """
    offset = vessel.expectation.ship_year_cost_offset
    return fleet.route_speed_optimal and bool(np.isnan(offset))


def derive_speed_range(vessel: Vessel) -> SpeedRange:
    """
    Derive the speeds a vessel can sail at in a time-step from its current state.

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
    expectation = vessel.expectation

    # the deltas come from the route's reference speeds, which reflect the user's
    # assumptions, and not from the current speeds, which speed management has
    # truncated to the speed limits
    distribution = calculate_operations(vessel, trip, trip.speeds).distribution
    mu_route = float(np.average(trip.speeds, weights=distribution))
    deltas_ref = trip.speeds - mu_route

    # the speed moves from the nominal mean speed sailed at the previous time-step,
    # and where the vessel sails its route's speeds from the route's
    mu_ref = expectation.speed_mean_nominal
    if np.isnan(mu_ref):
        mu_ref = mu_route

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
    technology = _derive_technology(fleet, ratios)
    maximum_change = fleet.maximum_speed_change.get() * time_step
    bin_count = fleet.speed_bins

    for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
        expectation = vessel.expectation

        if awaits_calibration(fleet, vessel):
            expectation.speed_bins = None
            continue

        speed_range = derive_speed_range(vessel)
        nominal = _calculate_nominal_speeds(speed_range, maximum_change, bin_count)

        bins = _offer_bins(vessel, technology, increments, speed_range, nominal, idx)
        cost = _calculate_ship_year_cost(fleet, vessel, idx)

        expectation.speed_bins = bins
        expectation.ship_year_cost[idx:] = cost


def _derive_technology(fleet: Fleet, ratios: _RetrofitRatios) -> _Technology:
    """
    Derive how a fleet's technology acts on the energy of its vessels' bins.

    Parameters
    ----------
    fleet
        Fleet of the vessels.
    ratios
        Ratio of residual to operational energy over the retrofit fleets per energy
        demand type, at sea and in port, fraction.

    Returns
    -------
    _Technology
        Effects of the fleet's technologies, and the retrofit ratios where the fleet
        approximates its technology; None where it does not.
    """
    effects = build_technology_effects(fleet.technologies)
    approximation = ratios if approximates_technology(fleet) else None

    return _Technology(effects, approximation)


def _calculate_ship_year_cost(fleet: Fleet, vessel: Vessel, idx: int) -> float:
    """
    Calculate what the bunkering LP charges a vessel type for a ship-year.

    The charter of a ship-year, and the calibrated offset where the fleet takes the
    route's speed as optimal.

    Parameters
    ----------
    fleet
        Fleet of the vessel type.
    vessel
        Vessel type of the ship-year.
    idx
        Current time-step index.

    Returns
    -------
    float
        Cost of a ship-year, in currency/year.
    """
    charter = calculate_ship_charter(vessel, idx)

    if not fleet.route_speed_optimal:
        return charter

    return charter + vessel.expectation.ship_year_cost_offset


def _calculate_nominal_speeds(
    speed_range: SpeedRange, maximum_change: float, bin_count: int
) -> _NominalSpeeds:
    """
    Calculate the nominal mean speeds of a vessel's bins.

    The mean speed the time-step starts at, held within the technical bounds, is the
    middle one, with as many on each side, evenly spaced up to the maximum change or,
    where the change is unlimited, the bounds. A mean speed beyond the bounds is
    held at them. The nominal spacing is the maximum change over the bins on a side,
    or where the change is unlimited, the distance between the bounds over the
    spaces between the bins.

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
    _NominalSpeeds
        Nominal mean speed of each bin, in increasing order, and their nominal
        spacing, in knots.
    """
    mu_low = speed_range.mu_low
    mu_high = speed_range.mu_high
    mu_ref = float(np.clip(speed_range.mu_ref, mu_low, mu_high))

    half = (bin_count - 1) // 2
    steps = np.arange(-half, half + 1)

    if np.isinf(maximum_change):
        spacings = np.where(steps < 0, mu_ref - mu_low, mu_high - mu_ref) / half
        spacing = (mu_high - mu_low) / (bin_count - 1)
    else:
        spacings = np.full(steps.size, maximum_change / half)
        spacing = maximum_change / half

    means = np.clip(mu_ref + steps * spacings, mu_low, mu_high)
    return _NominalSpeeds(means, spacing)


def _offer_bins(
    vessel: Vessel,
    technology: _Technology,
    increments: Sequence[VesselIncrement],
    speed_range: SpeedRange,
    nominal: _NominalSpeeds,
    idx: int,
) -> SpeedBins:
    """
    Calculate the bins a vessel is offered around its operating point.

    Parameters
    ----------
    vessel
        Vessel whose bins are calculated.
    technology
        How the fleet's technology acts on the vessel's energy.
    increments
        Age cohorts of the vessel type.
    speed_range
        Speed range of the vessel.
    nominal
        Nominal mean speeds of the bins.
    idx
        Current time-step index.

    Returns
    -------
    SpeedBins
        The bins, with the operating point's as the reference bin.
    """
    bin_speeds, reference_idx = _offer_speeds(vessel, speed_range, nominal, idx)

    operating_shares = np.zeros(len(bin_speeds.speeds))
    operating_shares[reference_idx] = 1.0

    bins = _calculate_bins(
        vessel, technology, increments, speed_range, bin_speeds, operating_shares
    )
    return _drop_overloaded_bins(vessel, bins)


def _offer_speeds(
    vessel: Vessel, speed_range: SpeedRange, nominal: _NominalSpeeds, idx: int
) -> tuple[_BinSpeeds, int]:
    """
    Choose the speeds of a vessel's bins: one per distinct mean speed.

    The operating point is the reference bin and keeps its own speeds, which the
    previous time-step's limits and route may have set off the nominal mean speed
    that set them, the one the time-step starts at.
    A candidate whose mean speed lies within a hundredth of the nominal spacing of the
    last bin kept below it is one bin with it, as clipping to the limits makes them
    and as the middle nominal mean speed lies a rounding residual from the operating
    point's: the operating point where it is among them.

    Parameters
    ----------
    vessel
        Vessel whose bins are chosen.
    speed_range
        Speed range of the vessel.
    nominal
        Nominal mean speeds of the bins.
    idx
        Current time-step index.

    Returns
    -------
    _BinSpeeds
        Speed in each condition of each bin, in increasing order of mean speed, in
        knots, and the nominal mean speed that set them.
    int
        Bin of the operating point.
    """
    operating = np.array(vessel.expectation.speeds_condition.at[idx], dtype=float)
    nominal_means = [speed_range.mu_ref, *nominal.means]
    candidates = [operating] + [mean_to_speeds(mu, speed_range) for mu in nominal.means]
    means = [_calculate_mean_speed(speeds, speed_range) for speeds in candidates]
    resolution = nominal.spacing / 100.0

    chosen: list[int] = []

    for i in np.argsort(means, kind="stable"):
        if not chosen or abs(subtract(means[i], means[chosen[-1]])) > resolution:
            chosen.append(int(i))
        elif i == 0:
            chosen[-1] = 0

    bin_speeds = _BinSpeeds(
        [float(nominal_means[i]) for i in chosen], [candidates[i] for i in chosen]
    )
    return bin_speeds, chosen.index(0)


def _calculate_bins(
    vessel: Vessel,
    technology: _Technology,
    increments: Sequence[VesselIncrement],
    speed_range: SpeedRange,
    bin_speeds: _BinSpeeds,
    operating_shares: FloatArray,
) -> SpeedBins:
    """
    Calculate the profile of each of a vessel's bins, as its operating point's.

    Parameters
    ----------
    vessel
        Vessel whose bins are calculated.
    technology
        How the fleet's technology acts on the vessel's energy.
    increments
        Age cohorts of the vessel type.
    speed_range
        Speed range of the vessel.
    bin_speeds
        Speeds of the bins.
    operating_shares
        Share of the operating point's year sailed at each bin, fraction.

    Returns
    -------
    SpeedBins
        The bins.
    """
    trip = speed_range.trip
    speeds = bin_speeds.speeds

    operations = [calculate_operations(vessel, trip, column) for column in speeds]
    means = [_calculate_mean_speed(column, speed_range) for column in speeds]

    raw_sea = _stack_per_key([operation.energy_sea for operation in operations])
    raw_port = _stack_per_key([operation.energy_port for operation in operations])
    times_sea = _stack([operation.times_sea for operation in operations])
    times_port = _stack([operation.times_port for operation in operations])

    residual = _calculate_residual_energy(
        vessel, technology, increments, raw_sea, raw_port, times_sea, times_port
    )

    return SpeedBins(
        reference_idx=_find_reference(operating_shares),
        operating_shares=operating_shares,
        speed_mean=_stack(means),
        speed_mean_nominal=_stack(bin_speeds.nominal_means),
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
        energy_sea_condition=residual.sea,
        energy_sea_leg=residual.sea_leg,
        energy_port=residual.port,
        shore_power_potential_port=residual.potential,
    )


def _rebuild_bins(
    vessel: Vessel,
    technology: _Technology,
    increments: Sequence[VesselIncrement],
    bins: SpeedBins,
    operating_shares: FloatArray,
) -> SpeedBins:
    """
    Recalculate the residual energy of a vessel's bins, around another operating point.

    Parameters
    ----------
    vessel
        Vessel whose bins are recalculated.
    technology
        How the fleet's technology acts on the vessel's energy.
    increments
        Age cohorts of the vessel type.
    bins
        Bins of the vessel.
    operating_shares
        Share of the operating point's year sailed at each bin, fraction.

    Returns
    -------
    SpeedBins
        The bins at the vessel type's technology, around the operating point.
    """
    residual = _calculate_residual_energy(
        vessel,
        technology,
        increments,
        bins.raw_energy_sea_condition,
        bins.raw_energy_port,
        bins.time_sea_condition,
        bins.time_port,
    )

    rebuilt = replace(
        bins,
        reference_idx=_find_reference(operating_shares),
        operating_shares=operating_shares,
        energy_sea_condition=residual.sea,
        energy_sea_leg=residual.sea_leg,
        energy_port=residual.port,
        shore_power_potential_port=residual.potential,
    )
    return _drop_overloaded_bins(vessel, rebuilt)


def _calculate_residual_energy(
    vessel: Vessel,
    technology: _Technology,
    increments: Sequence[VesselIncrement],
    raw_sea: Mapping[EnergyDemandID, FloatArray],
    raw_port: Mapping[EnergyDemandID, FloatArray],
    times_sea: FloatArray,
    times_port: FloatArray,
) -> _ResidualEnergy:
    """
    Calculate the residual energy and shore-power potential of a vessel's bins.

    Parameters
    ----------
    vessel
        Vessel whose bins are calculated.
    technology
        How the fleet's technology acts on the vessel's energy.
    increments
        Age cohorts of the vessel type.
    raw_sea
        Converter output at sea per energy demand type, the condition axis first, in
        GJ/year.
    raw_port
        Converter output in port per energy demand type, the port axis first, in
        GJ/year.
    times_sea
        Time at sea in each condition, the condition axis first, in days/year.
    times_port
        Time in each port, the port axis first, in days/year.

    Returns
    -------
    _ResidualEnergy
        Residual energy at sea per condition and per leg and in port, and the
        shore-power potential, of each bin.
    """
    operational_sea, operational_port = calculate_operational_energy(
        vessel, raw_sea, raw_port
    )
    sea, port, potential = calculate_residual_energy(
        vessel,
        technology.effects,
        increments,
        operational_sea,
        operational_port,
        times_sea,
        times_port,
    )

    if technology.approximation is not None:
        ratio_sea, ratio_port = technology.approximation
        sea, port = approximate_residual_energy(
            operational_sea, operational_port, ratio_sea, ratio_port
        )

    condition_legs = bind_conditions_to_legs(vessel.route)
    sea_leg = sum_energy_per_leg(condition_legs, sea)

    return _ResidualEnergy(sea, sea_leg, port, potential)


def _transfer_operating_energy(vessel: Vessel, bins: SpeedBins, idx: int) -> None:
    """
    Write the operating point's residual energy and potential as the mix of its bins'.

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

    transfer_residual_energy(vessel, sea, sea_leg, port, idx)
    vessel.expectation.shore_power_potential_port.at[idx:] = potential


def _drop_overloaded_bins(vessel: Vessel, bins: SpeedBins) -> SpeedBins:
    """
    Drop the bins demanding more than a converter of the vessel delivers.

    The bunkering LP takes a bin's energy demand as given, so an overloaded bin
    cannot be sailed. The bins the operating point sails are kept: the bunkering
    checks the operating point itself (``verify_power_capacity``).

    Parameters
    ----------
    vessel
        Vessel whose converters serve the bins.
    bins
        Bins of the vessel.

    Returns
    -------
    SpeedBins
        The bins that fit the converters, and those the operating point sails.
    """
    overloaded = exceeds_power_capacity(
        vessel,
        bins.energy_sea_condition,
        bins.energy_port,
        bins.time_sea_condition,
        bins.time_port,
    )
    kept = ~overloaded | (bins.operating_shares > 0.0)

    if np.all(kept):
        return bins

    return SpeedBins(
        reference_idx=_find_reference(bins.operating_shares[kept]),
        operating_shares=bins.operating_shares[kept],
        speed_mean=bins.speed_mean[..., kept],
        speed_mean_nominal=bins.speed_mean_nominal[..., kept],
        speeds_condition=bins.speeds_condition[..., kept],
        voyages=bins.voyages[..., kept],
        time_sea_condition=bins.time_sea_condition[..., kept],
        time_port=bins.time_port[..., kept],
        cargo_miles=bins.cargo_miles[..., kept],
        cargo_miles_leg=bins.cargo_miles_leg[..., kept],
        cargo_miles_leg_nominal=bins.cargo_miles_leg_nominal[..., kept],
        raw_energy_sea_condition=_keep_per_key(bins.raw_energy_sea_condition, kept),
        raw_energy_port=_keep_per_key(bins.raw_energy_port, kept),
        energy_sea_condition=_keep_per_key(bins.energy_sea_condition, kept),
        energy_sea_leg=_keep_per_key(bins.energy_sea_leg, kept),
        energy_port=_keep_per_key(bins.energy_port, kept),
        shore_power_potential_port=bins.shore_power_potential_port[..., kept],
    )


def _find_reference(operating_shares: FloatArray) -> int | None:
    """
    Find the bin the operating point sails the whole year, if there is one.

    The shares of a choice of one bin are exact (``calculate_speed_mix``), so the
    test is exact.

    Parameters
    ----------
    operating_shares
        Share of the operating point's year sailed at each bin, fraction.

    Returns
    -------
    int | None
        The bin sailed the whole year; None where the operating point mixes bins.
    """
    whole = np.flatnonzero(operating_shares == 1.0)
    return int(whole[0]) if whole.size else None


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
