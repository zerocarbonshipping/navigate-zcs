# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Gurobi adapter of the bunker solver interface, and the Gurobi license check.

``select_backend()`` and ``create_solver()`` in
``navigate.simulation.bunker.solver_backend`` use them. gurobipy is optional and
untyped (mypy.ini skips it), so its objects are ``Any`` here.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, Any, Literal

import numpy as np

from navigate.core.enum_ import SolveStatusID
from navigate.simulation.bunker._solver import (
    Constraint,
    ModelSize,
    Variable,
    calculate_cost_scale,
    format_file_name,
)

if TYPE_CHECKING:
    from pathlib import Path

    from navigate.core.general_nodes.bunker_options import BunkerOptions
    from navigate.simulation.bunker._build import ElementName
    from navigate.simulation.bunker._solver import Sense
    from navigate.util.types_ import FloatArray

try:
    import gurobipy as grb
except Exception:
    _IS_INSTALLED = False
else:
    _IS_INSTALLED = True

# GRB.EQUAL, GRB.LESS_EQUAL and GRB.GREATER_EQUAL, readable without gurobipy
_SENSES: dict[Sense, str] = {"==": "=", "<=": "<", ">=": ">"}

# a license for every model Gurobi can hold, or one for models of at most 2,000
# rows and 2,000 columns, such as the one pip installs with gurobipy
type GurobiLicense = Literal["full", "size-limited"]


def find_gurobi_license() -> GurobiLicense | None:
    """
    Return the Gurobi license available, or None where gurobipy has none.

    Starting an environment is the only reliable check for a license, and solving
    a model of 2,001 columns the only one for a size limit.

    Returns
    -------
    GurobiLicense | None
        The license, or None where gurobipy is not installed, no environment
        starts, or Gurobi fails on the model for another reason than its size.
    """
    if not _IS_INSTALLED:
        return None

    try:
        env = _start_environment()
    except Exception:
        return None

    try:
        return "size-limited" if _is_size_limited(env) else "full"
    except grb.GurobiError:
        return None
    finally:
        env.dispose()


def _is_size_limited(env: Any) -> bool:
    """Check whether the license of a started environment refuses 2,001 columns."""
    model = grb.Model(env=env)

    try:
        model.addVars(2001)
        model.optimize()
    except grb.GurobiError as error:
        if error.errno != grb.GRB.Error.SIZE_LIMIT_EXCEEDED:
            raise
        return True
    finally:
        model.dispose()

    return False


def _start_environment() -> Any:
    """Return a started Gurobi environment that prints nothing, not even the banner."""
    env = grb.Env(empty=True)
    env.setParam("OutputFlag", 0)
    env.start()
    return env


class GurobiSolver:
    """
    Gurobi, set up with the settings of the bunker, in an environment of its own.

    The environment is started once, as a start checks the license, and every model
    is created in it. Gurobi gives each model a copy of the environment, so a model
    keeps working where the solver, and with it the environment, is disposed first.

    Parameters
    ----------
    options
        Settings of the bunker algorithm.
    """

    def __init__(self, options: BunkerOptions) -> None:
        self._options: BunkerOptions = options
        self._env: Any = _start_environment()

    def create_model(self, name: str) -> GurobiModel:
        """Create an empty linear program."""
        return GurobiModel(name, self._options, self._env)

    def __del__(self) -> None:
        with contextlib.suppress(Exception):
            self._env.dispose()


class GurobiModel:
    """
    A linear program solved by Gurobi.

    A ranged row ``rhs <= a x <= rhs + width`` is the equality ``a x - r = rhs`` with
    a column r of its own between zero and the width, at no cost: setting the
    right-hand side moves both ends, and the row's dual is Gurobi's. The range
    columns are the adapter's alone, outside the columns the bunker adds, and count
    towards a size-limited license.

    Gurobi reuses the basis its last solve ended at after the model changes, unless
    the change leaves it unusable (Warm Start Options, in its reference manual), and
    each column added since enters it nonbasic at zero. Its simplex starts from that
    basis, without presolve; its barrier, which the concurrent methods race against
    the simplex, starts afresh. A solve after columns were added therefore runs
    primal simplex alone, for which that basis is still feasible where nothing but
    columns changed.

    Parameters
    ----------
    name
        Name of the model.
    options
        Settings of the bunker algorithm.
    env
        Started Gurobi environment the model is created in.
    """

    def __init__(self, name: str, options: BunkerOptions, env: Any) -> None:
        self._model: Any = grb.Model(name, env=env)
        self._method: int = options.solver_method.value

        params = self._model.Params
        params.Method = self._method
        params.Threads = options.threads
        params.FeasibilityTol = options.solution_tolerance
        params.OptimalityTol = options.solution_tolerance

        # the gurobipy columns and rows, indexed by handle, and the names of the
        # rows; Gurobi holds each name as a file names it (format_file_name)
        self._columns: list[Any] = []
        self._rows: list[Any] = []
        self._row_names: list[ElementName] = []

        # the range column of each ranged row
        self._range_columns: dict[Constraint, Any] = {}

        # the right-hand sides as last set, indexed by handle; Gurobi holds a set
        # attribute pending until its next update, and reads the old value till then
        self._rhs: list[float] = []

        # the number of columns the last solve held, None before the first
        self._solved_column_count: int | None = None

        # status of the last solve, and the values, duals and row activities of the
        # last that ended optimal, indexed by handle; Gurobi discards its own on every
        # change of the model, such as the restore of the costs after a run
        self._status: int = grb.GRB.LOADED
        self._values: FloatArray
        self._duals: FloatArray
        self._activities: FloatArray

    def add_variable(self, name: ElementName, *, free: bool = False) -> Variable:
        """Add a continuous variable with a zero cost, non-negative unless free."""
        variable = Variable(len(self._columns))
        lower = -grb.GRB.INFINITY if free else 0.0
        column = self._model.addVar(lb=lower, name=format_file_name(name))

        self._columns.append(column)

        return variable

    def add_constraint(self, sense: Sense, name: ElementName) -> Constraint:
        """Add an empty constraint, ``0 <sense> 0``."""
        constraint = Constraint(len(self._rows))
        expression = grb.LinExpr()
        file_name = format_file_name(name)
        row = self._model.addLConstr(expression, _SENSES[sense], 0.0, file_name)

        self._rows.append(row)
        self._row_names.append(name)
        self._rhs.append(0.0)

        return constraint

    def set_coefficient(
        self, constraint: Constraint, variable: Variable, value: float
    ) -> None:
        """Set the coefficient of a variable in a constraint."""
        row = self._rows[constraint]
        column = self._columns[variable]
        self._model.chgCoeff(row, column, value)

    def set_rhs(self, constraint: Constraint, value: float) -> None:
        """Set the right-hand side of a constraint, the lower end of a ranged one."""
        self._rows[constraint].RHS = value
        self._rhs[constraint] = value

    def set_width(self, constraint: Constraint, width: float) -> None:
        """Let an equality constraint hold up to a width above its right-hand side."""
        row = self._rows[constraint]
        name = f"range_{format_file_name(self._row_names[constraint])}"
        column = grb.Column(-1.0, row)

        self._range_columns[constraint] = self._model.addVar(
            ub=width, name=name, column=column
        )

    def set_cost(self, variable: Variable, value: float) -> None:
        """Set the objective coefficient of a variable."""
        self._columns[variable].Obj = value

    def solve(self) -> None:
        """
        Solve the linear program with Gurobi, by the method ``_run`` chooses.

        The model is updated once the costs are set back, so that a file written of
        it holds them as set.
        """
        model = self._model
        model.update()

        columns = self._columns
        costs = np.array(model.getAttr("Obj", columns))
        scale = calculate_cost_scale(costs)

        model.setAttr("Obj", columns, (scale * costs).tolist())

        try:
            self._run()
            self._record_solution(scale)
        finally:
            model.setAttr("Obj", columns, costs.tolist())
            model.update()

        self._solved_column_count = len(columns)

    @property
    def status(self) -> SolveStatusID:
        """Status of the last solve."""
        return _solve_status(self._status)

    def value(self, variable: Variable) -> float:
        """Return the value of a variable at the last solution."""
        value: float = self._values[variable]
        return value

    def dual(self, constraint: Constraint) -> float:
        """Return the dual value of a constraint at the last solution."""
        dual: float = self._duals[constraint]
        return dual

    def activity(self, constraint: Constraint) -> float:
        """Return the value of a constraint's left-hand side at the last solution."""
        activity: float = self._activities[constraint]
        return activity

    def rhs(self, constraint: Constraint) -> float:
        """Return the right-hand side of a constraint as last set, solved or not."""
        return self._rhs[constraint]

    @property
    def size(self) -> ModelSize:
        """
        Numbers of rows, columns and nonzero coefficients the bunker set.

        The range columns Gurobi holds, and their coefficient of -1 each, are left
        out.
        """
        model = self._model
        model.update()

        range_count = model.NumVars - len(self._columns)
        nonzero_count = model.NumNZs - range_count

        return ModelSize(len(self._rows), len(self._columns), nonzero_count)

    def compute_iis(self) -> list[str]:
        """Return the names of the constraints in an irreducible infeasible subset."""
        self._model.computeIIS()
        is_in_iis = self._model.getAttr("IISConstr", self._rows)

        return [
            str(name)
            for name, is_in in zip(self._row_names, is_in_iis, strict=True)
            if is_in
        ]

    def write(self, path: Path) -> None:
        """Write the model to a file, in the format its extension names."""
        self._model.write(str(path))

    def write_iis(self, path: Path) -> None:
        """
        Write the IIS of the last ``compute_iis`` to a file, in LP format.

        Gurobi writes an IIS to a path with the ``.ilp`` extension.
        """
        self._model.write(str(path))

    def _run(self) -> None:
        """
        Run Gurobi on the linear program, by the method the bunker sets.

        Where columns were added since the last solve, the run is by primal simplex
        instead, and the method is set back after it.
        """
        if not self._has_added_columns():
            self._optimize()
            return

        params = self._model.Params
        params.Method = grb.GRB.METHOD_PRIMAL

        try:
            self._optimize()
        finally:
            params.Method = self._method

    def _optimize(self) -> None:
        """
        Optimize the model.

        When presolve finds the model infeasible or unbounded without telling which,
        the run is made once more with dual reductions off, which tells the two
        apart, and dual reductions are switched back on.
        """
        model = self._model
        model.optimize()

        if model.Status == grb.GRB.INF_OR_UNBD:
            params = model.Params
            params.DualReductions = 0

            try:
                model.optimize()
            finally:
                params.DualReductions = 1

    def _has_added_columns(self) -> bool:
        """Check whether columns were added since the last solve."""
        solved_count = self._solved_column_count
        return solved_count is not None and len(self._columns) > solved_count

    def _record_solution(self, scale: float) -> None:
        """
        Record the status of the solve and, where it ended optimal, its solution.

        A row's activity is its right-hand side less Gurobi's slack, which is the
        right-hand side less the row's value for every sense, plus the range column
        of a ranged row: the left-hand side as built.

        Parameters
        ----------
        scale
            The factor the costs were scaled by, which the duals are divided by.
        """
        model = self._model
        self._status = model.Status

        if self._status != grb.GRB.OPTIMAL:
            return

        self._values = np.array(model.getAttr("X", self._columns))
        self._duals = np.array(model.getAttr("Pi", self._rows)) / scale

        slacks = np.array(model.getAttr("Slack", self._rows))
        ranges = self._range_columns

        self._activities = np.array(self._rhs) - slacks
        self._activities[list(ranges)] += model.getAttr("X", list(ranges.values()))

    def __del__(self) -> None:
        with contextlib.suppress(Exception):
            self._model.dispose()


def _solve_status(status: int) -> SolveStatusID:
    """Return the solve status a Gurobi status code stands for."""
    if status == grb.GRB.OPTIMAL:
        return SolveStatusID.OPTIMAL

    if status == grb.GRB.INFEASIBLE:
        return SolveStatusID.INFEASIBLE

    if status == grb.GRB.UNBOUNDED:
        return SolveStatusID.UNBOUNDED

    if status == grb.GRB.INF_OR_UNBD:
        return SolveStatusID.INFEASIBLE_OR_UNBOUNDED

    return SolveStatusID.OTHER
