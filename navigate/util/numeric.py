# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Numeric helpers.

Negligible values, snapping to whole numbers and grid points, safe division, step
lengths, held dates and their layout, monotonicity tests, interpolation, index lookup,
yearly fractions over a span and growth.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, NamedTuple, overload

import numpy as np

if TYPE_CHECKING:
    from collections.abc import Callable

    import numpy.typing as npt

    from navigate.util.types_ import (
        BoolArray,
        DateArray,
        FloatArray,
        FloatLike,
        IntArray,
    )

# a remainder of floating-point arithmetic lies within this fraction of its scale:
# cancellation leaves about 1e-16 to 1e-15 of the operands, while real values lie
# above 1e-11 of theirs
RELATIVE_TOLERANCE = 1e-12


def is_negligible(value: npt.ArrayLike, scale: npt.ArrayLike) -> BoolArray:
    """
    Test whether a value is zero in substance against the scale it was computed on.

    Parameters
    ----------
    value
        Value to test, scalar or array.
    scale
        Magnitude of what the value was computed from, in the value's unit, such as
        the larger operand of a difference or the total a count belongs to; finite.

    Returns
    -------
    BoolArray
        Whether the value lies within ``RELATIVE_TOLERANCE`` of its scale, with the
        broadcast shape of the inputs (0-d for scalar inputs).
    """
    return np.abs(value) <= RELATIVE_TOLERANCE * np.abs(scale)


def drop_negligible(value: npt.ArrayLike, scale: npt.ArrayLike) -> FloatArray:
    """
    Set the values negligible against their scale to exact zero.

    Parameters
    ----------
    value
        Value to clean, scalar or array.
    scale
        Magnitude of what the value was computed from, as for ``is_negligible``.

    Returns
    -------
    FloatArray
        The value, zero where negligible, with the broadcast shape of the inputs (0-d
        for scalar inputs).
    """
    return np.where(is_negligible(value, scale), 0.0, value)


def subtract(
    minuend: npt.ArrayLike, subtrahend: npt.ArrayLike, *, tolerance: npt.ArrayLike = 0.0
) -> FloatArray:
    """
    Subtract two values, exactly zero where they are equal to rounding or tolerance.

    The difference is dropped where it is negligible against the larger magnitude of
    the operands, or within the tolerance. The operands are finite: against an
    infinite one, every finite difference is negligible.

    Parameters
    ----------
    minuend
        Value subtracted from, scalar or array.
    subtrahend
        Value subtracted, scalar or array, in the minuend's unit.
    tolerance
        Amount within which the operands are equal, scalar or array, in the
        minuend's unit, such as the noise of the LP that made them equal.

    Returns
    -------
    FloatArray
        The difference, with the broadcast shape of the inputs (0-d for scalar
        inputs).
    """
    difference = np.subtract(minuend, subtrahend)
    scale = np.maximum(np.abs(minuend), np.abs(subtrahend))

    is_equal = is_negligible(difference, scale) | (np.abs(difference) <= tolerance)
    return np.where(is_equal, 0.0, difference)


def calculate_total_tolerance(tolerance: float, count: float) -> float:
    """
    Calculate the tolerance of an LP value that totals a count of equal members.

    A member's value, the total over the count, is zero below the tolerance. The
    solver resolves the total itself to the tolerance and no further, so a total
    below it is zero too, whatever the count (``CODESTYLE.md``, Numerics).

    Parameters
    ----------
    tolerance
        Tolerance the LP was solved to.
    count
        Number of members the value totals, such as the vessels of a type; above
        zero.

    Returns
    -------
    float
        Tolerance of the total: the tolerance times the count, and never below the
        tolerance.
    """
    return tolerance * max(count, 1.0)


@overload
def snap_to_whole(value: float, scale: float) -> float: ...


@overload
def snap_to_whole(value: FloatArray, scale: npt.ArrayLike) -> FloatArray: ...


def snap_to_whole(value: FloatLike, scale: npt.ArrayLike) -> FloatLike:
    """
    Snap a value to the nearest whole number where it lies a negligible distance off.

    Parameters
    ----------
    value
        Value to snap, scalar or array, finite.
    scale
        Magnitude of what the value was computed from, as for ``is_negligible``.

    Returns
    -------
    FloatLike
        The nearest whole number where the value's distance from it is negligible
        against the scale, the value elsewhere, mirroring the input's scalar- or
        arrayness.
    """
    whole = np.round(value)
    return whole + drop_negligible(value - whole, scale)


class SnapGrid:
    """
    Snap values to the grid points they lie a negligible distance off.

    A grid point at 0 is snapped to only by an exact 0.

    Parameters
    ----------
    points
        Points to snap to, finite and strictly increasing.
    """

    def __init__(self, points: FloatArray) -> None:
        # the point's own magnitude, not the grid's: a distant end of the grid, such
        # as a large number standing in for infinity, would swallow real inputs
        tolerance = RELATIVE_TOLERANCE * np.abs(points)

        # each window ends halfway to its neighbours, so windows never overlap and
        # a value on a grid point always snaps to that point
        midpoints = (points[:-1] + points[1:]) / 2.0

        self._points = points
        self._lower = np.maximum(points - tolerance, np.append(-np.inf, midpoints))
        self._upper = np.minimum(points + tolerance, np.append(midpoints, np.inf))

    @overload
    def snap(self, value: float) -> float: ...

    @overload
    def snap(self, value: FloatArray) -> FloatArray: ...

    def snap(self, value: FloatLike) -> FloatLike:
        """
        Snap a value to the grid point it lies a negligible distance off, if any.

        Parameters
        ----------
        value
            Value to snap, scalar or array; a NaN or an infinity stays as it is.

        Returns
        -------
        FloatLike
            The grid point where the value lies within its window, the value
            elsewhere, mirroring the input's scalar- or arrayness.
        """
        # the only window the value can lie in, the last one beyond the grid
        indices = np.searchsorted(self._upper, value)
        indices = np.minimum(indices, self._points.size - 1)

        is_inside = (self._lower[indices] <= value) & (value <= self._upper[indices])
        snapped = np.where(is_inside, self._points[indices], value)

        # np.where answers a scalar input with a 0-d array
        return snapped if isinstance(value, np.ndarray) else float(snapped)


def divide_nonzero(
    numerator: npt.ArrayLike, denominator: npt.ArrayLike, default: float = 0.0
) -> FloatArray:
    """
    Divide the numerator by the denominator where it is positive, defaults elsewhere.

    Parameters
    ----------
    numerator
        Numerator, scalar or array.
    denominator
        Denominator, scalar or array.
    default
        Value used where the denominator is not positive.

    Returns
    -------
    FloatArray
        Quotients with the broadcast shape of the inputs (0-d for scalar inputs).
    """
    numerator = np.asarray(numerator)
    denominator = np.asarray(denominator)

    # allocate the broadcast shape of both inputs so it fits np.divide's out=
    dtype = np.result_type(numerator, denominator)
    shape = np.broadcast(numerator, denominator).shape
    quotients = np.full(shape, default, dtype=dtype)

    # entries excluded by where= keep the prefilled default
    np.divide(numerator, denominator, out=quotients, where=denominator > 0.0)
    return quotients


def step_lengths(years: FloatArray) -> FloatArray:
    """
    Return the length of the step ending at each date, the first taken as one year.

    Parameters
    ----------
    years
        Dates, in years.

    Returns
    -------
    FloatArray
        Length of the step ending at each date, in years.
    """
    return np.insert(np.diff(years), 0, 1.0)


class HeldDates(NamedTuple):
    """The dates of a timeline a look-ahead holds, with the years each stands for."""

    # indices into the timeline of the dates held, increasing
    steps: IntArray

    # the years the decisions at each date stand for
    gaps: FloatArray

    # the years the annual rates at each date stand for, one year where a scope
    # realises its own date alone
    periods: FloatArray


def calculate_held_dates(timeline: FloatArray, steps: IntArray) -> HeldDates:
    """
    Return dates of a timeline, each with its gap and its period.

    A date's gap runs from the date held before it, and the first's over the time
    step ending at it. Its period runs to the date held after it, and the last's to
    the end of the timeline, as far past the last date as the step ending there.

    Parameters
    ----------
    timeline
        Dates, in years.
    steps
        Indices of the dates held, increasing.

    Returns
    -------
    HeldDates
        The dates, with the gap and period of each, in years.
    """
    times = timeline[steps]
    lengths = step_lengths(timeline)
    between = np.diff(times)

    last_period = timeline[-1] - times[-1] + lengths[-1]

    gaps = np.insert(between, 0, lengths[steps[0]])
    periods = np.append(between, last_period)

    return HeldDates(steps, gaps, periods)


def lay_out_held_dates(
    dates: DateArray, idx: int, annual_years: int, period_years: int
) -> IntArray:
    """
    Return the dates a look-ahead from a time step holds, year by year then by period.

    It holds every date less than the annual years after the time step's, where
    29 February moves to 1 March in a year without one. Of the later dates, it holds
    the first in each calendar period, the period's length of years from 1 January of
    a year divisible by that length; a calendar period without a later date holds
    none.

    Parameters
    ----------
    dates
        Dates of the timeline.
    idx
        Index of the time step.
    annual_years
        Years from the time step's date in which every date is held.
    period_years
        Length of each calendar period, in years.

    Returns
    -------
    IntArray
        Indices of the dates held, increasing, the time step's first.
    """
    steps = np.arange(idx, dates.size)

    month = dates[idx].astype("datetime64[M]")
    day = dates[idx] - month.astype("datetime64[D]")
    annual_end = (month + 12 * annual_years).astype("datetime64[D]") + day

    is_annual = dates[steps] < annual_end
    later = steps[~is_annual]

    years = dates[later].astype("datetime64[Y]").astype(int)
    calendar_periods = (years + 1970) // period_years
    _, firsts = np.unique(calendar_periods, return_index=True)

    return np.concatenate([steps[is_annual], later[firsts]])


def is_strictly_increasing(values: FloatArray) -> bool:
    """
    Test whether every value exceeds the one before it.

    Parameters
    ----------
    values
        Values to test, in order, such as the points of a table axis.

    Returns
    -------
    bool
        Whether ``values`` is strictly increasing.
    """
    return not np.any(np.diff(values) <= 0)


def is_nondecreasing(values: FloatArray) -> bool:
    """
    Test whether no value falls below the one before it.

    Parameters
    ----------
    values
        Values to test, in order.

    Returns
    -------
    bool
        Whether ``values`` is nondecreasing.
    """
    return not np.any(np.diff(values) < 0)


def average_yearly_flow(
    yearly_flow: FloatArray, youngest: float, oldest: float
) -> float:
    """
    Average a flow given per whole year of age over a range of ages.

    The flow runs linearly between whole years and holds its end values beyond
    them, so the trapezoid rule over the bounds and the whole years between them
    is exact.

    Parameters
    ----------
    yearly_flow
        Flow at the ages 0, 1, 2, ... years.
    youngest
        Youngest age of the range, in years.
    oldest
        Oldest age of the range, in years; at or below ``youngest`` the range is
        the single age ``youngest``.

    Returns
    -------
    float
        Mean flow over the ages from ``youngest`` to ``oldest``.
    """
    ages = np.arange(yearly_flow.size)
    if oldest <= youngest:
        return float(np.interp(youngest, ages, yearly_flow))

    inner = ages[(ages > youngest) & (ages < oldest)]
    bounds = np.concatenate(([youngest], inner, [oldest]))
    flow = np.interp(bounds, ages, yearly_flow)
    return float(np.trapezoid(flow, bounds)) / (oldest - youngest)


def find_nearest_indices(grid: FloatArray, queries: FloatArray) -> IntArray:
    """
    Find the index of the grid point nearest to each query.

    Reference: https://stackoverflow.com/questions/2566412/find-nearest-value-in-numpy-array
    Answer by "anthonybell".

    Parameters
    ----------
    grid
        Points to search, sorted ascending.
    queries
        Values to find the nearest grid point of.

    Returns
    -------
    IntArray
        Index of the nearest grid point, one per query; a tie goes to the higher.
    """
    last = len(grid) - 1

    indices = np.searchsorted(grid, queries, side="left")
    previous = grid[np.maximum(indices - 1, 0)]
    current = grid[np.minimum(indices, last)]

    is_past_end = indices > last
    is_previous_closer = np.fabs(queries - previous) < np.fabs(queries - current)
    return indices - (is_past_end | is_previous_closer)


def find_nearest_index(grid: FloatArray, query: float) -> int:
    """
    Find the index of the grid point nearest to the query.

    Scalar counterpart of ``find_nearest_indices``.

    Parameters
    ----------
    grid
        Points to search, sorted ascending.
    query
        Value to find the nearest grid point of.

    Returns
    -------
    int
        Index of the nearest grid point.
    """
    return int(find_nearest_indices(grid, np.array([query]))[0])


@overload
def calculate_kept_fraction(kept_per_year: float, years: float) -> float: ...


@overload
def calculate_kept_fraction(kept_per_year: float, years: FloatArray) -> FloatArray: ...


def calculate_kept_fraction(kept_per_year: float, years: FloatLike) -> FloatLike:
    """
    Calculate the fraction kept over a span, from the fraction kept per year.

    Parameters
    ----------
    kept_per_year
        Fraction of the value kept over a year, such as an inertia, in fraction/year.
    years
        Length of the span, such as a time step, in years; scalar or array.

    Returns
    -------
    FloatLike
        Fraction of the value kept over the span, in the shape of ``years``.
    """
    return np.power(kept_per_year, years)


def calculate_removed_fraction(removed_per_year: float, years: float) -> float:
    """
    Calculate the fraction removed over a span, from the fraction removed per year.

    The removal compounds: each year removes its fraction of what the years before
    left, so the fraction removed never exceeds 1.

    Parameters
    ----------
    removed_per_year
        Fraction of the value removed over a year, such as a scrap rate, in
        fraction/year.
    years
        Length of the span, such as a time step, in years.

    Returns
    -------
    float
        Fraction of the value removed over the span.
    """
    return 1.0 - calculate_kept_fraction(1.0 - removed_per_year, years)


def calculate_compound_growth(
    initial: float,
    growth_rate: Callable[[FloatArray], FloatArray],
    timeline: FloatArray,
) -> FloatArray:
    """
    Calculate a value compounding continuously at a yearly growth rate.

    The rate read at each whole year from the first date holds for the year after
    it, so the value at a date does not depend on the other dates of the timeline.

    Parameters
    ----------
    initial
        Value at the first date.
    growth_rate
        Growth rate at the times passed to it, in years from the first date, in
        fraction/year.
    timeline
        Simulation timeline, in years from the first date.

    Returns
    -------
    FloatArray
        Value at each date of the timeline.
    """
    # the whole years up to the first one at or after the last date
    years = np.arange(math.ceil(timeline[-1]) + 1.0)
    rates = np.log(1.0 + growth_rate(years[:-1]))
    exponents: FloatArray = np.insert(np.cumsum(rates), 0, 0.0)

    return initial * np.exp(np.interp(timeline, years, exponents))
