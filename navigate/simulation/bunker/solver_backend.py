# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Choose the solver backend and set it up for the bunker."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from navigate.core.enum_ import SolverBackendID
from navigate.simulation.bunker._solver_gurobi import GurobiSolver, find_gurobi_license
from navigate.simulation.bunker._solver_highs import HighsSolver

if TYPE_CHECKING:
    from navigate.core.general_nodes.bunker_options import BunkerOptions
    from navigate.simulation.bunker._solver import Solver
    from navigate.simulation.bunker._solver_gurobi import GurobiLicense

logger = logging.getLogger(__name__)


def select_backend(preference: SolverBackendID) -> SolverBackendID:
    """
    Resolve a backend preference to Gurobi or HiGHS.

    AUTOMATIC takes Gurobi only where its license is full, as a size-limited one
    stops a run at an LP above its limit. GUROBI takes Gurobi with any license, and
    HiGHS without one.

    Parameters
    ----------
    preference
        AUTOMATIC, GUROBI or HIGHS.

    Returns
    -------
    SolverBackendID
        GUROBI or HIGHS.
    """
    if preference == SolverBackendID.HIGHS:
        logger.info("HiGHS solver backend selected by user preference.")
        return SolverBackendID.HIGHS

    gurobi_license = find_gurobi_license()

    if preference == SolverBackendID.GUROBI:
        return _select_preferred_gurobi(gurobi_license)

    if gurobi_license == "full":
        logger.info("Gurobi license verified -- using Gurobi solver backend.")
        return SolverBackendID.GUROBI

    if gurobi_license == "size-limited":
        logger.info(
            "Gurobi license is size-limited -- using HiGHS solver backend; select "
            "GUROBI to use Gurobi for LPs within its limit."
        )
    else:
        logger.info("Gurobi not available -- using HiGHS solver backend.")

    return SolverBackendID.HIGHS


def _select_preferred_gurobi(gurobi_license: GurobiLicense | None) -> SolverBackendID:
    """Resolve a preference for Gurobi to Gurobi with any license, or HiGHS."""
    if gurobi_license is None:
        logger.warning(
            "Gurobi preferred but not available -- falling back to HiGHS solver "
            "backend."
        )
        return SolverBackendID.HIGHS

    if gurobi_license == "size-limited":
        logger.info(
            "Gurobi solver backend selected by user preference, with a size-limited "
            "license: an LP above its limit stops the run."
        )
    else:
        logger.info("Gurobi solver backend selected by user preference.")

    return SolverBackendID.GUROBI


def create_solver(backend: SolverBackendID, options: BunkerOptions) -> Solver:
    """
    Set up a solver backend with the solver options, to create linear programs on.

    Parameters
    ----------
    backend
        GUROBI or HIGHS, as ``select_backend()`` returns it.
    options
        Settings of the bunker algorithm.

    Returns
    -------
    Solver
        The solver.
    """
    if backend == SolverBackendID.GUROBI:
        return GurobiSolver(options)

    return HighsSolver(options)
