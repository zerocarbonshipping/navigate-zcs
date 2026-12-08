# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Solve the bunkering LP and act on a solve that did not end optimal."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import SolveStatusID, TimingID
from navigate.exceptions import InfeasibleLPError, LPSolveError
from navigate.util import timed

if TYPE_CHECKING:
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


@timed(TimingID.LP_SOLVE)
def solve_lp(alg: BunkerAlgorithm) -> SolveStatusID:
    """
    Solve the LP of the algorithm.

    Parameters
    ----------
    alg
        The algorithm instance.

    Returns
    -------
    SolveStatusID
        Status of the solve.
    """
    alg.model.solve()
    return alg.model.status


def check_solve_status(alg: BunkerAlgorithm, status: SolveStatusID) -> None:
    """
    Check that a solve of the LP ended optimal.

    An infeasible model raises after its IIS is computed and the model and its
    limiting constraints are written as LP files to the algorithm's
    infeasible_lp_file and beside it. Every other status but optimal raises with
    the reason the solve ended. The message names the scope and the date of the
    time-step; a constraint of the IIS ends with the date of its own year.

    Parameters
    ----------
    alg
        The algorithm instance.
    status
        Status of the solve.

    Raises
    ------
    InfeasibleLPError
        If the model is infeasible.
    LPSolveError
        If the solve ended without an optimal solution for another reason.
    """
    if status == SolveStatusID.OPTIMAL:
        return

    # the step's own year leads the blocks
    bunkering = f"{alg.scope.name.lower()} bunkering at {alg.blocks[0].date}"

    if status == SolveStatusID.INFEASIBLE:
        iis = alg.model.compute_iis()

        alg.model.write_iis(alg.infeasible_lp_file.with_suffix(".ilp"))
        alg.model.write(alg.infeasible_lp_file)

        message = f"Optimal bunkering was infeasible for {bunkering}"

        if iis:
            raise InfeasibleLPError(
                f"{message} due to the IIS limiting constraint: {', '.join(iis)}."
            )

        raise InfeasibleLPError(
            f"{message}; the solver could not identify the limiting constraints."
        )

    reason = {
        SolveStatusID.UNBOUNDED: "the LP is unbounded",
        SolveStatusID.INFEASIBLE_OR_UNBOUNDED: "the LP is infeasible or unbounded",
        SolveStatusID.OTHER: "the solver stopped without an optimal solution",
    }[status]

    raise LPSolveError(f"Optimal bunkering failed for {bunkering}: {reason}.")
