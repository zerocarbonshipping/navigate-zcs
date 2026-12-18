# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
Transfer the expected bunkering's solution to the dates its LP skipped.

A vessel type's value at a skipped date, at time x between the held dates a and b
that held the type, x_a < x < x_b, lies on the straight line between theirs,

    y = y_a + \lambda (y_b - y_a),    \lambda = (x - x_a) / (x_b - x_a),

and before the first of those held dates or past the last it is the nearest one's,
a = b and \lambda = 0. That is where the type's count is positive and a held date
held it. Elsewhere a skipped date is a held date without the type: the paths keep
the zeros of ``reset_expected_bunkering``, and the type moved no work, its shares
zero in the order of the step's bins.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core.enum_ import BunkerScopeID
from navigate.util import divide_nonzero

if TYPE_CHECKING:
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray, FloatLike, IntArray


class _Skipped(NamedTuple):
    """Skipped dates, each placed between the held dates a and b around it."""

    # indices of the skipped dates, of the held date a before each and of the held
    # date b after it; the nearest held date is both for a date outside them
    steps: IntArray
    a: IntArray
    b: IntArray

    # how far along the line from a to b each date lies, \lambda
    fractions: FloatArray


def transfer_skipped_dates(alg: BunkerAlgorithm) -> None:
    """
    Transfer each vessel type's rates, prices and shares to the dates the LP skipped.

    The expected scope's paths read at every date from the step, those that
    ``reset_expected_bunkering`` clears (``list_expected_bunkering_paths``), take the
    line between the type's held dates (module docstring). It runs once the
    regulations are settled, so the expenses settlement adds at the held dates are on
    the line too.

    The share of the work moved to each speed bin is a mix of two held dates'
    shares, so it is a share again. A bin the date may not sail yet
    (``SpeedBins.first_steps``) gets none, as that work stays at the operating
    point, which every date sails.

    Nothing that stands for a held date's gap, such as a producer's orders, is
    written: an order at a skipped date would count again what the held date after
    it ordered. With every date held, nothing is written.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    if alg.scope != BunkerScopeID.EXPECTED:
        return

    x = alg.timeline
    held = alg.held.steps
    steps = np.setdiff1d(np.arange(held[0], x.size), held)
    if steps.size == 0:
        return

    for fleet in alg.fleets.values():
        counts = fleet.expectation.count

        for vessel in fleet.vessels:
            _clear_moved_work_shares(vessel, steps)

            type_held = held[vessel.expectation.in_expected_bunkering[held]]
            counted = steps[counts[vessel.name, alg.scope][steps] > 0.0]
            if type_held.size == 0 or counted.size == 0:
                continue

            skipped = _place_skipped(x, type_held, counted)

            _interpolate_paths(vessel, skipped)
            _interpolate_moved_work_shares(vessel, skipped)


def _place_skipped(x: FloatArray, held: IntArray, steps: IntArray) -> _Skipped:
    """
    Place skipped dates between the held dates around them.

    Parameters
    ----------
    x
        Dates, in years.
    held
        Indices of the held dates, increasing.
    steps
        Indices of the skipped dates, increasing.

    Returns
    -------
    _Skipped
        The skipped dates, with the held dates around each and how far along.
    """
    following = np.searchsorted(held, steps)
    a = held[np.maximum(following - 1, 0)]
    b = held[np.minimum(following, held.size - 1)]

    fractions = divide_nonzero(x[steps] - x[a], x[b] - x[a])

    return _Skipped(steps, a, b, fractions)


def _interpolate_paths(vessel: Vessel, skipped: _Skipped) -> None:
    """
    Interpolate a vessel type's expected bunkering paths to the dates skipped.

    Parameters
    ----------
    vessel
        Vessel type whose paths are written.
    skipped
        The dates skipped, placed between the held dates around each.
    """
    steps, a, b, fractions = skipped

    for y in vessel.expectation.list_expected_bunkering_paths():
        y[steps] = _interpolate(y[a], y[b], fractions)


def _clear_moved_work_shares(vessel: Vessel, steps: IntArray) -> None:
    """
    Clear the share of a type's work moved to each bin at the dates skipped.

    Parameters
    ----------
    vessel
        Vessel type whose shares are cleared.
    steps
        Indices of the dates skipped.
    """
    expectation = vessel.expectation
    bins = expectation.speed_bins
    size = 0 if bins is None else bins.operating_shares.size

    for step in steps:
        expectation.moved_work_shares[step] = np.zeros(size)


def _interpolate_moved_work_shares(vessel: Vessel, skipped: _Skipped) -> None:
    """
    Interpolate the share of a type's work moved to each bin to the dates skipped.

    Parameters
    ----------
    vessel
        Vessel type whose shares are written.
    skipped
        The dates skipped, placed between the held dates around each.
    """
    expectation = vessel.expectation
    bins = expectation.speed_bins
    m = expectation.moved_work_shares

    for step, a, b, fraction in zip(*skipped, strict=True):
        shares = _interpolate(m[a], m[b], fraction)

        if bins is not None:
            shares[bins.first_steps > step] = 0.0

        m[step] = shares


def _interpolate(y_a: FloatArray, y_b: FloatArray, fraction: FloatLike) -> FloatArray:
    """Return the values a fraction along the line from y_a to y_b."""
    return y_a + fraction * (y_b - y_a)
