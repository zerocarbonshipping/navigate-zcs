# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Numeric helpers.

Negligible values, snapping to whole numbers and grid points, safe division, step
lengths, monotonicity tests, interpolation, index lookup, yearly fractions over a
span and growth.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, overload

import numpy as np

if TYPE_CHECKING:
    from collections.abc import Callable

    import numpy.typing as npt

    from navigate.util.types_ import BoolArray, FloatArray, FloatLike, IntArray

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


@overload
def average_yearly_flow(
    yearly_flow: FloatArray, youngest: float, oldest: float
) -> float: ...


@overload
def average_yearly_flow(
    yearly_flow: FloatArray, youngest: FloatArray, oldest: FloatArray
) -> FloatArray: ...


def average_yearly_flow(
    yearly_flow: FloatArray, youngest: FloatLike, oldest: FloatLike
) -> FloatLike:
    """
    Average a flow given per whole year of age over ranges of ages.

    The flow runs linearly between whole years and holds its end values beyond
    them, so the trapezoid rule over the part of each year a range covers, and of
    the ages before the first and after the last, is exact.

    Parameters
    ----------
    yearly_flow
        Flow at the ages 0, 1, 2, ... years.
    youngest
        Youngest age of each range, in years, scalar or array.
    oldest
        Oldest age of each range, in years, in the shape of ``youngest``; at or
        below ``youngest`` the range is the single age ``youngest``.

    Returns
    -------
    FloatLike
        Mean flow over the ages from ``youngest`` to ``oldest``, in the shape of
        ``youngest``.
    """
    ages = np.arange(yearly_flow.size, dtype=float)
    lower = np.append(-np.inf, ages)
    upper = np.append(ages, np.inf)

    # each range, one per row, cut into the parts each stretch of ages holds; the
    # bounds are applied one at a time, as np.clip is slower on arrays this small
    starts = np.minimum(np.maximum(np.expand_dims(youngest, -1), lower), upper)
    ends = np.minimum(np.maximum(np.expand_dims(oldest, -1), lower), upper)
    heights = np.interp(starts, ages, yearly_flow) + np.interp(ends, ages, yearly_flow)
    area = np.sum((ends - starts) * heights, axis=-1) / 2.0

    width = np.subtract(oldest, youngest)
    point = np.interp(youngest, ages, yearly_flow)
    mean = np.where(width > 0.0, divide_nonzero(area, width), point)

    return mean if np.ndim(mean) else float(mean)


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
