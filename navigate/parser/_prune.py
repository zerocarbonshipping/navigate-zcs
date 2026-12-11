# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The prune phase: which declarations the simulation holds, and the events to apply.

A node takes part in the simulation only when a chain of references connects
it to a top-level node, one of the node types nothing assigns (ROOT_TYPES).
The walk starts there and follows every reference of a reached node's
effective body and of the events targeting it. A reference under a
NON_ACTIVATING attribute keeps nothing alive: a Levy's or Regulation's
Jurisdiction must not make an unrouted port part of the fuel supply. The build
phase constructs the kept declarations only, so a node the simulation does not
hold never exists: it receives no value, enters no dependency dictionary and
runs no command. A port such a Jurisdiction names or matches by wildcard, but
nothing keeps, is dropped from it.

The prune phase is optional: without it, every declaration is kept and every
bound event applies as bound. The library check starts the walk elsewhere: at
a default node it reads alone, or at every node the modules declare.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from navigate.core.enum_ import NodeTypeID
from navigate.exceptions import CombinedDeckError
from navigate.parser._collect import Origin, matching
from navigate.parser._syntax import Assignment, bulleted, item_references

if TYPE_CHECKING:
    from collections.abc import Collection

    from navigate.exceptions import DeckError
    from navigate.parser._collect import Collector, Declaration, EventBlock, Key
    from navigate.parser._resolve import BoundEvent
    from navigate.parser._syntax import BodyItem, SourceLocation

    # a concrete reference no declaration matches: where, and to what
    Missing = tuple[SourceLocation, NodeTypeID, str]

logger = logging.getLogger(__name__)

ROOT_TYPES = (
    NodeTypeID.EMISSION,
    NodeTypeID.FLEET,
    NodeTypeID.FUEL,
    NodeTypeID.LEVY,
    NodeTypeID.PRODUCER,
    NodeTypeID.REGULATION,
)

# the (node type, deck attribute) pairs whose references keep nothing alive
NON_ACTIVATING = frozenset(
    {(NodeTypeID.LEVY, "Jurisdiction"), (NodeTypeID.REGULATION, "Jurisdiction")}
)


@dataclass
class Pruning:
    """
    What the prune left: the nodes the simulation holds and the events to apply.

    Attributes
    ----------
    kept
        The kept declarations, in declaration order.
    events
        Each kept event with the kept declarations its name matches.
    """

    kept: list[Key]
    events: list[BoundEvent]


def prune(
    collector: Collector,
    events: list[BoundEvent],
    roots: Collection[Key] | None = None,
) -> Pruning:
    """
    Keep the declarations the roots reach, and the events targeting them.

    Parameters
    ----------
    collector
        The deck as collected, every default pulled.
    events
        The events bound to the declarations they target.
    roots
        The declarations the walk starts at; None starts it at every top-level
        node, as a run does.

    Returns
    -------
    Pruning
        The kept declarations, in declaration order, and the kept events,
        each with the kept declarations its name matches.

    Raises
    ------
    DeckError
        If a reached node references a name the deck and the library lack;
        a ``CombinedDeckError`` if several do, listing each.
    """
    if roots is None:
        roots = [key for key in collector.declarations if key[0] in ROOT_TYPES]

    reached = _reach(collector, events, roots)
    kept = [key for key in collector.declarations if key in reached]
    kept_events = _keep_events(events, reached)

    _warn_unused(collector.declarations, reached)
    _warn_dropped_events(events, reached)

    return Pruning(kept, kept_events)


def _reach(
    collector: Collector, events: list[BoundEvent], roots: Collection[Key]
) -> set[Key]:
    """Walk the references from the roots; return the declarations reached."""
    declarations = collector.declarations

    blocks_of: dict[Key, list[EventBlock]] = {}
    for block, targets in events:
        for key in targets:
            blocks_of.setdefault(key, []).append(block)

    reached = set(roots)
    frontier = list(reached)
    missing: list[Missing] = []

    while frontier:
        key = frontier.pop()
        declaration = declarations[key]

        items = declaration.effective_body()
        for block in blocks_of.get(key, []):
            items.extend(block.body)

        targets = _referenced(collector, declaration.node_type, items, missing)
        for target in targets:
            if target not in reached:
                reached.add(target)
                frontier.append(target)

    if missing:
        raise _missing_error(collector, missing)

    return reached


def _referenced(
    collector: Collector,
    holder_type: NodeTypeID,
    items: list[BodyItem],
    missing: list[Missing],
) -> list[Key]:
    """
    Return the declarations the items of a node make part of the simulation.

    A concrete reference to a name the deck and the library lack is added to
    ``missing``.
    """
    declarations = collector.declarations
    referenced: list[Key] = []

    for item in items:
        if not _is_activating(holder_type, item):
            continue

        for reference, _ in item_references(item):
            node_type, name = reference.type, reference.name

            targets = matching(declarations, node_type, name)
            if not targets and not reference.is_wildcard:
                missing.append((item.source, node_type, name))

            referenced.extend(targets)

    return referenced


def _missing_error(collector: Collector, missing: list[Missing]) -> DeckError:
    """
    Build the error for every missing reference, by file and line.

    A file two deck lines read holds its references once: the first deck line
    names them. With no assumptions folder given, the first reference stands
    for all, as its error says how to give one.
    """
    by_place: dict[tuple[str, int, str, str], Missing] = {}
    for source, node_type, name in sorted(missing, key=_place):
        place = (source.file, source.line, str(node_type), name)
        by_place.setdefault(place, (source, node_type, name))

    library = collector.library
    errors = [
        library.missing_default_error(node_type, name, source)
        for source, node_type, name in by_place.values()
    ]

    if len(errors) == 1 or not library.is_given:
        return errors[0]

    return CombinedDeckError(errors)


def _place(missing: Missing) -> tuple[str, int, str, str, int]:
    """Order missing references by file, line, node and deck line."""
    source, node_type, name = missing
    return (source.file, source.line, str(node_type), name, source.deck_line)


def _is_activating(holder_type: NodeTypeID, item: BodyItem) -> bool:
    """Return whether an item's references make their targets part of the simulation."""
    if isinstance(item, Assignment):
        return (holder_type, item.attribute) not in NON_ACTIVATING

    return True


def _warn_unused(declarations: dict[Key, Declaration], reached: set[Key]) -> None:
    """Warn of the deck's own declarations the simulation does not hold."""
    unused: list[Declaration] = []

    for key, declaration in declarations.items():
        is_own = declaration.origin is Origin.DECK and not declaration.copied
        if is_own and key not in reached:
            unused.append(declaration)

    if not unused:
        return

    logger.warning(
        "%s node(s) declared but not used, as no top-level node (%s) references "
        "them, so they take no part in the simulation:%s\nAssign them to a parent "
        "node or remove them from the deck.",
        len(unused),
        ", ".join(map(str, ROOT_TYPES)),
        bulleted(unused),
    )


def _keep_events(events: list[BoundEvent], reached: set[Key]) -> list[BoundEvent]:
    """Return each event with its reached targets, leaving out one with none."""
    kept: list[BoundEvent] = []

    for block, targets in events:
        kept_targets = [key for key in targets if key in reached]
        if kept_targets:
            kept.append((block, kept_targets))

    return kept


def _warn_dropped_events(events: list[BoundEvent], reached: set[Key]) -> None:
    """Warn of the events none of whose targets the simulation holds."""
    dropped: list[EventBlock] = []

    for block, targets in events:
        if not any(key in reached for key in targets):
            dropped.append(block)

    if not dropped:
        return

    logger.warning(
        "Dropped %s EVENTS statement(s) targeting only unused node(s):%s",
        len(dropped),
        bulleted(f"{block} at {block.source}" for block in dropped),
    )
