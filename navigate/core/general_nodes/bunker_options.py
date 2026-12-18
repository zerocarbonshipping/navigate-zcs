# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Define the BunkerOptions general node, the settings of the bunkering LP."""

from __future__ import annotations

from navigate.core import (
    SECTION_DEFINE,
    assign_id,
    assign_integer,
    assign_value,
    deck_attribute,
)
from navigate.core.enum_ import NodeTypeID, SolverBackendID, SolverMethodID
from navigate.core.general_nodes.general_node import GeneralNode
from navigate.exceptions import UnassignedAttributeError


class BunkerOptions(GeneralNode):
    """Hold the settings of the bunkering LP and of its solver."""

    type = NodeTypeID.BUNKER_OPTIONS

    def __init__(self) -> None:
        super().__init__()

        # external variables -----------------------------------------------------------
        self.solver: SolverBackendID = SolverBackendID.AUTOMATIC
        self.solver_method: SolverMethodID = SolverMethodID.DETERMINISTIC
        self.solution_tolerance: float = 1e-6
        self.threads: int = 0
        self.annual_anticipation: int | None = None
        self.anticipation_period: int | None = None

    # external methods (DSL attributes) ------------------------------------------------
    @deck_attribute(SECTION_DEFINE)
    def set_solver(self, value: str) -> None:
        """Set the solver backend."""
        self.solver = assign_id(value, SolverBackendID)

    @deck_attribute(SECTION_DEFINE)
    def set_solver_method(self, value: str) -> None:
        """Set the LP solver method."""
        self.solver_method = assign_id(value, SolverMethodID)

    @deck_attribute(SECTION_DEFINE)
    def set_solution_tolerance(self, value: float) -> None:
        """Set the solution tolerance."""
        self.solution_tolerance = assign_value(
            value, lower=0.0, inclusive_lower=False, allow_expression=False
        )

    @deck_attribute(SECTION_DEFINE)
    def set_threads(self, value: float) -> None:
        """Set the number of threads of the LP solver."""
        self.threads = assign_integer(value, lower=0)

    @deck_attribute(SECTION_DEFINE)
    def set_annual_anticipation(self, value: float) -> None:
        """Set the years of annual anticipation."""
        self.annual_anticipation = assign_integer(value, lower=1)

    @deck_attribute(SECTION_DEFINE)
    def set_anticipation_period(self, value: float) -> None:
        """Set the length of the anticipation periods."""
        self.anticipation_period = assign_integer(value, lower=1)

    # internal methods -----------------------------------------------------------------
    def check_requirements(self) -> None:
        # the periods start where the annual years end, and the annual years alone
        # would end the look-ahead there
        if self.annual_anticipation is None and self.anticipation_period is not None:
            raise UnassignedAttributeError(str(self), "AnnualAnticipation")

        if self.anticipation_period is None and self.annual_anticipation is not None:
            raise UnassignedAttributeError(str(self), "AnticipationPeriod")
