# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The speed bins of a vessel: the table of operating points its work can move to.

A bin sails the vessel's reference trip for a year at the speeds its unclipped mean
speed sets (``mean_to_speeds``); its mean speed differs from the unclipped one where
a technical limit clips a condition. A bin's profile is calculated as the operating
point's is, through the same functions: its operations, and its energy demand at the
vessel type's technology (``calculate_energy_demand``).

The bins lie around the mean speed mu_start the time-step starts at. A grid of
unclipped mean speeds holds mu_start in the middle with as many on each side, evenly
spaced up to the fleet's maximum speed change over the time-step, or up to the
technical mean-speed bounds where the change is unlimited. Grid bins whose mean
speeds lie closer than a hundredth of the grid's spacing are one bin: clipping to the
limits makes bins of one mean speed, and a mean speed a hair from a bound makes two
whose difference the bunkering LP cannot resolve, as the work moved between them
changes its costs by less than its precision (``_walk_out``). The operating speeds
the time-step starts at then replace the grid bins within that resolution of them,
or are inserted where there are none: the operating point is one of the bins,
exactly.

A bin demanding more than a converter delivers is dropped, never one the operating
point sails (``verify_power_capacity`` holds those to the converters).

A time-step builds three kinds of table, through one builder:

- the expected bunkering's (``build_speed_bins``): the grid and the operating point
  the time-step starts at;
- the existing bunkering's (``rebuild_bins``): the same bins at the technology
  the time-step's decisions left, the operating point being the mix of them the
  expected bunkering chose;
- the calibration table of a vessel type (``build_calibration_bins``): the operating
  point and the grid bins next to it, at which its cost of a ship-year is
  calibrated where the fleet takes the route's speed as optimal.
"""

from __future__ import annotations

from itertools import compress, starmap
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core.expectations.speed_bins import SpeedBins
from navigate.simulation.fleet.operation import calculate_operations
from navigate.simulation.fleet.power import exceeds_power_capacity
from navigate.simulation.fleet.speed_range import calculate_mean_speed, mean_to_speeds
from navigate.simulation.fleet.technology_effect import calculate_energy_demand
from navigate.util import subtract

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.increment import VesselIncrement
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet.speed_range import SpeedRange
    from navigate.simulation.fleet.technology_effect import FleetTechnology
    from navigate.util.types_ import BoolArray, FloatArray


class _Grid(NamedTuple):
    """The unclipped mean speeds of the grid of a vessel's bins, and its resolution."""

    means: FloatArray
    resolution: float


class _Bin(NamedTuple):
    """
    A vessel's speed bin before its profile.

    Its unclipped mean speed sets its speed in each condition, whose mean is its mean
    speed. The year of its first time-step and every later one may sail it, and the
    operating point sails it for its share of the year.
    """

    unclipped_mean: float
    speeds: FloatArray
    mean: float
    first_step: int
    operating_share: float


def build_speed_bins(
    vessel: Vessel,
    technology: FleetTechnology,
    increments: Sequence[VesselIncrement],
    speed_range: SpeedRange,
    mu_start: float,
    maximum_change: float,
    bin_count: int,
    idx: int,
) -> SpeedBins:
    """
    Build the bins a vessel's work can move to from the operating point it starts at.

    Parameters
    ----------
    vessel
        Vessel whose bins are built.
    technology
        How the fleet's technology acts on the vessel's energy.
    increments
        Age cohorts of the vessel type.
    speed_range
        Speed range of the vessel.
    mu_start
        Unclipped mean speed the time-step starts at, in knots.
    maximum_change
        Largest change of the mean speed in the time-step, up or down, in knots.
    bin_count
        Number of grid bins, odd.
    idx
        Current time-step index.

    Returns
    -------
    SpeedBins
        The bins, the operating point one of them.
    """
    grid = _calculate_grid(speed_range, mu_start, maximum_change, bin_count)
    bins = _calculate_inner_bins(vessel, speed_range, grid, mu_start, idx)

    return _build_bins(vessel, technology, increments, speed_range, bins)


def build_calibration_bins(
    vessel: Vessel,
    technology: FleetTechnology,
    increments: Sequence[VesselIncrement],
    speed_range: SpeedRange,
    maximum_change: float,
    bin_count: int,
    idx: int,
) -> SpeedBins:
    """
    Build the bins at which a vessel type's cost of a ship-year is calibrated.

    The vessel type sails its route's speeds, set from the route's mean speed. The
    bins are that operating point and the grid bins next to it, a grid spacing
    slower and faster.

    Parameters
    ----------
    vessel
        Vessel type whose bins are built.
    technology
        How the fleet's technology acts on the vessel's energy.
    increments
        Age cohorts of the vessel type.
    speed_range
        Speed range of the vessel.
    maximum_change
        Largest change of the mean speed in the time-step, up or down, in knots.
    bin_count
        Number of grid bins of the fleet, odd.
    idx
        Current time-step index.

    Returns
    -------
    SpeedBins
        The bins, the operating point one of them.
    """
    mu_start = speed_range.mu_route
    grid = _calculate_grid(speed_range, mu_start, maximum_change, bin_count)

    middle = grid.means.size // 2
    neighbours = grid._replace(means=grid.means[middle - 1 : middle + 2])
    bins = _calculate_inner_bins(vessel, speed_range, neighbours, mu_start, idx)

    return _build_bins(vessel, technology, increments, speed_range, bins)


def rebuild_bins(
    vessel: Vessel,
    technology: FleetTechnology,
    increments: Sequence[VesselIncrement],
    speed_range: SpeedRange,
    bins: SpeedBins,
    operating_shares: FloatArray,
) -> SpeedBins:
    """
    Rebuild a vessel's bins at its technology, around another operating point.

    Parameters
    ----------
    vessel
        Vessel whose bins are rebuilt.
    technology
        How the fleet's technology acts on the vessel's energy.
    increments
        Age cohorts of the vessel type.
    speed_range
        Speed range of the vessel.
    bins
        Bins of the vessel, whose speeds the rebuilt bins keep.
    operating_shares
        Share of the operating point's year sailed at each of the bins, fraction.

    Returns
    -------
    SpeedBins
        The rebuilt bins.
    """
    values = zip(
        bins.speed_mean_unclipped,
        np.ascontiguousarray(bins.speeds_condition.T),
        bins.speed_mean,
        bins.first_steps,
        operating_shares,
        strict=True,
    )
    rebuilt = list(starmap(_Bin, values))

    return _build_bins(vessel, technology, increments, speed_range, rebuilt)


def _calculate_grid(
    speed_range: SpeedRange, mu_start: float, maximum_change: float, bin_count: int
) -> _Grid:
    """
    Calculate the grid of unclipped mean speeds of a vessel's bins.

    mu_start, held within the technical bounds, is the middle one, with as many on
    each side, evenly spaced up to the maximum change or, where the change is
    unlimited, the bounds. A mean speed beyond the bounds is held at them. The
    spacing is the maximum change over the bins on a side, or where the change is
    unlimited, the distance between the bounds over the spaces between the bins,
    and the resolution a hundredth of it.

    Parameters
    ----------
    speed_range
        Speed range of the vessel.
    mu_start
        Unclipped mean speed the time-step starts at, in knots.
    maximum_change
        Largest change of the mean speed in the time-step, up or down, in knots.
    bin_count
        Number of grid bins, odd.

    Returns
    -------
    _Grid
        Unclipped mean speed of each grid bin, in increasing order, and the smallest
        difference of mean speeds between two bins, in knots.
    """
    mu_low = speed_range.mu_low
    mu_high = speed_range.mu_high
    mu_middle = float(np.clip(mu_start, mu_low, mu_high))

    half = (bin_count - 1) // 2
    steps = np.arange(-half, half + 1)

    if np.isinf(maximum_change):
        spacings = np.where(steps < 0, mu_middle - mu_low, mu_high - mu_middle) / half
        spacing = (mu_high - mu_low) / (bin_count - 1)
    else:
        spacings = np.full(steps.size, maximum_change / half)
        spacing = maximum_change / half

    means = np.clip(mu_middle + steps * spacings, mu_low, mu_high)
    return _Grid(means, spacing / 100.0)


def _calculate_inner_bins(
    vessel: Vessel, speed_range: SpeedRange, grid: _Grid, mu_start: float, idx: int
) -> list[_Bin]:
    """
    Calculate the bins of the time-step's own year: a grid's and the operating point.

    The grid bins are one per distinct mean speed, walking up the grid. The operating
    point is the one the time-step starts at. Its speeds keep their own values, which
    the previous time-step's limits and route may have set off mu_start, and replace
    the grid bins whose mean speeds lie within the resolution of theirs, as the
    middle grid bin lies a rounding residual from them: walking out from the
    operating point on each side keeps the grid bins beyond that resolution.

    Parameters
    ----------
    vessel
        Vessel whose bins are calculated.
    speed_range
        Speed range of the vessel.
    grid
        Grid of unclipped mean speeds.
    mu_start
        Unclipped mean speed the operating speeds were set from, in knots.
    idx
        Current time-step index, whose year may sail every bin.

    Returns
    -------
    list[_Bin]
        The bins, in increasing order of mean speed, the operating point one of them,
        sailed its whole year.
    """
    resolution = grid.resolution
    speeds = np.array(vessel.expectation.speeds_condition.at[idx], dtype=float)
    mean = calculate_mean_speed(speeds, speed_range)
    operating = _Bin(mu_start, speeds, mean, idx, 1.0)

    first, *others = [_calculate_bin(mu, speed_range, idx) for mu in grid.means]
    grid_bins = [first, *_walk_out(others, first.mean, 1.0, resolution)]

    below = _walk_out(grid_bins[::-1], mean, -1.0, resolution)
    above = _walk_out(grid_bins, mean, 1.0, resolution)

    return [*below[::-1], operating, *above]


def _calculate_bin(mu: float, speed_range: SpeedRange, first_step: int) -> _Bin:
    """
    Calculate a bin the operating point does not sail, from its unclipped mean speed.

    Parameters
    ----------
    mu
        Unclipped mean speed of the bin, in knots.
    speed_range
        Speed range of the vessel.
    first_step
        Index of the first time-step whose year may sail the bin.

    Returns
    -------
    _Bin
        The bin.
    """
    speeds = mean_to_speeds(mu, speed_range)
    mean = calculate_mean_speed(speeds, speed_range)
    return _Bin(float(mu), speeds, mean, first_step, 0.0)


def _walk_out(
    bins: Iterable[_Bin], mean_from: float, direction: float, resolution: float
) -> list[_Bin]:
    """
    Keep the bins that lie further out than the last kept, walking out along a side.

    A bin whose mean speed lies within the resolution of the last bin kept, or of the
    mean speed the walk starts from, is one bin with it, and the bin kept first
    stands for both.

    Parameters
    ----------
    bins
        Bins in order outward from the mean speed the walk starts from.
    mean_from
        Mean speed the walk starts from, in knots.
    direction
        Sign of the side: -1 walking down to slower bins, 1 up to faster ones.
    resolution
        Smallest difference of mean speeds between two bins, in knots.

    Returns
    -------
    list[_Bin]
        The bins kept, in the order walked.
    """
    kept: list[_Bin] = []
    mean_outermost = mean_from

    for candidate in bins:
        if direction * subtract(candidate.mean, mean_outermost) <= resolution:
            continue

        kept.append(candidate)
        mean_outermost = candidate.mean

    return kept


def _build_bins(
    vessel: Vessel,
    technology: FleetTechnology,
    increments: Sequence[VesselIncrement],
    speed_range: SpeedRange,
    bins: Sequence[_Bin],
) -> SpeedBins:
    """
    Build the table of a vessel's bins from their speeds.

    Each bin's profile is calculated as the operating point's. The bins demanding
    more than a converter delivers are dropped, but for those the operating point
    sails: the bunkering LP takes a bin's energy demand as given, so an overloaded
    bin cannot be sailed.

    Parameters
    ----------
    vessel
        Vessel whose bins are built.
    technology
        How the fleet's technology acts on the vessel's energy.
    increments
        Age cohorts of the vessel type.
    speed_range
        Speed range of the vessel.
    bins
        The bins, in increasing order of mean speed.

    Returns
    -------
    SpeedBins
        The bins that fit the converters, and those the operating point sails.
    """
    trip = speed_range.trip
    unclipped_means, speeds, means, first_steps, shares = zip(*bins, strict=True)
    operating_shares = np.array(shares)

    operations = [calculate_operations(vessel, trip, column) for column in speeds]

    times_sea = _stack([operation.times_sea for operation in operations])
    times_port = _stack([operation.times_port for operation in operations])
    raw_sea = _stack_per_key([operation.energy_sea for operation in operations])
    raw_port = _stack_per_key([operation.energy_port for operation in operations])

    demand = calculate_energy_demand(
        vessel, technology, increments, raw_sea, raw_port, times_sea, times_port
    )

    overloaded = exceeds_power_capacity(
        vessel, demand.sea, demand.port, times_sea, times_port
    )
    kept = ~overloaded | (operating_shares > 0.0)
    operations = list(compress(operations, kept))

    return SpeedBins(
        first_steps=np.array(first_steps)[kept],
        operating_shares=operating_shares[kept],
        speed_mean=_stack(means)[kept],
        speed_mean_unclipped=_stack(unclipped_means)[kept],
        speeds_condition=_stack(speeds)[..., kept],
        voyages=_stack([operation.voyages for operation in operations]),
        time_sea_condition=_stack([operation.times_sea for operation in operations]),
        time_port=_stack([operation.times_port for operation in operations]),
        cargo_miles=_stack([operation.cargo_miles for operation in operations]),
        cargo_miles_leg=_stack([operation.cargo_miles_leg for operation in operations]),
        cargo_miles_leg_nominal=_stack(
            [operation.cargo_miles_leg_nominal for operation in operations]
        ),
        raw_energy_sea_condition=_stack_per_key(
            [operation.energy_sea for operation in operations]
        ),
        raw_energy_port=_stack_per_key(
            [operation.energy_port for operation in operations]
        ),
        energy_sea_condition=_keep_per_key(demand.sea, kept),
        energy_sea_leg=_keep_per_key(demand.sea_leg, kept),
        energy_port=_keep_per_key(demand.port, kept),
        shore_power_potential_port=demand.potential[..., kept],
    )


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
