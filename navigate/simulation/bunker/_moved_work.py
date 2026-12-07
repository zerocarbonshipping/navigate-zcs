# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
The work a vessel type moves from its operating point to its speed bins in the LP.

A vessel type whose fleet manages its speed has, beside its operating point on its
expectation, the speed bins its fleet builds (``SpeedBins``), indexed by k from 0.
The operating point sails bin k for a share o_k of its year, exactly 1 at a bin it
sails the whole year. The LP may move the work of one of the type's vessels from the
operating point to the bins: the variable w_k is the work moved to bin k, in days of
the operating point's year, and m_k = w_k / D its share of the year's work, with D the
days of a year. The work itself is fixed: what a ship-year does at the operating point
takes

    t_k = C_op / C_k

ship-years at bin k, with C_k the cargo-miles of a ship-year at bin k and
C_op = \sum_k o_k C_k the operating point's. A quantity the operating point has Q_op
of in a year, and bin k Q_k, so becomes

    Q_op + \sum_k (t_k Q_k - Q_op) w_k / D

The energy each demand needs, the shore-power limit of each port and the allowance
of each regulation are such quantities, and so are the ship-years the work takes.
Their rows take the terms on the left-hand side (``set_moved_work_coefficients``).
In the rows of the energy, the shore-power limits and a vessel's INDIVIDUAL threshold,
Q_op stands on the right-hand side. A FLEXIBLE pool sums its members' allowances on
the right-hand side of the pool's row, while each member's terms stand in the row
that defines its pooled term. The work moved is at most the year's
(moved_work_within_year). The cargo-miles on each leg are such quantities too, which
no row holds: the bunkering evaluates their terms at the solution. With no work
moved, the LP is the operating point's; a bin the operating point sails the whole
year has no variable.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.util import DAYS_PER_YEAR, subtract

if TYPE_CHECKING:
    import numpy.typing as npt

    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._solver import Constraint, Terms, Variable
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray, FloatLike


class MovedWork(NamedTuple):
    """The moved-work variables of a vessel type in a build, with its bins."""

    bins: SpeedBins
    variables: dict[int, Variable]
    ship_years: FloatArray


def get_moved_bins(bins: SpeedBins) -> list[int]:
    """
    Return the bins a vessel type can move its work to.

    Every bin but one the operating point sails the whole year, whose share is
    exactly 1 (``SpeedBins``): moving work to it would change nothing.

    Parameters
    ----------
    bins
        Speed bins of the vessel type.

    Returns
    -------
    list[int]
        Index of each such bin.
    """
    return [k for k, o_k in enumerate(bins.operating_shares) if o_k != 1.0]


def get_moved_work(alg: BunkerAlgorithm, vessel: Vessel) -> MovedWork | None:
    """
    Return the moved-work variables of a vessel type in the LP, with its bins' t.

    Parameters
    ----------
    alg
        The algorithm instance.
    vessel
        Vessel type in the LP.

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
    variables = {k: alg.moved_work[v, k] for k in get_moved_bins(bins)}

    if not variables:
        return None

    cargo_miles_op = bins.cargo_miles @ bins.operating_shares

    return MovedWork(bins, variables, cargo_miles_op / bins.cargo_miles)


def calculate_moved_work_changes(
    moved: MovedWork, quantity_bins: FloatArray, quantity: npt.ArrayLike
) -> FloatArray:
    """
    Calculate what a day of work moved to each bin takes off a quantity of the year.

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
        Quantity of each bin, the bin last, per year.
    quantity
        Quantity of the operating point, of the shape of `quantity_bins` without its
        last axis, per year.

    Returns
    -------
    FloatArray
        Change per day moved to each bin, the bin last, per year per day.
    """
    quantity_op = np.asarray(quantity)[..., np.newaxis]
    return subtract(quantity_op, moved.ship_years * quantity_bins) / DAYS_PER_YEAR


def set_moved_work_coefficients(
    alg: BunkerAlgorithm,
    constraint: Constraint,
    moved: MovedWork,
    quantity_bins: FloatArray,
    quantity: FloatLike,
) -> Terms:
    """
    Set the moved work's coefficients in a row holding a quantity of the year.

    The coefficients stand on the left-hand side of the row
    (``calculate_moved_work_changes``). The operating point's quantity stands on
    the right-hand side of the row, or of the pool's row for the allowance of a
    FLEXIBLE pool's member (module docstring).

    Parameters
    ----------
    alg
        The algorithm instance.
    constraint
        Row of the quantity.
    moved
        Moved work of the vessel type.
    quantity_bins
        Quantity of each bin, per year.
    quantity
        Quantity of the operating point, per year.

    Returns
    -------
    Terms
        Each variable of the moved work with its coefficient.
    """
    changes = calculate_moved_work_changes(moved, quantity_bins, quantity)
    terms: Terms = []

    for k, variable in moved.variables.items():
        coefficient = float(changes[k])
        set_moved_work_coefficient(alg, constraint, variable, coefficient)
        terms.append((variable, coefficient))

    return terms


def set_moved_work_coefficient(
    alg: BunkerAlgorithm, constraint: Constraint, variable: Variable, coefficient: float
) -> None:
    """
    Set a moved-work variable's coefficient in a row, noting the row as one it is in.

    A zero in a row the variable is not in is no term, and is neither written nor
    noted. A coefficient that falls to zero in a row the variable is in is written,
    so that the row keeps no term of an earlier build.

    The rows noted are those whose coefficients the variable's removal clears
    (``remove_redundant_moved_work``); a row removed before the variable leaves
    them (``remove_moved_work_row``).

    Parameters
    ----------
    alg
        The algorithm instance.
    constraint
        Row of the coefficient.
    variable
        Moved-work variable.
    coefficient
        Coefficient of the variable in the row.
    """
    rows = alg.moved_work_rows.setdefault(variable, set())
    if coefficient == 0.0 and constraint not in rows:
        return

    alg.model.set_coefficient(constraint, variable, coefficient)
    rows.add(constraint)


def remove_moved_work_row(alg: BunkerAlgorithm, constraint: Constraint) -> None:
    """
    Remove a row that holds moved-work terms while the moved work stays.

    The moved work's coefficients in the row are cleared first: the HiGHS model
    keeps a removed row's entries, which the selection would count among those of
    a moved-work column (``_selection``). The row then leaves the rows noted for
    each variable, so that a variable removed later clears its coefficients only
    in rows still in the model: Gurobi rejects a coefficient set in a removed row.

    Parameters
    ----------
    alg
        The algorithm instance.
    constraint
        Row removed.
    """
    for variable, rows in alg.moved_work_rows.items():
        if constraint in rows:
            alg.model.set_coefficient(constraint, variable, 0.0)
            rows.discard(constraint)

    alg.model.remove_constraint(constraint)
