# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Navigate's exception hierarchy, raised across the package and caught by the CLI."""

from __future__ import annotations


class NavigateError(Exception):
    """
    Base class for Navigate's domain-specific exceptions.

    Deck, command, attribute, and LP-solver errors raised anywhere in the
    package inherit from this common base so the top-level CLI handler in
    ``navigate.app.cli`` can catch them as one group and present a friendly
    message.
    """


class DeckError(NavigateError):
    """
    Raised for a mistake in the input deck, found while it is read or while it runs.

    The message names the deck line and the include file and line the mistake
    was written at, where the parser knows them.
    """


class CombinedDeckError(DeckError):
    """
    Raised for several mistakes in the input deck, found together.

    The message lists each mistake's own message on a line of its own.

    Parameters
    ----------
    errors
        The mistakes, in the order they are listed.
    """

    def __init__(self, errors: list[DeckError]) -> None:
        super().__init__("\n".join(map(str, errors)))
        self.errors = errors


class DeckInsufficientError(NavigateError):
    """Raised if the deck contains insufficient information to run a simulation."""


class UnassignedAttributeError(DeckInsufficientError):
    """
    Raised if a node attribute the deck must assign is unassigned.

    Parameters
    ----------
    owner
        Display text of the node or general node whose attribute is unassigned.
    attribute_name
        Deck attribute left unassigned.
    """

    def __init__(self, owner: str, attribute_name: str) -> None:
        super().__init__(f"{owner}: Attribute '{attribute_name}' is unassigned.")


class InfeasibleLPError(NavigateError):
    """Raised if an LP is infeasible."""


class LPSolveError(NavigateError):
    """
    Raised if an LP solve ends without an optimal solution.

    An infeasible LP raises ``InfeasibleLPError`` instead.
    """


class PowerCapacityError(NavigateError):
    """Raised if a vessel's installed converter power cannot serve its loads."""


class ConvergenceError(NavigateError):
    """Raised if an iterative algorithm fails to converge."""
