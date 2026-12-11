# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The speed bins of a vessel: the table of operating points its work can move to.

A bin sails the vessel's reference trip for a year at the speeds its unclipped mean
speed sets (``mean_to_speeds``); its mean speed differs from the unclipped one where
a technical limit clips a condition. A bin's profile is calculated as the operating
point's is, through the same functions: its operations, and its energy demand at the
vessel type's technology and the energy booked for it (``calculate_energy_demand``).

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

These inner bins are the time-step's own year's to sail. A later year's reach, the
change of the mean speed it can make, is the sum of the maximum changes over the
steps up to it (``calculate_reaches``), so beyond the inner bins lies, on either
side, a bin at the reach of each later year, up to the technical bounds
(``_calculate_outer_bins``). Each bin is marked with the first year that may sail it
(``SpeedBins.first_steps``), and the bunkering offers each year the bins it may, but
one the operating point sails the whole year (``SpeedBins.takes_moved_work``).

A bin demanding more than a converter delivers is dropped, never one the operating
point sails (``verify_power_capacity`` holds those to the converters).

A time-step builds three kinds of table, through one builder:

- the expected bunkering's (``build_speed_bins``): the grid, the operating point
  the time-step starts at and the bins of later years;
- the existing bunkering's (``rebuild_bins``): the same bins at the technology
  the time-step's decisions left, the operating point being the mix of them the
  expected bunkering chose; the existing bunkering, of the time-step's own year,
  may sail the inner bins alone;
- the calibration table of a vessel type (``build_calibration_bins``): the operating
  point and the grid bins next to it, at which its cost of a ship-year is
  calibrated where the fleet takes the route's speed as optimal.
"""

from __future__ import annotations

from itertools import compress, starmap
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core.expectations.speed_bins import SpeedBins
from navigate.simulation.fleet._speed_mix import stack_bins, stack_per_key
from navigate.simulation.fleet.operation import calculate_operations
from navigate.simulation.fleet.power import exceeds_power_capacity
from navigate.simulation.fleet.speed_range import calculate_mean_speed, mean_to_speeds
from navigate.simulation.fleet.technology_effect import calculate_energy_demand
from navigate.util import step_lengths, subtract

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.increment import VesselIncrement
    from navigate.core.nodes.fleet import Fleet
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


def calculate_reaches(fleet: Fleet, timeline: FloatArray, idx: int) -> FloatArray:
    """
    Calculate the reach of a fleet's mean speeds in each year from the time-step on.

    A vessel's mean speed may change by its fleet's maximum speed change over each
    step, at the limit of the step's date, so the reach of a year, the change it can
    make from the speed the time-step starts at, is the sum over the steps from the
    time-step to it. The bins hold each year to its reach alone; the bunkering LP also
    holds a later year within its limit of the year before (``speed_change`` in
    navigate.simulation.bunker).

    Parameters
    ----------
    fleet
        Fleet whose vessels' speeds change.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    FloatArray
        Reach of each year from the time-step on, up or down, in knots.
    """
    forward = np.s_[idx:]
    limits = fleet.maximum_speed_change.get(timeline[forward])
    lengths = step_lengths(timeline)

    reaches: FloatArray = np.cumsum(limits * lengths[forward])
    return reaches


def build_speed_bins(
    vessel: Vessel,
    technology: FleetTechnology,
    increments: Sequence[VesselIncrement],
    speed_range: SpeedRange,
    mu_start: float,
    reaches: FloatArray,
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
    reaches
        Reach of each year from the time-step on, up or down, in knots.
    bin_count
        Number of grid bins, odd.
    idx
        Current time-step index.

    Returns
    -------
    SpeedBins
        The bins, the operating point one of them.
    """
    grid = _calculate_grid(speed_range, mu_start, reaches[0], bin_count)
    inner = _calculate_inner_bins(vessel, speed_range, grid, mu_start, idx)
    slower, faster = _calculate_outer_bins(speed_range, inner, grid, reaches, idx)

    bins = [*slower[::-1], *inner, *faster]
    return _build_bins(vessel, technology, increments, speed_range, bins)


def build_calibration_bins(
    vessel: Vessel,
    technology: FleetTechnology,
    increments: Sequence[VesselIncrement],
    speed_range: SpeedRange,
    reach: float,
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
    reach
        Reach of the time-step's own year, up or down, in knots.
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
    grid = _calculate_grid(speed_range, mu_start, reach, bin_count)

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
    speed_range: SpeedRange, mu_start: float, reach: float, bin_count: int
) -> _Grid:
    """
    Calculate the grid of unclipped mean speeds of a vessel's bins.

    mu_start, held within the technical bounds, is the middle one, with as many on
    each side, evenly spaced up to the reach or, where the reach is unlimited, the
    bounds. A mean speed beyond the bounds is held at them. The spacing is the reach
    over the bins on a side, or where the reach is unlimited, the distance between
    the bounds over the spaces between the bins, and the resolution a hundredth of
    it.

    Parameters
    ----------
    speed_range
        Speed range of the vessel.
    mu_start
        Unclipped mean speed the time-step starts at, in knots.
    reach
        Reach of the time-step's own year, up or down, in knots.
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

    if np.isinf(reach):
        spacings = np.where(steps < 0, mu_middle - mu_low, mu_high - mu_middle) / half
        spacing = (mu_high - mu_low) / (bin_count - 1)
    else:
        spacings = np.full(steps.size, reach / half)
        spacing = reach / half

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


def _calculate_outer_bins(
    speed_range: SpeedRange,
    inner: Sequence[_Bin],
    grid: _Grid,
    reaches: FloatArray,
    idx: int,
) -> tuple[list[_Bin], list[_Bin]]:
    """
    Calculate the bins only later years may sail, beyond the inner bins on either side.

    Each year after the time-step has a bin on each side at the grid's middle mean
    speed less and plus the year's reach, held within the technical bounds, which
    that year and the later ones may sail. Walking out from the inner bins, a bin is
    kept only where its mean speed lies further out than every bin kept on its side
    by more than the grid's resolution; otherwise an earlier year's bin already
    covers it. So a year whose reach extends no further adds none, and the bins past
    a bound are one, at the bound, sailed from the first year to reach it. A year's
    reach is a bin, not a bound: where that bin overloads a converter, it is dropped
    (``_build_bins``), and the year reaches only the bin before it. Where the reach
    of the time-step's own year is unlimited, the inner bins span the bounds, and
    there are none.

    Parameters
    ----------
    speed_range
        Speed range of the vessel.
    inner
        The bins of the time-step's own year, in increasing order of mean speed.
    grid
        Grid of unclipped mean speeds of the inner bins.
    reaches
        Reach of each year from the time-step on, up or down, in knots.
    idx
        Current time-step index.

    Returns
    -------
    list[_Bin]
        The slower outer bins, the nearest the inner bins first.
    list[_Bin]
        The faster outer bins, the nearest the inner bins first.
    """
    if np.isinf(reaches[0]):
        return [], []

    mu_low = speed_range.mu_low
    mu_high = speed_range.mu_high
    mu_middle = grid.means[grid.means.size // 2]

    mus_slower = np.clip(mu_middle - reaches[1:], mu_low, mu_high)
    mus_faster = np.clip(mu_middle + reaches[1:], mu_low, mu_high)

    slower = _calculate_later_bins(speed_range, mus_slower, idx)
    faster = _calculate_later_bins(speed_range, mus_faster, idx)

    return (
        _walk_out(slower, inner[0].mean, -1.0, grid.resolution),
        _walk_out(faster, inner[-1].mean, 1.0, grid.resolution),
    )


def _calculate_later_bins(
    speed_range: SpeedRange, unclipped_means: FloatArray, idx: int
) -> list[_Bin]:
    """
    Calculate a bin for each year after the time-step, which that year may sail on.

    Parameters
    ----------
    speed_range
        Speed range of the vessel.
    unclipped_means
        Unclipped mean speed of the bin of each year after the time-step, in knots.
    idx
        Current time-step index.

    Returns
    -------
    list[_Bin]
        The bins, in the order of their years.
    """
    bins = []

    for step, mu in enumerate(unclipped_means, start=idx + 1):
        bins.append(_calculate_bin(mu, speed_range, step))

    return bins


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
    trip = speed_range.limits.trip
    last_plan = vessel.expectation.last_plan
    unclipped_means, speeds, means, first_steps, shares = zip(*bins, strict=True)
    operating_shares = np.array(shares)

    operations = [calculate_operations(vessel, trip, column) for column in speeds]

    times_sea = stack_bins([operation.times_sea for operation in operations])
    times_port = stack_bins([operation.times_port for operation in operations])
    raw_sea = stack_per_key([operation.energy_sea for operation in operations])
    raw_port = stack_per_key([operation.energy_port for operation in operations])

    demand = calculate_energy_demand(
        vessel,
        technology,
        increments,
        last_plan,
        raw_sea,
        raw_port,
        times_sea,
        times_port,
    )

    overloaded = exceeds_power_capacity(
        vessel, demand.sea, demand.port, times_sea, times_port
    )
    kept = ~overloaded | (operating_shares > 0.0)
    operations = list(compress(operations, kept))

    return SpeedBins(
        first_steps=np.array(first_steps)[kept],
        operating_shares=operating_shares[kept],
        takes_moved_work=operating_shares[kept] != 1.0,
        speed_mean=stack_bins(means)[kept],
        speed_mean_unclipped=stack_bins(unclipped_means)[kept],
        speeds_condition=stack_bins(speeds)[..., kept],
        voyages=stack_bins([operation.voyages for operation in operations]),
        time_sea_condition=stack_bins(
            [operation.times_sea for operation in operations]
        ),
        time_port=stack_bins([operation.times_port for operation in operations]),
        cargo_miles=stack_bins([operation.cargo_miles for operation in operations]),
        cargo_miles_leg=stack_bins(
            [operation.cargo_miles_leg for operation in operations]
        ),
        cargo_miles_leg_nominal=stack_bins(
            [operation.cargo_miles_leg_nominal for operation in operations]
        ),
        raw_energy_sea_condition=stack_per_key(
            [operation.energy_sea for operation in operations]
        ),
        raw_energy_port=stack_per_key(
            [operation.energy_port for operation in operations]
        ),
        energy_sea_condition=_keep_per_key(demand.sea, kept),
        energy_sea_leg=_keep_per_key(demand.sea_leg, kept),
        energy_port=_keep_per_key(demand.port, kept),
        booked_energy_sea_leg=_keep_per_key(demand.booked_sea_leg, kept),
        booked_energy_port=_keep_per_key(demand.booked_port, kept),
        shore_power_potential_port=demand.potential[..., kept],
    )


def _keep_per_key(
    energies: Mapping[EnergyDemandID, FloatArray], kept: BoolArray
) -> dict[EnergyDemandID, FloatArray]:
    """Keep the energy of the kept bins, per energy demand type."""
    return {key: value[..., kept] for key, value in energies.items()}
