# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
HiGHS adapter of the bunker solver interface.

``create_model()`` in ``navigate.simulation.bunker.solver_backend`` builds it.
"""

from __future__ import annotations

import logging
import re
import shutil
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import highspy
import numpy as np
from highspy import (
    HighsModelStatus,
    HighsStatus,
    IisStatus,
    IisStrategy,
)

from navigate.core.enum_ import SolveStatusID
from navigate.simulation.bunker._solver import (
    Constraint,
    Variable,
    calculate_cost_scale,
)

if TYPE_CHECKING:
    from navigate.core.general_nodes.bunker_options import BunkerOptions
    from navigate.simulation.bunker._solver import Sense
    from navigate.util.types_ import FloatArray, IntArray

logger = logging.getLogger(__name__)


class _Strategy(NamedTuple):
    """The options of HiGHS that differ between two runs, as one run takes them."""

    solver: str
    presolve: str
    run_crossover: str


# interior point needs no basis, so it runs on a model that grew; dual simplex
# starts from the basis of the last solve, in few pivots. Dual simplex is also the
# run before an IIS. The interior point is IPX, which runs on one thread: "ipm"
# leaves HiGHS the choice of its multithreaded HiPO in a build that has it.
_INTERIOR_POINT = _Strategy(solver="ipx", presolve="on", run_crossover="on")
_DUAL_SIMPLEX = _Strategy(solver="simplex", presolve="off", run_crossover="off")

# the IIS and the simplex run before it can take minutes on a large model and only
# delay the error message; a minute is long enough for the models that finish
_IIS_SECONDS = 60.0


class _Highs(highspy.Highs):
    """HiGHS with its change of many row bounds declared."""

    # highspy has the method, and the stubs of the pinned 1.15.1 leave it out
    if TYPE_CHECKING:

        def changeRowsBounds(
            self,
            num_rows: int,
            rows: IntArray,
            lower_bounds: FloatArray,
            upper_bounds: FloatArray,
        ) -> HighsStatus: ...


class HighsModel:
    """
    A linear program solved by HiGHS.

    Parameters
    ----------
    name
        Unused; highspy has no call to name the model.
    options
        Settings of the bunker algorithm; the method is chosen per solve, and the
        solver method is not read.
    """

    def __init__(self, name: str, options: BunkerOptions) -> None:
        tolerance = options.solution_tolerance

        self._highs: _Highs = _Highs()
        self._highs.setOptionValue("output_flag", False)
        self._highs.setOptionValue("threads", options.threads)
        self._highs.setOptionValue("primal_feasibility_tolerance", tolerance)
        self._highs.setOptionValue("dual_feasibility_tolerance", tolerance)

        # an IIS found from the LP itself and reduced to an irreducible set; the
        # default light strategy returns no rows at all
        iis_strategy = (
            IisStrategy.kIisStrategyFromLp.value
            | IisStrategy.kIisStrategyIrreducible.value
        )
        self._highs.setOptionValue("iis_strategy", iis_strategy)

        self._highs.setOptionValue("iis_time_limit", _IIS_SECONDS)

        self._row_senses: list[Sense] = []
        self._row_rhs: list[float] = []

        # the names of the columns and rows, passed to HiGHS only where it reads
        # them, into an IIS or a file: HiGHS copies the names it holds in every run
        self._column_names: list[str] = []
        self._row_names: list[str] = []

        # the last-written coefficients of each row, to skip redundant changeCoeff
        # calls
        self._row_coefficients: list[dict[Variable, float]] = []

        # status of the last solve, and the values and duals of the last that ended
        # optimal; HiGHS resets its own on every change of the model, such as the
        # restore of the costs after a run
        self._status: HighsModelStatus = HighsModelStatus.kNotset
        self._values: FloatArray
        self._duals: FloatArray

        # the basis of the last solve that ended optimal, which a warm run starts
        # from; the basis HiGHS holds is that of its last run, which may not have
        # ended optimal or may be the run before an IIS
        self._basis: highspy.HighsBasis | None = None

        # the IIS of the last compute_iis, None where HiGHS vouched for none
        self._iis_model: highspy.HighsModel | None = None

        # whether rows or columns were added since the last solve; removing only
        # changes bounds and so does not count as growth
        self._model_grew: bool = True

        # deferred row-bound and cost changes, applied when the model is next solved
        self._pending_row_bounds: dict[Constraint, tuple[float, float]] = {}
        self._pending_cost: dict[Variable, float] = {}

    def add_variable(self, name: str, *, free: bool = False) -> Variable:
        """Add a continuous variable with a zero cost, non-negative unless free."""
        variable = Variable(len(self._column_names))
        lower_bound = -highspy.kHighsInf if free else 0.0

        self._highs.addVar(lower_bound, highspy.kHighsInf)
        self._model_grew = True

        self._column_names.append(name)

        return variable

    def add_constraint(self, sense: Sense, name: str) -> Constraint:
        """Add an empty constraint, ``0 <sense> 0``."""
        constraint = Constraint(len(self._row_names))
        lower_bound, upper_bound = _row_bounds(sense, 0.0)

        self._highs.addRow(lower_bound, upper_bound, 0, [], [])
        self._model_grew = True

        self._row_senses.append(sense)
        self._row_rhs.append(0.0)
        self._row_names.append(name)
        self._row_coefficients.append({})

        return constraint

    def set_coefficient(
        self, constraint: Constraint, variable: Variable, value: float
    ) -> None:
        """Set the coefficient of a variable in a constraint."""
        coefficients = self._row_coefficients[constraint]
        if coefficients.get(variable) == value:
            return

        coefficients[variable] = value
        self._highs.changeCoeff(constraint, variable, value)

    def set_rhs(self, constraint: Constraint, value: float) -> None:
        """Set the right-hand side of a constraint."""
        sense = self._row_senses[constraint]

        self._row_rhs[constraint] = value
        self._pending_row_bounds[constraint] = _row_bounds(sense, value)

    def set_cost(self, variable: Variable, value: float) -> None:
        """Set the objective coefficient of a variable."""
        self._pending_cost[variable] = value

    def remove_variable(self, variable: Variable) -> None:
        """
        Remove a variable from the linear program.

        The column stays in place, fixed to zero at zero cost, with its
        coefficients. It is named after its index, so a variable added later may
        take its name.
        """
        self._highs.changeColBounds(variable, 0.0, 0.0)
        self._highs.changeColCost(variable, 0.0)
        self._column_names[variable] = f"removed_{variable}"

        self._pending_cost.pop(variable, None)

    def remove_constraint(self, constraint: Constraint) -> None:
        """
        Remove a constraint from the linear program.

        The row stays in place with infinite bounds, so it always holds and its dual
        is zero. It is named after its index, so a constraint added later may take
        its name.
        """
        self._highs.changeRowBounds(constraint, -highspy.kHighsInf, highspy.kHighsInf)
        self._row_names[constraint] = f"removed_{constraint}"
        self._pending_row_bounds.pop(constraint, None)

    def solve(self) -> None:
        """
        Solve the linear program in one run of HiGHS, on the costs scaled.

        The costs are scaled by ``calculate_cost_scale`` for the run and set back
        after it, once its status and solution are read.
        """
        self._flush_pending()

        costs = self._read_costs()
        scale = calculate_cost_scale(costs)
        columns = np.flatnonzero(costs).astype(np.int32)

        self._highs.changeColsCost(columns.size, columns, scale * costs[columns])

        try:
            self._run()
            self._read_solution(scale)
        finally:
            self._highs.changeColsCost(columns.size, columns, costs[columns])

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
        return self._row_rhs[constraint]

    def compute_iis(self) -> list[str]:
        """
        Return the names of the constraints in an irreducible infeasible subset.

        The list is empty where HiGHS finds none, or finds an IIS it does not vouch
        for: a status other than ok, an invalid IIS, or a row not known to be in
        conflict, as after a time-out or on a badly scaled model.
        """
        self._iis_model = None

        # the IIS takes its names where HiGHS returns it, not where it is written
        self._pass_names()

        # after an interior point run HiGHS only narrows the IIS down to candidate
        # rows, a simplex run lets it prove the irreducible set
        self._set_strategy(_DUAL_SIMPLEX)
        self._highs.setOptionValue("time_limit", _IIS_SECONDS)
        self._highs.run()
        self._highs.setOptionValue("time_limit", highspy.kHighsInf)

        try:
            status, iis = self._highs.getIis()
        except Exception:
            return []

        if status != HighsStatus.kOk or not iis.valid_:
            return []

        rows = list(iis.row_index_)
        if any(iis.row_status_[row] != IisStatus.kIisStatusInConflict for row in rows):
            return []

        # a simplex re-run that ends optimal leaves a valid IIS with nothing in it
        if rows or iis.col_index_:
            self._iis_model = iis.model_

        return [self._row_names[row] for row in sorted(rows)]

    def write(self, path: Path) -> None:
        """
        Write the model to a file, in the format its extension names.

        A file HiGHS cannot write is logged as a warning.
        """
        self._pass_names()
        status = self._highs.writeModel(str(path))
        _warn_if_unwritten(status, path)

    def write_iis(self, path: Path) -> None:
        """
        Write the IIS of the last ``compute_iis`` to a file, in LP format.

        Nothing is written where HiGHS vouched for no IIS, or for an empty one.
        HiGHS writes LP format only to a path with the ``.lp`` extension, so the IIS
        is written to one in a temporary directory and moved to the path. A file
        HiGHS or the file system cannot write is logged as a warning.
        """
        if self._iis_model is None:
            return

        iis_highs = highspy.Highs()
        iis_highs.setOptionValue("output_flag", False)
        iis_highs.passModel(self._iis_model)

        # a failing file system counts as a failed write, so the infeasibility
        # error still follows
        try:
            with tempfile.TemporaryDirectory() as directory:
                lp_path = Path(directory) / "iis.lp"
                status = iis_highs.writeModel(str(lp_path))
                if status != HighsStatus.kError:
                    shutil.move(lp_path, path)
        except OSError:
            status = HighsStatus.kError

        _warn_if_unwritten(status, path)

    def _run(self) -> None:
        """
        Run HiGHS on the linear program.

        When rows or columns were added since the last solve, or no solve has ended
        optimal yet, the run is interior point with crossover. When only data
        changed, it is dual simplex from the basis of the last optimal solve, which
        needs few pivots, and interior point after it where it ends non-optimal.
        """
        if self._model_grew or self._basis is None:
            self._set_strategy(_INTERIOR_POINT)
            self._highs.run()
            self._model_grew = False
        else:
            self._set_strategy(_DUAL_SIMPLEX)
            self._highs.setBasis(self._basis)
            self._highs.run()

            if self._highs.getModelStatus() != HighsModelStatus.kOptimal:
                self._set_strategy(_INTERIOR_POINT)
                self._highs.run()

    def _read_solution(self, scale: float) -> None:
        """
        Read the status of the run and, where it ended optimal, its solution.

        Parameters
        ----------
        scale
            The factor the run's costs were scaled by, which its duals are divided
            by.
        """
        self._status = self._highs.getModelStatus()

        if self._status != HighsModelStatus.kOptimal:
            return

        solution = self._highs.getSolution()

        self._values = np.array(solution.col_value)
        self._duals = np.array(solution.row_dual) / scale
        self._basis = self._highs.getBasis()

    def _read_costs(self) -> FloatArray:
        """Return the cost of every column as HiGHS holds it."""
        column_count = self._highs.getNumCol()
        columns = np.arange(column_count, dtype=np.int32)

        _, _, costs, _, _, _ = self._highs.getCols(column_count, columns)

        return costs

    def _pass_names(self) -> None:
        """Pass HiGHS the column and row names, which an IIS and a file take from it."""
        highs = self._highs

        for column, name in enumerate(self._column_names):
            highs.passColName(column, _lp_name(name))

        for row, name in enumerate(self._row_names):
            highs.passRowName(row, _lp_name(name))

    def _flush_pending(self) -> None:
        """Apply the deferred row-bound and cost changes."""
        if self._pending_row_bounds:
            pending = self._pending_row_bounds
            count = len(pending)
            indices = np.array(list(pending), dtype=np.int32)
            bounds = np.array(list(pending.values()), dtype=np.float64)
            lower_bounds = bounds[:, 0]
            upper_bounds = bounds[:, 1]
            self._highs.changeRowsBounds(count, indices, lower_bounds, upper_bounds)
            pending.clear()

        if self._pending_cost:
            pending = self._pending_cost
            count = len(pending)
            indices = np.array(list(pending), dtype=np.int32)
            costs = np.array(list(pending.values()), dtype=np.float64)
            self._highs.changeColsCost(count, indices, costs)
            pending.clear()

    def _set_strategy(self, strategy: _Strategy) -> None:
        """Set every option of a strategy, so that the next run inherits none."""
        highs = self._highs

        highs.setOptionValue("solver", strategy.solver)
        highs.setOptionValue("presolve", strategy.presolve)
        highs.setOptionValue("run_crossover", strategy.run_crossover)


def _solve_status(status: HighsModelStatus) -> SolveStatusID:
    """Return the solve status a HiGHS model status stands for."""
    if status == HighsModelStatus.kOptimal:
        return SolveStatusID.OPTIMAL

    if status == HighsModelStatus.kInfeasible:
        return SolveStatusID.INFEASIBLE

    if status == HighsModelStatus.kUnbounded:
        return SolveStatusID.UNBOUNDED

    if status == HighsModelStatus.kUnboundedOrInfeasible:
        return SolveStatusID.INFEASIBLE_OR_UNBOUNDED

    # every other status, such as a reached limit or a solver error
    return SolveStatusID.OTHER


def _lp_name(name: str) -> str:
    """
    Return a name with each character an LP file cannot hold replaced by an underscore.

    The HiGHS LP writer drops every row name once one holds another character, or
    two rows share a name, and every column name likewise. The characters are those
    of ``kLegalLpFileColRowNameChar`` in HiGHS, without its two curly quotes.
    """
    return re.sub(r'[^A-Za-z0-9.!"#$%&(),;?@_{}~]', "_", name)


def _warn_if_unwritten(status: HighsStatus, path: Path) -> None:
    """Log a warning naming a file that HiGHS returned an error for writing."""
    if status == HighsStatus.kError:
        logger.warning("HiGHS could not write %s.", path)


def _row_bounds(sense: Sense, rhs: float) -> tuple[float, float]:
    """
    Return the row bounds of a constraint with a sense and right-hand side.

    Parameters
    ----------
    sense
        One of "==", "<=", ">=".
    rhs
        Right-hand side.

    Returns
    -------
    tuple[float, float]
        Lower and upper bound of the row.
    """
    if sense == "==":
        return rhs, rhs

    if sense == "<=":
        return -highspy.kHighsInf, rhs

    return rhs, highspy.kHighsInf
