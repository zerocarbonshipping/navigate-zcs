# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Check a deck's structure before it runs, and say what breaks the rules.

    python docs/notebooks/notebook_5/_check_deck.py [DECK]

DECK defaults to simulations/user/my_simulation/my_simulation.nav (and its .unc,
if there is one). It checks what Navigate's parser would stop on, or what the
guide forbids, and prints each problem with its file, its line and the rule:

- a .nav or .unc holds only DEFINE { } and EVENTS { } blocks, and each line in
  them is Load <Name> or Include "<file>"; a comment starts with #;
- every file it includes exists (a file picked by a %NAME% switch: at least one);
- an .inc file holds no Load or Include line: only the .nav may;
- a %NAME% in the .nav needs --set to run: the .nav should have none;
- a Load line kept from the deck the case started from stays in its place
  among the Include lines;
- a region names only the Sources the case's plants use: Navigate drops a
  Source no plant uses, and a line naming it stops the run.

When those pass, it reads the deck with Navigate's own parser, without running
it (its first phases: the syntax and the names). On a line Navigate cannot read, it prints the file, the line and Navigate's
message, and the same file in the deck the case started from
(started_from.txt, which _new_case.py writes): the form to write it in.

It then lists the policies the .nav runs (Load DefaultRegulation, and each
Regulation or Levy its includes define or import), so that a case meant to have
none, or another, shows it before the run.

It refuses to check again files unchanged since a check, or a run, that failed:
the file meant to change was not rewritten (.last_check in the case folder).

It exits 1 when it finds a problem, so that a cell running it before Navigate
stops there: `_check_deck.py && python -m navigate ...`.
"""

from __future__ import annotations

import hashlib
import re
import sys
import time
from pathlib import Path

from navigate.exceptions import DeckError
from navigate.parser.parser import Parser

ROOT = Path(__file__).resolve().parents[3]
DEFAULT = ROOT / "simulations" / "user" / "my_simulation" / "my_simulation.nav"

BLOCK = re.compile(r"^(DEFINE|EVENTS)\s*\{$")
LOAD = re.compile(r"^Load\s+[A-Za-z_]\w*$")
INCLUDE = re.compile(r'^Include\s+"([^"]+)"$')
TOKEN = re.compile(r"%([A-Z][A-Z0-9_]*)%")
DECK_RULE = 'a deck holds only DEFINE { } and EVENTS { } blocks, each line in them Load <Name> or Include "<file>"; a comment starts with #'


def code(line: str) -> str:
    return line.split("#", 1)[0].strip()


def check_deck(deck: Path, problems: list[str]) -> list[Path]:
    """The deck's own lines; return the files it includes."""
    included: list[Path] = []
    depth, blocks = 0, set()
    for number, raw in enumerate(deck.read_text(encoding="utf-8").splitlines(), 1):
        line = code(raw)
        where = f"{deck.name}:{number}"
        if not line:
            continue
        if depth == 0:
            match = BLOCK.match(line)
            if match:
                depth, blocks = 1, blocks | {match.group(1)}
            else:
                problems.append(f"{where}: '{line[:60]}' outside DEFINE and EVENTS: {DECK_RULE}")
            continue
        if line == "}":
            depth = 0
            continue
        include = INCLUDE.match(line)
        if include:
            path = include.group(1)
            pattern = TOKEN.sub("*", path)
            matches = sorted(deck.parent.glob(pattern)) if "*" in pattern else [deck.parent / path]
            if not matches or not all(p.is_file() for p in matches):
                problems.append(f"{where}: Include \"{path}\": no such file in {deck.parent.name}/")
            included += [p for p in matches if p.is_file()]
        elif not LOAD.match(line):
            problems.append(f"{where}: '{line[:60]}': {DECK_RULE}")
        if deck.suffix == ".nav":
            for token in TOKEN.findall(line):
                problems.append(f"{where}: %{token}% in the .nav: a plain run cannot fill it; levers go in the .unc")
    if depth:
        problems.append(f"{deck.name}: a block is not closed with }}")
    for block in ("DEFINE", "EVENTS"):
        if block not in blocks:
            problems.append(f"{deck.name}: no {block} {{ }} block")
    return included


def check_include(path: Path, deck: Path, problems: list[str]) -> None:
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = code(raw)
        if re.match(r"^(Load|Include)\s", line):
            problems.append(f"{path.relative_to(deck.parent).as_posix()}:{number}: '{line[:60]}': only the .nav holds Load and Include lines")


def started_from(deck: Path) -> tuple[Path, Path | None] | None:
    """The folder of the deck the case started from, and that deck (started_from.txt, which _new_case.py writes)."""
    record = deck.parent / "started_from.txt"
    if not record.is_file():
        return None
    lines = record.read_text(encoding="utf-8").split()
    folder = ROOT / lines[0]
    navs = list(folder.glob("*.nav"))
    source = folder / lines[1] if len(lines) > 1 else (navs[0] if len(navs) == 1 else None)
    return folder, source if source and source.is_file() else None


def sequence(nav: Path) -> list[str]:
    """A .nav's Load and Include lines, in order."""
    lines = [code(raw) for raw in nav.read_text(encoding="utf-8").splitlines()]
    return [line.replace("%GRID%", "coarse") for line in lines if LOAD.match(line) or INCLUDE.match(line)]


def check_loads(deck: Path, problems: list[str]) -> None:
    """A Load line kept from the deck the case started from stays in its place among the Include lines both keep."""
    start = started_from(deck)
    if deck.suffix != ".nav" or not start or not start[1]:
        return
    source = start[1]
    theirs, ours = sequence(source), sequence(deck)
    shown = source.relative_to(ROOT).as_posix()
    for i, line in enumerate(theirs):
        if not line.startswith("Load") or line == "Load DefaultRegulation":  # a policy, which _new_case.py and _add_policy.py manage
            continue
        kept = [other for other in theirs if other.startswith("Include") and other in ours]
        follows = [other for other in theirs[i + 1:] if other in kept][:1]
        place = f"above {follows[0]}" if follows else "below the Include lines"
        if line in ours and [o for o in kept if theirs.index(o) < i] != [o for o in kept if ours.index(o) < ours.index(line)]:
            problems.append(f"{deck.name}: {line} has moved: put it back {place}, as {shown} has it; "
                            "a file uses the nodes the Load lines above it make")


SOURCE_USE = re.compile(r'Source\s*=\s*Source\("([^"]+)"\)')
SOURCE_LINE = re.compile(r'set_source_\w+\(\s*"([^"]+)"')
IMPORT_REGION = re.compile(r'^Import\s+Region\s+"([^"]+)"')
REGION_RULE = 'a plant taken out: _drop.py takes out what only it used; building-a-deck.md, "Removing a plant, a region or a ship design"'


def check_sources(deck: Path, included: list[Path], problems: list[str]) -> None:
    """Where the case's plants set their Source, every region line names one of those Sources."""
    texts = {path: path.read_text(encoding="utf-8").splitlines() for path in included}
    used = {match for lines in texts.values() for line in lines for match in SOURCE_USE.findall(code(line))}
    if not used:
        return  # the plants take their Source from the library
    for path, lines in texts.items():
        shown = path.relative_to(deck.parent).as_posix()
        for number, raw in enumerate(lines, 1):
            line = code(raw)
            region = IMPORT_REGION.match(line)
            if region:
                library = ROOT / "assumptions" / "defaults" / "Region" / f"{region.group(1)}.inc"
                named = set(SOURCE_LINE.findall(library.read_text(encoding="utf-8"))) if library.is_file() else set()
                if named - used:
                    problems.append(f"{shown}:{number}: Import Region \"{region.group(1)}\" names Source "
                                    f"{', '.join(sorted(named - used))}, which no plant of the case uses, and the run "
                                    f"stops on it: write Region \"{region.group(1)}\" {{ }} yourself, naming only "
                                    f"{', '.join(sorted(used))} ({REGION_RULE})")
                continue
            for source in SOURCE_LINE.findall(line):
                if source not in used:
                    problems.append(f"{shown}:{number}: Source \"{source}\": no plant of the case uses it, and the "
                                    f"run stops on it: delete the line ({REGION_RULE})")


POLICY = re.compile(r'^(?:Import\s+)?(Regulation|Levy)\s+"([^"]+)"')


def policies(deck: Path, included: list[Path]) -> list[str]:
    """The policies a .nav runs: Load DefaultRegulation and the Regulation and Levy nodes of its includes."""
    found = []
    for raw in deck.read_text(encoding="utf-8").splitlines():
        if code(raw) == "Load DefaultRegulation":
            found.append("the library's EU ETS and FuelEU (Load DefaultRegulation)")
    for path in included:
        for raw in path.read_text(encoding="utf-8").splitlines():
            match = POLICY.match(code(raw))
            if match:
                found.append(f'{match.group(1)} "{match.group(2)}" ({path.relative_to(deck.parent).as_posix()})')
    return list(dict.fromkeys(found))


def read(deck: Path) -> None:
    """Collect the deck's files and resolve its names, as Navigate's parser does first; the full parser where those steps moved."""
    try:
        from navigate.parser._collect import Collector  # the parser's first two phases: seconds, where building every node takes a minute
        from navigate.parser._library import Library
        from navigate.parser._resolve import resolve
    except ImportError:
        Parser().read_deck(deck, ROOT / "assumptions")
        return
    collector = Collector(Library(ROOT / "assumptions"), None)
    collector.read_deck(deck.resolve())
    resolve(collector)


def parse(deck: Path) -> str | None:
    """Read the deck with Navigate's parser; return what to tell the person when it cannot, else None."""
    try:
        read(deck)
    except DeckError as error:
        message = str(error).strip()
    else:
        return None
    lines = [f"Navigate cannot read {deck.name}:", "  " + message.replace("\n", "\n  ")]
    where = re.search(r"include file '([^']+)', line (\d+)", message)
    if "already in use by a different node" in message:
        lines.append("A Load line of the .nav, or another file of the case, already makes that node: delete the line "
                     "of the case's own files that makes it again, and keep the .nav's Load lines.")
    elif "non-existing name" in message:
        lines.append("No node of that name is there when that line is read: Navigate drops a node nothing uses (a "
                     f"Source no plant uses), and a Load line makes its nodes only for the files below it ({REGION_RULE}).")
    if where and not Path(where.group(1)).resolve().is_relative_to(deck.parent.resolve()):
        library = Path(where.group(1)).resolve()
        shown = library.relative_to(ROOT).as_posix() if library.is_relative_to(ROOT) else library.name
        lines.append(f"That line is in the library ({shown}), which the deck loads: never change the library; "
                     "the cause is in the case's .nav or its includes.")
    elif where:
        name = Path(where.group(1)).resolve()
        relative = name.relative_to(deck.parent.resolve()).as_posix()
        start = started_from(deck)
        source = start[0] / relative if start else None
        lines.append(f"The line Navigate cannot read is line {where.group(2)} of {relative}.")
        if source and source.is_file():
            lines.append(f"The same file in the deck the case started from: {source.relative_to(ROOT).as_posix()}. "
                         "Print it, and write yours in its form: its kinds of lines, with your names and numbers.")
        else:
            lines.append("Write it in the form of a file of the deck the case started from, or of the guide's example "
                         "for that part; the syntax: docs/reference_manual/dsl_reference.md.")
    lines.append("Change the file before you run the deck again: the same deck gives the same error.")
    return "\n".join(lines)


def fingerprint(deck: Path) -> str:
    """The case's deck files and includes, as they are now."""
    digest = hashlib.sha256()
    files = sorted(deck.parent.glob("*.nav")) + sorted(deck.parent.glob("*.unc")) + sorted(deck.parent.glob("includes/*.inc"))
    for path in files:
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def failed_again(deck: Path, now: str) -> bool:
    """The files are those of the last check, and that attempt failed: the check, or the run after it."""
    state = deck.parent / ".last_check"
    if not state.is_file():
        return False
    then, when, ok = state.read_text(encoding="utf-8").split()
    log, results = deck.with_suffix(".log"), deck.with_suffix(".parquet")
    ran = log.is_file() and log.stat().st_mtime > float(when)
    run_failed = ran and not (results.is_file() and results.stat().st_mtime > float(when))
    return then == now and (ok != "ok" or run_failed)


def main() -> int:
    if len(sys.argv) > 2:
        sys.stderr.write(__doc__ or "")
        return 2
    deck = Path(sys.argv[1]) if len(sys.argv) == 2 else DEFAULT
    if not deck.is_file():
        print(f"no deck at {deck}")
        return 1
    decks = [deck] + ([deck.with_suffix(".unc")] if deck.suffix == ".nav" and deck.with_suffix(".unc").is_file() else [])
    case = deck.resolve().is_relative_to((ROOT / "simulations" / "user").resolve())
    now = fingerprint(deck) if case else ""
    if case and failed_again(deck, now):
        print("The case's files are the same as at the last check, and that attempt failed (the check, or the run "
              "after it): the same deck gives the same error. The file you meant to change was not rewritten: run its "
              "%%writefile cell, print the file to see what it holds, then check again.")
        return 1
    problems: list[str] = []
    runs: list[str] = []
    for one in decks:
        included = list(dict.fromkeys(check_deck(one, problems)))
        for path in included:
            check_include(path, one, problems)
        if one.suffix == ".nav":
            runs = policies(one, included)
            check_loads(one, problems)
        check_sources(one, included, problems)
    problems = list(dict.fromkeys(problems))
    if not problems and (unread := parse(deck)):
        problems.append(unread)
    for problem in problems:
        print(problem)
    print(f"Policies {deck.name} runs: {'; '.join(runs) if runs else 'none'}")
    print(f"{' and '.join(d.name for d in decks)}: {len(problems)} problem{'s' if len(problems) != 1 else ''}")
    if case:
        (deck.parent / ".last_check").write_text(f"{now} {time.time()} {'failed' if problems else 'ok'}\n", encoding="utf-8")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
