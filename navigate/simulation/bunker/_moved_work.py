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

The energy each demand needs, the shore-power limit of each port and the volume each
tank holds per voyage are such quantities, and so are the ship-years the work takes.
Their rows keep Q_op on the right-hand side and take the terms on the left
(``set_moved_work_coefficients``), and the work moved is at most the year's
(moved_work_within_year). With no work moved, the LP is the operating point's; a bin
the operating point sails the whole year has no variable.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from navigate.util import DAYS_PER_YEAR, subtract

if TYPE_CHECKING:
    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._solver import Constraint, Terms, Variable
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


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


def set_moved_work_coefficients(
    alg: BunkerAlgorithm,
    constraint: Constraint,
    moved: MovedWork,
    quantity_bins: FloatArray,
    quantity: float,
) -> Terms:
    """
    Set the moved work's coefficients in a row holding a quantity of the year.

    The row holds the operating point's quantity Q_op on its right-hand side, and
    the coefficient of w_k is (Q_op - t_k Q_k) / D (module docstring). A change
    equal to rounding is an exact zero: on a route of one sailing condition per leg,
    the quantities in port per unit of work are the same in every bin.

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
    changes = subtract(quantity, moved.ship_years * quantity_bins) / DAYS_PER_YEAR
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
    alg.model.set_coefficient(constraint, variable, coefficient)
    alg.moved_work_rows.setdefault(variable, set()).add(constraint)


def remove_moved_work_row(alg: BunkerAlgorithm, constraint: Constraint) -> None:
    """
    Remove a row that holds moved-work terms while the moved work stays.

    The row leaves the rows noted for each variable, so that a variable removed
    later clears its coefficients only in rows still in the model: Gurobi rejects
    a coefficient set in a removed row.

    Parameters
    ----------
    alg
        The algorithm instance.
    constraint
        Row removed.
    """
    for rows in alg.moved_work_rows.values():
        rows.discard(constraint)

    alg.model.remove_constraint(constraint)
