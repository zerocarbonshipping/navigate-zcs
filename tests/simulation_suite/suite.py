# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Run the simulation suite, keep its runs under a label, and report what changed.

The suite reports how far the results and run times of a fixed set of decks
changed between two runs; it asserts nothing. README.md beside this script says
how to use it.

    python tests/simulation_suite/suite.py run quick
    python tests/simulation_suite/suite.py keep <label> [--tier quick]
    python tests/simulation_suite/suite.py labels
    python tests/simulation_suite/suite.py report <side> <side>
"""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import TYPE_CHECKING

# sibling modules: the suite runs as a script, so this folder is first on sys.path
import report
from manifest import (
    Checkout,
    DeckRecord,
    Manifest,
    deck_status,
    is_clean,
    read_manifest,
    write_manifest,
)
from navigate.util.package import DISTRIBUTION

if TYPE_CHECKING:
    from collections.abc import Callable

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parents[1]
ASSUMPTIONS_DIR = REPO_ROOT / "assumptions"
QUICK_DIR = SUITE_DIR / "quick"
SCENARIOS_DIR = REPO_ROOT / "simulations" / "scenarios"
RUNS_DIR = SUITE_DIR / "runs"

# decks run three at a time, each with its own solver threads
PARALLEL_RUNS = 3
THREADS = 4

# a label is a folder name of the store; 'local' names this checkout's runs
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
LOCAL = "local"

INCLUDE = re.compile(r'Include\s+"([^"]+)"')


@dataclass(frozen=True)
class Tier:
    """Decks run together, the values of their params and the seconds each may run."""

    decks: Callable[[], list[Path]]
    params: dict[str, str]
    timeout: float


def _quick_decks() -> list[Path]:
    decks = QUICK_DIR.glob("*/*.nav")
    return sorted(deck for deck in decks if deck.stem == deck.parent.name)


def _large_decks() -> list[Path]:
    names = ("business_as_usual", "iswg_ghg_23_2_6", "mepc_85_3_8")
    return [SCENARIOS_DIR / name / f"{name}.nav" for name in names]


# the probe runs the quick decks at a 1 % higher fossil oil price
TIERS = {
    "quick": Tier(_quick_decks, {"OIL_PRICE_FACTOR": "1"}, timeout=5 * 60),
    "large": Tier(_large_decks, {}, timeout=60 * 60),
    "probe": Tier(_quick_decks, {"OIL_PRICE_FACTOR": "1.01"}, timeout=5 * 60),
}


# run ------------------------------------------------------------------------------


def run(tier_name: str, timeout: float | None) -> None:
    """Run every deck of a tier into runs/<tier>/ and write its manifest."""
    tier = TIERS[tier_name]
    tier_dir = RUNS_DIR / tier_name
    decks = tier.decks()

    if not decks:
        raise SystemExit(f"Error: the {tier_name} tier has no decks.")

    # a deck dropped from the tier must not leave its last results behind
    if tier_dir.exists():
        shutil.rmtree(tier_dir)

    tier_dir.mkdir(parents=True)

    started = datetime.now(UTC).isoformat(timespec="seconds")
    start = _checkout()

    print(f"Running {len(decks)} {tier_name} decks, {PARALLEL_RUNS} at a time.")

    def run_one(deck: Path) -> tuple[str, DeckRecord]:
        return deck.stem, _run_deck(deck, tier, tier_dir, timeout or tier.timeout)

    with ThreadPoolExecutor(max_workers=PARALLEL_RUNS) as pool:
        records = dict(pool.map(run_one, decks))

    end = _checkout()

    for subfolder in ("logs", "parquets"):
        if (tier_dir / subfolder).exists():
            (tier_dir / subfolder).rmdir()

    manifest = Manifest(
        started=started,
        start=start,
        end=end,
        branch=_git("rev-parse", "--abbrev-ref", "HEAD"),
        assumptions_hash=_assumptions_hash(),
        versions={
            "navigate": version(DISTRIBUTION),
            "highspy": version("highspy"),
            "python": platform.python_version(),
        },
        machine={
            "hostname": platform.node(),
            "cpu": _cpu_model(),
            "cores": os.cpu_count(),
        },
        threads=THREADS,
        params=tier.params,
        decks=records,
    )
    write_manifest(tier_dir, manifest)

    if not is_clean(manifest):
        print(
            "The checkout had uncommitted changes or moved to another commit during "
            "the run, so it cannot be kept."
        )


def _run_deck(deck: Path, tier: Tier, tier_dir: Path, timeout: float) -> DeckRecord:
    """Run one deck in a subprocess; return its record for the manifest."""
    name = deck.stem
    command = [sys.executable, "-P", "-m", "navigate", str(deck)]
    command += ["--data-dir", str(ASSUMPTIONS_DIR), "--output-dir", str(tier_dir)]
    command += ["--solver", "highs", "--threads", str(THREADS)]

    for key, value in tier.params.items():
        command += ["--set", f"{key}={value}"]

    exit_code: int | None
    start = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=False,
        )
        exit_code = completed.returncode
        errors = completed.stderr
    except subprocess.TimeoutExpired:
        exit_code = None
        errors = ""
    wall_time = time.perf_counter() - start

    log = _collect_outputs(tier_dir, name)
    record = DeckRecord(
        input_hash=_input_hash(deck),
        wall_time=round(wall_time, 2),
        exit_code=exit_code,
    )
    status = deck_status(record)

    if status != "ok":
        # a run that fails before its log opens reports only on the console; the
        # manifest keeps the last 20 lines
        text = log.read_text(encoding="utf8") if log.exists() else errors
        record["log_tail"] = text.splitlines()[-20:]

    print(f"  {name}: {status}, {wall_time:.1f} s")

    return record


def _collect_outputs(tier_dir: Path, name: str) -> Path:
    """
    Move a run's log and results file into the tier's folder; return the log.

    A run with --set writes them into the logs and parquets subfolders.
    """
    for subfolder, suffix in (("logs", ".log"), ("parquets", ".parquet")):
        nested = tier_dir / subfolder / f"{name}{suffix}"

        if nested.exists():
            nested.replace(tier_dir / nested.name)

    return tier_dir / f"{name}.log"


def _input_hash(deck: Path) -> str:
    """
    Hash the files a deck reads outside the assumptions library.

    These are the deck itself and the files its Includes name, relative to its
    folder. An include file cannot include another, so there are no more.
    """
    files = {deck, *(deck.parent / include for include in _includes(deck))}
    return _files_hash(sorted(path.resolve() for path in files))


def _includes(deck: Path) -> list[str]:
    return INCLUDE.findall(deck.read_text(encoding="utf8"))


def _assumptions_hash() -> str:
    """Hash the files of the library that git tracks or would track."""
    listing = ["ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    listed = _git(*listing, "--", str(ASSUMPTIONS_DIR))
    names = sorted(set(listed.split("\0")) - {""})

    return _files_hash([REPO_ROOT / name for name in names])


def _files_hash(files: list[Path]) -> str:
    """Hash the files by their path in the checkout and their content."""
    digest = hashlib.sha256()

    # a tracked file deleted from the working tree, or a missing include, reads
    # as no file
    for path in files:
        if path.is_file():
            relative = path.relative_to(REPO_ROOT).as_posix()
            digest.update(relative.encode() + b"\0" + path.read_bytes() + b"\0")

    return digest.hexdigest()


def _checkout() -> Checkout:
    """Return the checkout's HEAD and its uncommitted changes."""
    # without renames, a moved file lists its old name too, as a copy does not
    changed = _git("diff", "--name-only", "--no-renames", "-z", "HEAD")
    untracked = _git("ls-files", "-z", "--others", "--exclude-standard")
    names = sorted(set(changed.split("\0") + untracked.split("\0")) - {""})

    return Checkout(
        commit=_git("rev-parse", "HEAD"),
        dirty=bool(names),
        changes=_changes_hash(names),
    )


def _changes_hash(names: list[str]) -> str:
    """
    Hash the files changed since HEAD by name and content; empty where there are none.

    The names are hashed on their own as well, since a deleted file has no content.
    """
    if not names:
        return ""

    digest = hashlib.sha256("\0".join(names).encode())
    digest.update(_files_hash([REPO_ROOT / name for name in names]).encode())

    return digest.hexdigest()


def _cpu_model() -> str:
    cpuinfo = Path("/proc/cpuinfo")

    if cpuinfo.exists():
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                return line.partition(":")[2].strip()

    return platform.processor()


# keep and labels ------------------------------------------------------------------


def keep(label: str, tier_names: list[str]) -> None:
    """
    Copy the runs of the tiers to <store>/<label>/<tier>/.

    Without tiers named, keep every tier whose run can be kept and say why the
    others are skipped; a named tier that cannot be kept stops the keep.
    """
    _check_label(label)

    target = store() / label
    head = _git("rev-parse", "HEAD")
    candidates = tier_names or [tier for tier in TIERS if _ran(RUNS_DIR, tier)]
    kept = []

    for tier_name in candidates:
        refusal = _keep_refusal(tier_name, target / tier_name, head)

        if refusal and tier_names:
            raise SystemExit(f"Error: the {tier_name} run cannot be kept: {refusal}")

        if refusal:
            print(f"Skipped the {tier_name} run: {refusal}")
        else:
            kept.append(tier_name)

    if not kept:
        raise SystemExit(f"Error: no run to keep in {RUNS_DIR}.")

    for tier_name in kept:
        shutil.copytree(RUNS_DIR / tier_name, target / tier_name)
        print(f"Kept the {tier_name} run as {target / tier_name}")


def _keep_refusal(tier_name: str, target: Path, head: str) -> str | None:
    """Return why the tier's run cannot be kept at target, or None if it can."""
    if not _ran(RUNS_DIR, tier_name):
        return f"there is no {tier_name} run in {RUNS_DIR}"

    manifest = read_manifest(RUNS_DIR / tier_name)

    if manifest is None:
        return "an older suite wrote its manifest; run the tier again"

    if not is_clean(manifest):
        return "the run saw uncommitted changes or a new commit; commit and run again"

    if manifest["start"]["commit"] != head:
        commit = manifest["start"]["commit"]
        return f"it was made at {commit[:12]}, not at HEAD {head[:12]}"

    if target.exists():
        return f"{target} exists already; choose another label"

    return None


def _check_label(label: str) -> None:
    if not LABEL.fullmatch(label) or ".." in label or label == LOCAL:
        raise SystemExit(
            f"Error: a label is letters, digits, '.', '_' and '-', starting with a "
            f"letter or digit, without '..', and not '{LOCAL}': '{label}'"
        )


def list_labels() -> None:
    """Print each label of the store with the commit, date and machine of each tier."""
    folder = store()
    labels = sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []
    rows = [["label", "tier", "commit", "started", "machine"]]

    for label in labels:
        for tier in TIERS:
            if not _ran(folder / label, tier):
                continue

            manifest = read_manifest(folder / label / tier)

            if manifest is None:
                rows.append([label, tier, "written by an older suite", "", ""])
                continue

            commit = manifest["start"]["commit"][:12]
            machine = manifest["machine"]["hostname"]
            rows.append([label, tier, commit, manifest["started"], machine])

    if len(rows) == 1:
        print(f"No label in {folder}.")
        return

    widths = [max(len(cell) for cell in column) for column in zip(*rows, strict=True)]

    for row in rows:
        cells = [cell.ljust(width) for cell, width in zip(row, widths, strict=True)]
        print("  ".join(cells).rstrip())


# report ---------------------------------------------------------------------------


def write_report(name_a: str, name_b: str) -> None:
    """Print the report of side B against side A and write it to runs/."""
    text = report.render(_side(name_a), _side(name_b))
    path = RUNS_DIR / f"report-{_file_part(name_a)}-{_file_part(name_b)}.md"

    RUNS_DIR.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf8")

    print(text)
    print(f"Written to {path}")


def _side(name: str) -> report.Side:
    """Return a side of the report: this checkout's runs, a runs folder or a label."""
    if name == LOCAL:
        folder = RUNS_DIR
    elif "/" in name:
        folder = Path(name)
    else:
        _check_label(name)
        folder = store() / name

    runs = {}
    unreadable = []

    for tier in TIERS:
        if not _ran(folder, tier):
            continue

        manifest = read_manifest(folder / tier)

        if manifest is None:
            unreadable.append(tier)
        else:
            runs[tier] = report.Run(folder / tier, manifest)

    if not runs:
        raise SystemExit(f"Error: no run found for '{name}' in {folder}.")

    return report.Side(name, runs, unreadable)


def _file_part(name: str) -> str:
    """Return a side's name as part of a file name; a path is written 'path'."""
    return "path" if "/" in name else name


# store and checkout ---------------------------------------------------------------


def store() -> Path:
    """
    Return the folder that keeps labelled runs.

    By default it lies beside the repository's primary checkout, so that every
    worktree of the repository finds the same one.
    """
    configured = os.environ.get("NAVIGATE_SUITE_STORE")

    if configured:
        return Path(configured)

    common_dir = _git("rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common_dir).parent.parent / "navigate-suite-store"


def _ran(folder: Path, tier: str) -> bool:
    """Whether a runs folder holds a finished run of the tier."""
    return (folder / tier / "manifest.json").exists()


def _git(*args: str) -> str:
    completed = subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    )
    return completed.stdout.strip()


# command line ---------------------------------------------------------------------


def main() -> None:
    """Run the subcommand the command line names."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    commands = parser.add_subparsers(dest="command", required=True)

    run_parser = commands.add_parser("run", help="run the decks of a tier")
    run_parser.add_argument("tier", choices=TIERS)
    run_parser.add_argument(
        "--timeout", type=float, help="seconds a deck may run; by default the tier's"
    )

    keep_parser = commands.add_parser("keep", help="keep this checkout's runs")
    keep_parser.add_argument("label")
    keep_parser.add_argument(
        "--tier",
        action="append",
        choices=TIERS,
        default=[],
        dest="tiers",
        help="tier to keep, repeatable; by default every tier run that can be kept",
    )

    commands.add_parser("labels", help="list the labels of the store")

    report_parser = commands.add_parser("report", help="report B against A")
    for side in ("a", "b"):
        report_parser.add_argument(
            side, help="'local', a label, or a path to a runs folder"
        )

    args = parser.parse_args()

    if args.command == "run":
        run(args.tier, args.timeout)
    elif args.command == "keep":
        keep(args.label, args.tiers)
    elif args.command == "labels":
        list_labels()
    else:
        write_report(args.a, args.b)


if __name__ == "__main__":
    main()
