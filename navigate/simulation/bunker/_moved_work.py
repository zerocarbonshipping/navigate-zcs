# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
The work a vessel type moves from its operating point to its speed bins in the LP.

A vessel type whose fleet manages its speed has, beside its operating point on its
expectation, the speed bins its fleet builds (``SpeedBins``), indexed by k from 0.
The operating point sails bin k for a share o_k of its year, exactly 1 at a bin it
sails the whole year. The LP may move the work of the type's n vessels from the
operating point to the bins: the variable w_k is the work the type moves to bin k,
in ship-days of the operating point's year (``_vessel_totals``), and w_k / (n D)
its share of the type's work, with D the days of a year. The work itself is fixed:
what a ship-year does at the operating point takes

    t_k = C_op / C_k

ship-years at bin k, with C_k the cargo-miles of a ship-year at bin k and
C_op = \sum_k o_k C_k the operating point's. A quantity a vessel has Q_op of in a
year at the operating point, and Q_k at bin k, so becomes for the type

    n Q_op + \sum_k (t_k Q_k - Q_op) w_k / D

The coefficients of the moved work are a vessel's, whatever the count. The energy
booked for each demand, the shore-power limit of each port and the allowance of
each regulation are such quantities, and so are the ship-years the work takes.
Their rows take the terms on the left-hand side (``set_moved_work_coefficients``).
In the rows of the shore-power limits and of a vessel type's INDIVIDUAL threshold,
n Q_op stands on the right-hand side, and in those of the energy n times the need
booked from Q_op, Q_op less a credit (``book_energy`` in navigate.simulation.fleet).
The right-hand side of a FLEXIBLE pool's row sums its members' n Q_op, while each
member's terms stand in the row that defines its pooled term. The work moved is
at most the year's, n D ship-days (moved_work_within_year). The cargo-miles on each
leg are such quantities too, which no row holds: the bunkering evaluates their
terms at the solution. With no work moved, the LP is the operating point's; a bin
the operating point sails the whole year has no variable. A block moves work only
to the bins it may sail (``get_moved_bins``), every bin the operating point sails
among them.

The mean speed of a block's work, with \mu_k the mean speed of bin k and \mu_op
that of the operating point's work,

    \mu_op + \sum_k (\mu_k - \mu_op) w_k / (n D)

is linear in the work moved too: rows hold it within its limit of the block before
(``speed_change``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.util import DAYS_PER_YEAR, subtract

if TYPE_CHECKING:
    import numpy.typing as npt

    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._solver import Constraint, Model, Terms, Variable
    from navigate.util.types_ import FloatArray, FloatLike


class MovedWork(NamedTuple):
    """The moved-work variables of a vessel type in a build, with its bins."""

    bins: SpeedBins
    variables: dict[int, Variable]
    ship_years: FloatArray


def get_moved_bins(bins: SpeedBins, idx: int) -> list[int]:
    """
    Return the bins a vessel type can move its work to at a held date.

    They are the bins that take moved work (``SpeedBins.takes_moved_work``) and that
    the date may sail (``SpeedBins.first_steps``).

    Parameters
    ----------
    bins
        Speed bins of the vessel type.
    idx
        Index of the time-step of the held date.

    Returns
    -------
    list[int]
        Index of each such bin.
    """
    moved = bins.takes_moved_work & (bins.first_steps <= idx)

    bins_moved: list[int] = np.flatnonzero(moved).tolist()
    return bins_moved


def get_moved_work(block: DateBlock, vessel: Vessel) -> MovedWork | None:
    """
    Return the moved-work variables of a vessel type in a year, with its bins' t.

    Parameters
    ----------
    block
        The date block.
    vessel
        Vessel type in the block.

    Returns
    -------
    MovedWork | None
        The bins, the variable of each bin the type can move work to, and the
        ship-years each bin takes for a ship-year of the operating point's work, t;
        None where the type cannot move work.
    """
    bins = vessel.expectation.speed_bins
    if bins is None:
        return None

    v = vessel.name
    variables = {k: block.moved_work[v, k] for k in get_moved_bins(bins, block.idx)}

    if not variables:
        return None

    cargo_miles_op = bins.cargo_miles @ bins.operating_shares

    return MovedWork(bins, variables, cargo_miles_op / bins.cargo_miles)


def calculate_moved_work_changes(
    moved: MovedWork, quantity_bins: FloatArray, quantity: npt.ArrayLike
) -> FloatArray:
    """
    Calculate what a ship-day of work moved to each bin takes off a quantity.

    The change of bin k, (Q_op - t_k Q_k) / D, is the coefficient of w_k in a row
    holding the quantity (module docstring). A change equal to rounding is an exact
    zero, so that on a route of one sailing condition per leg, where the quantities
    in port and the cargo-miles on each leg per unit of work are the same in every
    bin, the moved work changes them by exactly nothing.

    Parameters
    ----------
    moved
        Moved work of the vessel type.
    quantity_bins
        Quantity of a vessel at each bin, the bin last, per year.
    quantity
        Quantity of a vessel at the operating point, of the shape of
        `quantity_bins` without its last axis, per year.

    Returns
    -------
    FloatArray
        Change per ship-day moved to each bin, the bin last, per year per day.
    """
    quantity_op = np.asarray(quantity)[..., np.newaxis]
    return subtract(quantity_op, moved.ship_years * quantity_bins) / DAYS_PER_YEAR


def set_moved_work_coefficients(
    model: Model,
    constraint: Constraint,
    moved: MovedWork,
    quantity_bins: FloatArray,
    quantity: FloatLike,
) -> Terms:
    """
    Set the moved work's coefficients in a row holding a quantity of the block.

    The coefficients stand on the left-hand side of the row
    (``calculate_moved_work_changes``), and the count times the operating point's
    quantity, or the need booked from it for the energy, on the right-hand side of
    the row, or of the pool's row for the allowance of a FLEXIBLE pool's member
    (module docstring).

    Parameters
    ----------
    model
        The LP the row belongs to.
    constraint
        Row of the quantity.
    moved
        Moved work of the vessel type.
    quantity_bins
        Quantity of a vessel at each bin, per year.
    quantity
        Quantity of a vessel at the operating point, per year.

    Returns
    -------
    Terms
        Each variable of the moved work with its coefficient.
    """
    changes = calculate_moved_work_changes(moved, quantity_bins, quantity)
    terms: Terms = []

    for k, variable in moved.variables.items():
        coefficient = float(changes[k])
        model.set_coefficient(constraint, variable, coefficient)
        terms.append((variable, coefficient))

    return terms
