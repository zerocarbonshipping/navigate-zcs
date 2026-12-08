# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Gurobi adapter of the bunker solver interface, and the Gurobi licence check.

``select_backend()`` and ``create_model()`` in
``navigate.simulation.bunker.solver_backend`` use them. gurobipy is optional and
untyped (mypy.ini skips it), so its objects are ``Any`` here.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, Any

import numpy as np

from navigate.core.enum_ import SolveStatusID
from navigate.simulation.bunker._solver import (
    Constraint,
    Variable,
    calculate_cost_scale,
)

if TYPE_CHECKING:
    from pathlib import Path

    from navigate.core.general_nodes.bunker_options import BunkerOptions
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


def is_gurobi_licensed() -> bool:
    """
    Return whether gurobipy is installed and licensed.

    gurobipy installs without a licence, and starting an environment is the only
    reliable check.

    Returns
    -------
    bool
        True if a Gurobi environment starts.
    """
    if not _IS_INSTALLED:
        return False

    try:
        env = _start_environment()
        env.dispose()
    except Exception:
        return False

    return True


def _start_environment() -> Any:
    """Return a started Gurobi environment that prints nothing, not even the banner."""
    env = grb.Env(empty=True)
    env.setParam("OutputFlag", 0)
    env.start()
    return env


class GurobiModel:
    """
    A linear program solved by Gurobi.

    Parameters
    ----------
    name
        Name of the model.
    options
        Settings of the bunker algorithm.
    """

    def __init__(self, name: str, options: BunkerOptions) -> None:
        self._env: Any = _start_environment()

        self._model: Any = grb.Model(name, env=self._env)
        params = self._model.Params
        params.Method = options.solver_method.value
        params.Threads = options.threads
        params.FeasibilityTol = options.solution_tolerance
        params.OptimalityTol = options.solution_tolerance

        # the gurobipy columns and rows, indexed by handle, and whether each is
        # still in the model
        self._columns: list[Any] = []
        self._rows: list[Any] = []
        self._column_is_live: list[bool] = []
        self._row_is_live: list[bool] = []

        # status of the last solve, and the values and duals of the last that ended
        # optimal, indexed by handle; Gurobi discards its own on every change of the
        # model, such as the restore of the costs after a run
        self._status: int = grb.GRB.LOADED
        self._values: FloatArray
        self._duals: FloatArray

    def add_variable(self, name: str, *, free: bool = False) -> Variable:
        """Add a continuous variable with a zero cost, non-negative unless free."""
        variable = Variable(len(self._columns))
        lower = -grb.GRB.INFINITY if free else 0.0
        column = self._model.addVar(lb=lower, vtype=grb.GRB.CONTINUOUS, name=name)

        self._columns.append(column)
        self._column_is_live.append(True)

        return variable

    def add_constraint(self, sense: Sense, name: str) -> Constraint:
        """Add an empty constraint, ``0 <sense> 0``."""
        constraint = Constraint(len(self._rows))
        row = self._model.addLConstr(grb.LinExpr(), _SENSES[sense], 0.0, name=name)

        self._rows.append(row)
        self._row_is_live.append(True)

        return constraint

    def set_coefficient(
        self, constraint: Constraint, variable: Variable, value: float
    ) -> None:
        """Set the coefficient of a variable in a constraint."""
        row = self._rows[constraint]
        column = self._columns[variable]
        self._model.chgCoeff(row, column, value)

    def set_rhs(self, constraint: Constraint, value: float) -> None:
        """Set the right-hand side of a constraint."""
        self._rows[constraint].RHS = value

    def set_cost(self, variable: Variable, value: float) -> None:
        """Set the objective coefficient of a variable."""
        self._columns[variable].Obj = value

    def remove_variable(self, variable: Variable) -> None:
        """Remove a variable from the linear program."""
        self._model.remove(self._columns[variable])
        self._column_is_live[variable] = False

    def remove_constraint(self, constraint: Constraint) -> None:
        """Remove a constraint from the linear program; its dual reads as zero."""
        self._model.remove(self._rows[constraint])
        self._row_is_live[constraint] = False

    def solve(self) -> None:
        """
        Solve the linear program in one run of Gurobi, on the costs scaled.

        The costs are scaled by ``calculate_cost_scale`` for the run and set back
        after it, once its status and solution are read, and the model is updated,
        so that a file written of it holds the costs as set. Gurobi starts the run
        from the basis of the last.
        """
        model = self._model
        model.update()

        columns = model.getVars()
        costs = np.array(model.getAttr("Obj", columns))
        scale = calculate_cost_scale(costs)

        model.setAttr("Obj", columns, (scale * costs).tolist())

        try:
            self._run()
            self._read_solution(scale, columns)
        finally:
            model.setAttr("Obj", columns, costs.tolist())
            model.update()

    @property
    def status(self) -> SolveStatusID:
        """Status of the last solve."""
        return _solve_status(self._status)

    def value(self, variable: Variable) -> float:
        """Return the value of a variable at the last solution; zero if removed."""
        value: float = self._values[variable]
        return value

    def dual(self, constraint: Constraint) -> float:
        """Return the dual value of a constraint at the last solution."""
        dual: float = self._duals[constraint]
        return dual

    def rhs(self, constraint: Constraint) -> float:
        """Return the right-hand side of a constraint."""
        rhs: float = self._rows[constraint].RHS
        return rhs

    def compute_iis(self) -> list[str]:
        """Return the names of the constraints in an irreducible infeasible subset."""
        self._model.computeIIS()
        rows = self._model.getConstrs()
        return [row.ConstrName for row in rows if row.IISConstr]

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
        Run Gurobi on the linear program.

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

    def _read_solution(self, scale: float, columns: list[Any]) -> None:
        """
        Read the status of the run and, where it ended optimal, its solution.

        Parameters
        ----------
        scale
            The factor the run's costs were scaled by, which its duals are divided
            by.
        columns
            The columns of the model, in the model's order.
        """
        model = self._model
        self._status = model.Status

        if self._status != grb.GRB.OPTIMAL:
            return

        values = model.getAttr("X", columns)
        duals = model.getAttr("Pi", model.getConstrs())

        self._values = _by_handle(values, self._column_is_live)
        self._duals = _by_handle(duals, self._row_is_live) / scale

    def __del__(self) -> None:
        with contextlib.suppress(Exception):
            self._model.dispose()
        with contextlib.suppress(Exception):
            self._env.dispose()


def _by_handle(values: list[float], is_live: list[bool]) -> FloatArray:
    """
    Return the values of a model's columns or rows as a vector indexed by handle.

    Parameters
    ----------
    values
        Value of each column or row in the model, in the model's order.
    is_live
        Whether each handle's column or row is still in the model.

    Returns
    -------
    FloatArray
        One value per handle, zero at that of a removed column or row.
    """
    by_handle = np.zeros(len(is_live))
    by_handle[np.flatnonzero(is_live)] = values
    return by_handle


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
