# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The library check: an assumptions folder read as the decks of its users read it.

A deck may name any default node alone, or load the modules, so the check
takes each through a run's phases before the build:

- every default node, read as a deck that names only it does, and pruned
  from that node;
- every module, loaded through ``modules.nav`` in its order, as a module may
  apply to what the modules before it declare, and pruned from every node
  the modules declare. A module that ``modules.nav`` does not load is an
  error.

Each of these stops at its first error, as a run does, except that every
reference to a node the folder lacks is listed, not only the first. A default
calculator that none of them reads, other than itself, is unused. A file is
named by its path in the folder.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

from navigate.core.node_type import CALCULATOR_TYPES
from navigate.exceptions import CombinedDeckError, DeckError
from navigate.parser._collect import Collector, Origin
from navigate.parser._library import Library
from navigate.parser._prune import prune
from navigate.parser._resolve import check_pinned_calculators, resolve

if TYPE_CHECKING:
    from pathlib import Path

    from navigate.parser._collect import Key


@dataclass
class LibraryCheck:
    """What the check of an assumptions folder found."""

    default_count: int
    module_count: int

    # in the order the check met them
    errors: list[str]

    # None where an error left a file unread: what it references is unknown
    unused: list[str] | None

    @property
    def passed(self) -> bool:
        """Whether every default node and the modules read without an error."""
        return not self.errors


def check_library(data_dir: Path) -> LibraryCheck:
    """
    Read every default node and module of an assumptions folder as a deck does.

    Parameters
    ----------
    data_dir
        The assumptions folder.

    Returns
    -------
    LibraryCheck
        The errors a deck meets and the default calculators no deck needs.

    Raises
    ------
    FileNotFoundError
        If the folder holds no default node and no module.
    """
    library = Library(data_dir)
    defaults = library.default_nodes()
    modules = library.module_files()

    if not defaults and not modules:
        raise FileNotFoundError(
            f"'{data_dir}' holds no defaults/<NodeType>/<name>.inc and no "
            "modules/<module>.inc file."
        )

    errors: list[str] = []
    used: set[Key] = set()
    all_read = True

    for key in defaults:
        collector = Collector(library)
        unread = _read_default(collector, key)

        if unread:
            errors.extend(unread)
            all_read = False
        else:
            used |= collector.declarations.keys() - {key}
            errors.extend(_prune_from(collector, [key]))

    if modules:
        collector = Collector(library)
        unread = _read_modules(collector, modules)

        if unread:
            errors.extend(unread)
            all_read = False
        else:
            used |= collector.declarations.keys()
            errors.extend(_prune_from(collector, _declared_by_modules(collector)))

    # a node many default nodes read fails each of them alike
    distinct = [_in_folder(error, data_dir) for error in dict.fromkeys(errors)]

    unused = _unused_calculators(defaults, used) if all_read else None

    return LibraryCheck(len(defaults), len(modules), distinct, unused)


def _read_default(collector: Collector, key: Key) -> list[str]:
    """Read a default node as a deck naming only it; return the error that stops it."""
    try:
        collector.read_default(key)
    except DeckError as error:
        return _messages(error)

    return []


def _read_modules(collector: Collector, modules: list[Path]) -> list[str]:
    """Load the modules through ``modules.nav``; return the errors that stop it."""
    deck = collector.library.modules_deck()
    if deck is None:
        return ["The folder holds modules, but no modules.nav that loads them."]

    try:
        collector.read_deck(deck)
    except DeckError as error:
        return _messages(error)

    unloaded = [path for path in modules if path not in collector.modules]
    return [f"modules.nav does not load the module '{path}'." for path in unloaded]


def _prune_from(collector: Collector, roots: list[Key]) -> list[str]:
    """Take what was read through a run's phases up to the build; return its error."""
    try:
        events = resolve(collector)
        pruning = prune(collector, events, roots)
        check_pinned_calculators(collector, pruning.kept, pruning.events)
    except DeckError as error:
        return _messages(error)

    return []


def _messages(error: DeckError) -> list[str]:
    """Return the message of each mistake an error reports."""
    errors = error.errors if isinstance(error, CombinedDeckError) else [error]
    return [str(each) for each in errors]


def _in_folder(message: str, data_dir: Path) -> str:
    """Name the files of the folder in a message by their path in it."""
    return message.replace(f"'{data_dir.resolve()}{os.sep}", "'")


def _declared_by_modules(collector: Collector) -> list[Key]:
    """Return the nodes the modules declare, import or copy."""
    declarations = collector.declarations.items()
    return [key for key, declared in declarations if declared.origin is Origin.DECK]


def _unused_calculators(defaults: list[Key], used: set[Key]) -> list[str]:
    """Name the default calculators that nothing read references."""
    return [
        f'{node_type}("{name}")'
        for node_type, name in defaults
        if node_type in CALCULATOR_TYPES and (node_type, name) not in used
    ]
