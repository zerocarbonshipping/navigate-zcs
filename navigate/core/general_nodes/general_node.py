# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""GeneralNode, the base class of the general nodes the parser builds from a deck."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from navigate.core.dsl import collect_deck_entries

if TYPE_CHECKING:
    from navigate.core.dsl import DeckEntries
    from navigate.core.enum_ import NodeTypeID


class GeneralNode:
    """Base class of the general nodes: at most one per deck, declared unnamed."""

    # each general node class sets its own
    type: ClassVar[NodeTypeID]
    # the deck attributes the marked setters declare; general nodes have no commands
    deck_attributes: ClassVar[DeckEntries] = {}

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        cls.deck_attributes, _ = collect_deck_entries(cls)

    def __repr__(self) -> str:
        return str(self.type)

    def check_requirements(self) -> None:
        """
        Raise where an attribute the general node cannot run without is unassigned.

        Holds an attribute required only under another, which the required-attribute
        mark cannot say. Run once the deck's assignments to the node are applied.
        """
