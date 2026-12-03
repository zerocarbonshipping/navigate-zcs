# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The manifest of a tier's run: what ran, on which code and machine, and how.

suite.py writes it beside the run's results files; suite.py and report.py read it.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Literal, NotRequired, TypedDict

if TYPE_CHECKING:
    from pathlib import Path

type Status = Literal["ok", "failed", "timeout"]


class Checkout(TypedDict):
    """The checkout's HEAD and its uncommitted changes."""

    commit: str
    # SHA-256 of the files changed since HEAD, by name and content; empty where
    # there are none
    changes: str


class DeckRecord(TypedDict):
    """One deck's run; no exit code means it passed its time limit."""

    input_hash: str
    wall_time: float
    exit_code: int | None
    log_tail: NotRequired[list[str]]


class Versions(TypedDict):
    """The versions of the software a run used."""

    navigate: str
    highspy: str
    python: str


class Machine(TypedDict):
    """The machine a run was made on."""

    hostname: str
    cpu: str
    cores: int | None


class Manifest(TypedDict):
    """A tier's run: its checkout at the start and the end, and every deck's run."""

    started: str
    start: Checkout
    end: Checkout
    branch: str
    assumptions_hash: str
    versions: Versions
    machine: Machine
    threads: int
    params: dict[str, str]
    decks: dict[str, DeckRecord]


def deck_status(record: DeckRecord) -> Status:
    if record["exit_code"] is None:
        return "timeout"

    return "ok" if record["exit_code"] == 0 else "failed"


def is_clean(manifest: Manifest) -> bool:
    """Whether a run was made at one commit with no uncommitted change throughout."""
    return manifest["start"] == manifest["end"] and not manifest["start"]["changes"]


def same_checkout(a: Manifest, b: Manifest) -> bool:
    """Whether two runs were made on the same code, at their start and end."""
    return a["start"] == b["start"] and a["end"] == b["end"]


def read_manifest(folder: Path) -> Manifest | None:
    """Return a run's manifest, or None where an older suite wrote it."""
    text = (folder / "manifest.json").read_text(encoding="utf8")
    manifest: Manifest = json.loads(text)

    if not Manifest.__required_keys__ <= manifest.keys():
        return None

    if not Checkout.__required_keys__ <= manifest["start"].keys():
        return None

    return manifest


def write_manifest(folder: Path, manifest: Manifest) -> None:
    text = json.dumps(manifest, indent=2)
    (folder / "manifest.json").write_text(text + "\n", encoding="utf8")
