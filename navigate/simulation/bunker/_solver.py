# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Solver interface of the bunker algorithm.

The bunker builds, solves and reads its linear program through ``Model``, which a
``Solver`` creates. The HiGHS and Gurobi adapters implement both; ``solver_backend``
chooses between them.

A solve returns the solution the solver ends at. Where the linear program has
several optimal solutions, or several optimal duals at one, which of them it returns
is the solver's: it can depend on the solver, its version and method, the order the
model was built in and the solve it starts from.

Precision
---------
The solver sees the costs scaled by one power of two per solve, the one that brings
the largest absolute cost of the columns the solve holds into [2^14, 2^15)
(``calculate_cost_scale``), so that the solver's tolerances, which are absolute, are
relative to the largest cost. A uniform scale leaves the optimal solutions as they
are, a power of two leaves every cost exact, and a basis stays optimal under it, so
a solve may start from the basis of another solve at another scale. The duals are
divided by the scale, back to the costs as set.

The band is where the tolerance tells rounding from real values. The rounding in a
reduced cost follows the largest cost of the LP, not the costs of the variable's own
constraints, so one scale serves every variable. A vessel type's columns hold its
totals, so their costs and reduced costs are per unit, as the largest cost is,
whatever the number of vessels: a type of few vessels has reduced costs as large as
one of many. Measured with HiGHS 1.15.1 over the quick decks of the simulation suite
and the examples, and in the bunkering LP of a global deck of the default library
with a strict fuel-intensity regulation on every vessel, on its coarse grid, the
rounding in a reduced cost stays below 1e-13 of the largest cost, and the smallest
real reduced cost is 1.23e-7 of it, in the global deck. At the default tolerance of
1e-6, a reduced cost below 1e-6 / 2^15 to 1e-6 / 2^14 of the largest cost, 3.05e-11
to 6.1e-11 by where in the band the scale puts it, counts as zero: at least 300
times above that rounding, and 2,000 to 4,000 times below that real value. Moving
the band by a power of two doubles one of the two margins and halves the other.

The blocks of an LP share its one scale, that of the largest cost of any block, so
the tolerance of each block is relative to that cost, not to its own. A block whose
costs lie far below another block's, as a later block's do under a discount rate
(``_block_weights``), has a tolerance that much wider against its own costs, and a
costlier solution of it within that tolerance can be returned as optimal.
"""

from __future__ import annotations

import math
import re
from typing import TYPE_CHECKING, Literal, NamedTuple, NewType, Protocol

import numpy as np

if TYPE_CHECKING:
    from pathlib import Path

    from navigate.core.enum_ import SolveStatusID
    from navigate.simulation.bunker._build import ElementName
    from navigate.util.types_ import FloatArray

# a column or row of a model, read and written only through that model
Variable = NewType("Variable", int)
Constraint = NewType("Constraint", int)

type Sense = Literal["==", "<=", ">="]

# a linear expression: each variable with its coefficient
type Terms = list[tuple[Variable, float]]


class ModelSize(NamedTuple):
    """Size of a linear program as the bunker built it."""

    rows: int
    columns: int
    nonzeros: int


class Solver(Protocol):
    """A solver backend set up with the settings of the bunker, creating its models."""

    def create_model(self, name: str) -> Model:
        """Create an empty linear program."""


class Model(Protocol):
    """
    A linear program the bunker builds, solves and changes between solves.

    Rows are added, and the widths of ranged rows set, before the first solve.
    Columns may be added at any time: ``add_variable``, then ``set_cost`` and
    ``set_coefficient`` in the rows already there; a column's cost is set before the
    first solve that holds it, and stays. Between solves the coefficients and
    right-hand sides may change. A solve after columns were added starts from the
    basis of an earlier solve where there is one, each column added since nonbasic
    at zero; which earlier solve, and where any other solve starts, each adapter
    says.
    """

    def add_variable(self, name: ElementName, *, free: bool = False) -> Variable:
        """
        Add a continuous variable with a zero cost.

        The variable is non-negative, or without a bound either way where it is free.
        """

    def add_constraint(self, sense: Sense, name: ElementName) -> Constraint:
        """Add an empty constraint, ``0 <sense> 0``."""

    def set_coefficient(
        self, constraint: Constraint, variable: Variable, value: float
    ) -> None:
        """Set the coefficient of a variable in a constraint."""

    def set_rhs(self, constraint: Constraint, value: float) -> None:
        """
        Set the right-hand side of a constraint.

        The right-hand side of a ranged constraint is its lower end, and its upper
        end follows at its width above it.
        """

    def set_width(self, constraint: Constraint, width: float) -> None:
        """
        Let an equality constraint hold up to a width above its right-hand side.

        The constraint becomes ranged, ``rhs <= lhs <= rhs + width``. It is set
        before the first solve, on a constraint added as ``"=="``, with a width
        above zero; a constraint never given one stays an equality.
        """

    def set_cost(self, variable: Variable, value: float) -> None:
        """Set the objective coefficient of a variable, before a solve holds it."""

    def solve(self) -> None:
        """
        Solve the linear program.

        The solver sees the costs scaled (module docstring, Precision), and the
        model holds them as set again after the solve, with ``dual`` returning the
        duals of those. ``value``, ``dual`` and ``activity`` return the solution of the
        last solve that ended optimal, which holds only the variables added before
        it.
        """

    @property
    def status(self) -> SolveStatusID:
        """Status of the last solve."""

    def value(self, variable: Variable) -> float:
        """Return the value of a variable at the last solution."""

    def dual(self, constraint: Constraint) -> float:
        """
        Return the dual value of a constraint at the last solution.

        It is a change of the total cost per unit its right-hand side rises by, both
        ends of a ranged constraint with it, which is zero or positive where its
        lower end binds and zero or negative where its upper end does. Where the
        cost has a kink there, it is an optimal dual the solver ended at: either end
        of the interval of optimal duals, or between them.
        """

    def activity(self, constraint: Constraint) -> float:
        """
        Return the value of a constraint's left-hand side at the last solution.

        It is the expression as built, at the values of the solution, whatever the
        right-hand side was set to since.
        """

    def rhs(self, constraint: Constraint) -> float:
        """Return the right-hand side of a constraint as last set, solved or not."""

    @property
    def size(self) -> ModelSize:
        """Numbers of rows, columns and nonzero coefficients the bunker set."""

    def compute_iis(self) -> list[str]:
        """
        Return the names of the constraints in an irreducible infeasible subset.

        The list is empty where the solver identifies none.
        """

    def write(self, path: Path) -> None:
        """
        Write the model to a file, in the format its extension names.

        Each row and column is named in it by ``format_file_name``.
        """

    def write_iis(self, path: Path) -> None:
        """
        Write the IIS of the last ``compute_iis`` to a file, in LP format.

        Each row and column is named in it by ``format_file_name``.
        """


def calculate_cost_scale(costs: FloatArray) -> float:
    """
    Calculate the power of two that brings the largest cost into [2^14, 2^15).

    The module docstring (Precision) says why the band is that one.

    Parameters
    ----------
    costs
        Costs of a linear program.

    Returns
    -------
    float
        The factor to scale the costs by.
    """
    largest = float(np.max(np.abs(costs), initial=0.0))

    # largest = m 2^e with m in [0.5, 1), so largest 2^(15 - e) lies in the band
    _, e = math.frexp(largest)

    return math.ldexp(1.0, 15 - e)


def format_file_name(name: ElementName) -> str:
    """
    Return the name of an LP element as a file of either solver can hold it.

    Each character an LP file cannot hold is replaced by an underscore, so that the
    date ``2031-01-01`` reads ``2031_01_01``. The characters kept are those of
    ``kLegalLpFileColRowNameChar`` in HiGHS, without its two curly quotes: its LP
    writer drops every row name once one holds another character, and every column
    name likewise. They leave out the operators of Gurobi's LP format, such as
    ``-``, ``+``, ``:`` and ``=``, which may not stand in a name there.
    """
    return re.sub(r'[^A-Za-z0-9.!"#$%&(),;?@_{}~]', "_", str(name))


def evaluate(model: Model, terms: Terms) -> float:
    """
    Evaluate a sum of variable-coefficient terms at the last solution.

    Parameters
    ----------
    model
        The model the variables belong to.
    terms
        Each variable with its coefficient.

    Returns
    -------
    float
        The sum of the coefficient-value products.
    """
    return sum(coefficient * model.value(variable) for variable, coefficient in terms)


def set_row(model: Model, constraint: Constraint, terms: Terms, rhs: float) -> None:
    """
    Set a row's terms and right-hand side.

    Parameters
    ----------
    model
        The model the row belongs to.
    constraint
        The row, empty.
    terms
        Each variable with its coefficient.
    rhs
        The right-hand side.
    """
    model.set_rhs(constraint, rhs)

    for variable, coefficient in terms:
        model.set_coefficient(constraint, variable, coefficient)
