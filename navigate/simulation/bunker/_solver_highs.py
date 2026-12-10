# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
HiGHS adapter of the bunker solver interface.

``create_solver()`` in ``navigate.simulation.bunker.solver_backend`` builds it.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
from itertools import chain
from pathlib import Path
from typing import TYPE_CHECKING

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
    format_file_name,
)

if TYPE_CHECKING:
    from navigate.core.general_nodes.bunker_options import BunkerOptions
    from navigate.simulation.bunker._build import ElementName
    from navigate.simulation.bunker._solver import Sense
    from navigate.util.types_ import FloatArray, IntArray

logger = logging.getLogger(__name__)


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


class HighsSolver:
    """
    HiGHS, set up with the settings of the bunker.

    Parameters
    ----------
    options
        Settings of the bunker algorithm.
    """

    def __init__(self, options: BunkerOptions) -> None:
        self._options: BunkerOptions = options

    def create_model(self, name: str) -> HighsModel:
        """Create an empty linear program."""
        return HighsModel(name, self._options)


class HighsModel:
    """
    A linear program solved by HiGHS.

    The rows, columns, coefficients, right-hand sides, widths and costs are collected
    until the first solve, which passes them to HiGHS in one call: HiGHS inserts a
    coefficient into its matrix one by one far slower. A row or column added after
    it, or a width or cost set after it, is not in the model HiGHS solves. A ranged
    row is one row to HiGHS, with its two bounds.

    Every solve runs HiGHS's simplex solver. The first is cold, after presolve. The
    solves after it start from the basis of the last solve that ended optimal,
    without presolve, which takes few pivots after a change of coefficients or
    right-hand sides; where such a solve does not end optimal, it is made again
    cold.

    Parameters
    ----------
    name
        Unused; highspy has no call to name the model.
    options
        Settings of the bunker algorithm; the solver method is not read.
    """

    def __init__(self, name: str, options: BunkerOptions) -> None:
        tolerance = options.solution_tolerance

        self._highs: _Highs = _Highs()
        self._highs.setOptionValue("output_flag", False)
        self._highs.setOptionValue("threads", options.threads)
        self._highs.setOptionValue("solver", "simplex")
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

        # the lower bound and the cost of each column, and the sense, right-hand
        # side, width and coefficients of each row: what was collected stays the
        # model's truth, and after the pass a coefficient change goes to HiGHS at once
        # and a right-hand side at the next solve
        self._column_lower: list[float] = []
        self._column_cost: list[float] = []
        self._row_senses: list[Sense] = []
        self._row_rhs: list[float] = []
        self._row_widths: list[float] = []
        self._row_coefficients: list[dict[Variable, float]] = []

        # the names of the columns and rows, passed to HiGHS only where it reads
        # them, into an IIS or a file: HiGHS copies the names it holds in every run
        self._column_names: list[ElementName] = []
        self._row_names: list[ElementName] = []

        # whether HiGHS holds the model, from the first solve it accepts it at
        self._is_passed: bool = False

        # row-bound changes after the first solve, applied at the next
        self._pending_row_bounds: dict[Constraint, tuple[float, float]] = {}

        # status of the last solve, and the values, duals and row activities of the
        # last that ended optimal; HiGHS resets its own on every change of the model,
        # such as the costs set back after a run
        self._status: HighsModelStatus = HighsModelStatus.kNotset
        self._values: FloatArray
        self._duals: FloatArray
        self._activities: FloatArray

        # the basis of the last solve that ended optimal, which a warm run starts
        # from; the basis HiGHS holds is that of its last run, which may not have
        # ended optimal or may be the run before an IIS
        self._basis: highspy.HighsBasis | None = None

        # the IIS of the last compute_iis, None where HiGHS vouched for none
        self._iis_model: highspy.HighsModel | None = None

    def add_variable(self, name: ElementName, *, free: bool = False) -> Variable:
        """Add a continuous variable with a zero cost, non-negative unless free."""
        variable = Variable(len(self._column_names))

        self._column_lower.append(-highspy.kHighsInf if free else 0.0)
        self._column_cost.append(0.0)
        self._column_names.append(name)

        return variable

    def add_constraint(self, sense: Sense, name: ElementName) -> Constraint:
        """Add an empty constraint, ``0 <sense> 0``."""
        constraint = Constraint(len(self._row_names))

        self._row_senses.append(sense)
        self._row_rhs.append(0.0)
        self._row_widths.append(0.0)
        self._row_coefficients.append({})
        self._row_names.append(name)

        return constraint

    def set_coefficient(
        self, constraint: Constraint, variable: Variable, value: float
    ) -> None:
        """Set the coefficient of a variable in a constraint."""
        coefficients = self._row_coefficients[constraint]
        if coefficients.get(variable, 0.0) == value:
            return

        coefficients[variable] = value

        if self._is_passed:
            self._highs.changeCoeff(constraint, variable, value)

    def set_rhs(self, constraint: Constraint, value: float) -> None:
        """Set the right-hand side of a constraint, the lower end of a ranged one."""
        self._row_rhs[constraint] = value

        if self._is_passed:
            sense = self._row_senses[constraint]
            width = self._row_widths[constraint]
            self._pending_row_bounds[constraint] = _row_bounds(sense, value, width)

    def set_width(self, constraint: Constraint, width: float) -> None:
        """Let an equality constraint hold up to a width above its right-hand side."""
        self._row_widths[constraint] = width

    def set_cost(self, variable: Variable, value: float) -> None:
        """Set the objective coefficient of a variable."""
        self._column_cost[variable] = value

    def solve(self) -> None:
        """
        Solve the linear program with HiGHS, by the method ``_run`` chooses.

        HiGHS holds the costs as set between solves, and scaled during each. A
        linear program HiGHS rejects ends in its load error, and one without columns
        is solved here, as HiGHS solves none.
        """
        if self._is_passed:
            self._apply_row_bounds()
        else:
            self._pass_model()

        if not self._is_passed:
            self._status = HighsModelStatus.kLoadError
            return

        # passed all the same, for the IIS and the file of an infeasible one
        if not self._column_names:
            self._record_empty_solution()
            return

        costs = np.array(self._column_cost)
        scale = calculate_cost_scale(costs)

        # a zero cost scales to itself, so only the nonzero costs are changed
        columns = np.flatnonzero(costs).astype(np.int32)

        self._highs.changeColsCost(columns.size, columns, scale * costs[columns])

        try:
            self._run()
            self._record_solution(scale)
        finally:
            self._highs.changeColsCost(columns.size, columns, costs[columns])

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

        # a simplex run lets HiGHS prove the irreducible set
        self._highs.setOptionValue("presolve", "off")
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

        return [str(self._row_names[row]) for row in sorted(rows)]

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
        Run HiGHS on the linear program, cold or from the last optimal basis.

        The run is cold where no solve has ended optimal yet, and where the run from
        the basis does not end optimal: after presolve, from no basis.
        """
        highs = self._highs

        if self._basis is not None:
            highs.setOptionValue("presolve", "off")
            highs.setBasis(self._basis)
            highs.run()

            if highs.getModelStatus() == HighsModelStatus.kOptimal:
                return

            highs.clearSolver()

        highs.setOptionValue("presolve", "on")
        highs.run()

    def _record_solution(self, scale: float) -> None:
        """
        Record the status of the solve and, where it ended optimal, its solution.

        Parameters
        ----------
        scale
            The factor the costs were scaled by, which the duals are divided by.
        """
        self._status = self._highs.getModelStatus()

        if self._status != HighsModelStatus.kOptimal:
            return

        solution = self._highs.getSolution()

        self._values = np.array(solution.col_value)
        self._duals = np.array(solution.row_dual) / scale
        self._activities = np.array(solution.row_value)
        self._basis = self._highs.getBasis()

    def _record_empty_solution(self) -> None:
        """
        Record the solution of a linear program without columns.

        Its one solution sets nothing, and is optimal where every row holds at zero,
        with a zero dual and a zero activity on each.
        """
        rows = zip(self._row_senses, self._row_rhs, self._row_widths, strict=True)

        if all(_holds_at_zero(*row) for row in rows):
            self._status = HighsModelStatus.kOptimal
        else:
            self._status = HighsModelStatus.kInfeasible

        self._values = np.zeros(0)
        self._duals = np.zeros(len(self._row_names))
        self._activities = np.zeros(len(self._row_names))

    def _pass_names(self) -> None:
        """Pass HiGHS the column and row names, which an IIS and a file take from it."""
        highs = self._highs

        for column, name in enumerate(self._column_names):
            highs.passColName(column, format_file_name(name))

        for row, name in enumerate(self._row_names):
            highs.passRowName(row, format_file_name(name))

    def _pass_model(self) -> None:
        """
        Pass HiGHS the linear program collected, in one call.

        HiGHS rejects a linear program with a value outside the range it accepts,
        such as an infinite coefficient, which is logged as a warning.
        """
        column_count = len(self._column_names)
        rows = zip(self._row_senses, self._row_rhs, self._row_widths, strict=True)
        row_bounds = np.array([_row_bounds(*row) for row in rows]).reshape(-1, 2)
        start, index, value = _rowwise_matrix(self._row_coefficients)

        lp = highspy.HighsLp()
        lp.num_col_ = column_count
        lp.num_row_ = len(self._row_names)
        lp.col_cost_ = np.array(self._column_cost)
        lp.col_lower_ = np.array(self._column_lower)
        lp.col_upper_ = np.full(column_count, highspy.kHighsInf)
        lp.row_lower_ = row_bounds[:, 0]
        lp.row_upper_ = row_bounds[:, 1]

        matrix = lp.a_matrix_
        matrix.format_ = highspy.MatrixFormat.kRowwise
        matrix.num_col_ = lp.num_col_
        matrix.num_row_ = lp.num_row_
        matrix.start_ = start
        matrix.index_ = index
        matrix.value_ = value
        lp.a_matrix_ = matrix

        status = self._highs.passModel(lp)
        self._is_passed = status != HighsStatus.kError

        if not self._is_passed:
            logger.warning(
                "HiGHS rejected the bunkering LP: a coefficient, bound or cost lies "
                "outside the range it accepts."
            )

    def _apply_row_bounds(self) -> None:
        """Pass HiGHS the right-hand sides set since the last solve."""
        if not self._pending_row_bounds:
            return

        pending = self._pending_row_bounds
        count = len(pending)
        indices = np.array(list(pending), dtype=np.int32)
        bounds = np.array(list(pending.values()), dtype=np.float64)
        lower_bounds = bounds[:, 0]
        upper_bounds = bounds[:, 1]
        self._highs.changeRowsBounds(count, indices, lower_bounds, upper_bounds)
        pending.clear()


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


def _rowwise_matrix(
    rows: list[dict[Variable, float]],
) -> tuple[IntArray, IntArray, FloatArray]:
    """
    Return the nonzero coefficients of the rows as a row-wise sparse matrix.

    Parameters
    ----------
    rows
        Coefficient of each variable in each row.

    Returns
    -------
    tuple[IntArray, IntArray, FloatArray]
        The start of each row's entries and the end of the last, then the column
        and the value of each entry.
    """
    sizes = np.fromiter(map(len, rows), np.int64, count=len(rows))
    size = int(sizes.sum())

    index = np.fromiter(chain.from_iterable(rows), np.int32, count=size)
    values = (row.values() for row in rows)
    value = np.fromiter(chain.from_iterable(values), np.float64, count=size)

    # a coefficient set back to zero is no entry
    is_entry = value != 0.0
    entry_rows = np.repeat(np.arange(len(rows)), sizes)[is_entry]
    start = np.zeros(len(rows) + 1, dtype=np.int32)
    np.cumsum(np.bincount(entry_rows, minlength=len(rows)), out=start[1:])

    return start, index[is_entry], value[is_entry]


def _warn_if_unwritten(status: HighsStatus, path: Path) -> None:
    """Log a warning naming a file that HiGHS returned an error for writing."""
    if status == HighsStatus.kError:
        logger.warning("HiGHS could not write %s.", path)


def _holds_at_zero(sense: Sense, rhs: float, width: float) -> bool:
    """Check whether a constraint with a sense, rhs and width holds at zero."""
    lower, upper = _row_bounds(sense, rhs, width)
    return lower <= 0.0 <= upper


def _row_bounds(sense: Sense, rhs: float, width: float) -> tuple[float, float]:
    """
    Return the row bounds of a constraint with a sense, right-hand side and width.

    Parameters
    ----------
    sense
        One of "==", "<=", ">=".
    rhs
        Right-hand side.
    width
        Width of the range above the right-hand side, zero except on a ranged equality.

    Returns
    -------
    tuple[float, float]
        Lower and upper bound of the row.
    """
    if sense == "==":
        return rhs, rhs + width

    if sense == "<=":
        return -highspy.kHighsInf, rhs

    return rhs, highspy.kHighsInf
