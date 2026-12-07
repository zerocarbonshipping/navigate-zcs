# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Print the Horizon study cell for a case: Session 1's levers.hor cell (Session 2's
for a deck with its time grid), fitted to the case's my_simulation.unc. Or, with
--command, the line that runs one other case of the deck.

    python docs/notebooks/notebook_5/_study_cell.py [CASE_FOLDER]
    python docs/notebooks/notebook_5/_study_cell.py [CASE_FOLDER] --command NAME=VALUE [NAME=VALUE ...]

CASE_FOLDER defaults to Colab's /content/navigate-zcs/simulations/user/my_simulation.
Both print nothing until my_simulation.nav's last run (my_simulation.log) has
completed with no error.

The study cell: paste what it prints, unchanged, as a code cell and run it; the
cell writes levers.hor in the case folder, as Session 1's STEP 4 does. It keeps
the session's parameters whose %NAME% the deck still uses (in my_simulation.unc
and the files it includes), adds one for each %NAME% the session lacks, and sets
the study to 15 samples (5 for the world fleet) with every switch inactive, so
that it is 15 runs. When no lever is active, it makes the first one active.

--command: a cell that runs my_simulation.unc with every lever at 1.0 and every
switch at its default, except the NAME=VALUE given (a switch at 1, say), as
Session 1's STEP 3 does, then reads the run with _report.py. Its results go to
parquets/<name>.parquet in the case folder, which the Lantern cell opens next to
the reference.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTEBOOKS = HERE.parent
COLAB_CASE = "/content/navigate-zcs/simulations/user/my_simulation"
DECK = "my_simulation.unc"

TOKEN = re.compile(r"%([A-Z][A-Z0-9_]*)%")
INCLUDE = re.compile(r'^\s*Include\s+"([^"]+)"', re.M)
PARAMETER = re.compile(r'^(ContinuousParameter|ScenarioParameter)\s+"([A-Z][A-Z0-9_]*)"')
DEFAULT = re.compile(r'default\s*=\s*"([^"]*)"')


def read_deck(case: Path) -> tuple[set[str], set[str]]:
    """Every %NAME% in the .unc and the files it includes, and the switches among them
    (the %NAME% that pick an included file), followed through the includes."""
    tokens: set[str] = set()
    switches: set[str] = set()
    seen: set[Path] = set()
    todo = [case / DECK]
    while todo:
        path = todo.pop()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        text = "\n".join(line.split("#", 1)[0] for line in path.read_text(encoding="utf-8").splitlines())
        tokens |= set(TOKEN.findall(text))
        for include in INCLUDE.findall(text):
            switches |= set(TOKEN.findall(include))
            # a switch picks its file by a %NAME%: follow every file it can pick
            pattern = TOKEN.sub("*", include)
            todo.extend(sorted(case.glob(pattern)) if "*" in pattern else [case / include])
    tokens.discard("NAME")  # filled by navigate --name, not by Horizon
    return tokens, switches


def run_is_clean(case: Path) -> str | None:
    """None when my_simulation.nav's last run completed with no error; otherwise why not."""
    log = case / "my_simulation.log"
    if not log.is_file():
        return "my_simulation.nav has not been run yet"
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    if not any("Simulation completed successfully" in line for line in lines):
        return "my_simulation.nav's last run did not complete"
    start = max((i for i, line in enumerate(lines) if "Log summary" in line), default=len(lines))
    errors = next((line.split("|")[2].strip() for line in lines[start:] if re.match(r"\|\s*ERROR\s*\|", line)), "0")
    if errors not in ("0", ""):
        return f"my_simulation.nav's last run logged {errors} errors"
    return None


def session_cell(notebook: Path) -> str:
    cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
    return next("".join(cell["source"]) for cell in cells if cell.get("id") == "horizonstudy")


def study_cell(case: Path, tokens: set[str], template: str, world_fleet: bool) -> list[str]:
    lines, kept = [], set()
    for number, line in enumerate(template.splitlines()):
        if number == 0:  # the %%writefile line
            lines.append(f"%%writefile {case.as_posix()}/levers.hor")
            continue
        match = PARAMETER.match(line)
        if match:
            kind, name = match.groups()
            if name not in tokens:
                continue
            kept.add(name)
            if kind == "ScenarioParameter":
                line = line.replace("active = TRUE", "active = FALSE")
        elif line.strip().startswith("UncFilePath"):
            line = re.sub(r'"[^"]*"', f'"{DECK}"', line, count=1)
        elif line.strip().startswith("NumberOfSamples"):
            line = re.sub(r"=\s*\d+", f"= {5 if world_fleet else 15}", line, count=1)
        lines.append(line)

    # a lever or a switch the session does not have: a parameter of its own, inactive, before the Horizon block
    _, switches = read_deck(case)
    missing = sorted(tokens - kept)
    if missing:
        at = next(i for i, line in enumerate(lines) if line.startswith("Horizon {"))
        added = ["# levers and switches of this deck that the session does not have: set their ranges"]
        for name in missing:
            if name in switches:
                added.append(f'ScenarioParameter "{name}" {{ values = ["0", "1"], default = "0", active = FALSE }}')
            else:
                added.append(f'ContinuousParameter "{name}" = TRIANGULAR(0.5, 1.0, 2.0) {{ active = FALSE }}')
        lines[at:at] = added + [""]

    # a study must vary something: with no lever active, the first one is
    levers = [i for i, line in enumerate(lines) if line.startswith("ContinuousParameter")]
    if levers and not any("active = TRUE" in lines[i] for i in levers):
        first = levers[0]
        lines[first] = lines[first].replace("active = FALSE", "active = TRUE", 1)
        lines[first] += "  # active: no lever was; make active the one the case's question turns on"
    return lines


def command(case: Path, tokens: set[str], switches: set[str], template: str, overrides: list[str]) -> str:
    defaults = {}
    for line in template.splitlines():
        match = PARAMETER.match(line)
        if match and match.group(1) == "ScenarioParameter" and DEFAULT.search(line):
            defaults[match.group(2)] = DEFAULT.search(line).group(1)
    values = {name: defaults.get(name, "0") if name in switches else "1.0" for name in sorted(tokens)}
    for override in overrides:
        name, _, value = override.partition("=")
        if name not in tokens or not value:
            raise SystemExit(f"{override}: not NAME=VALUE for a %NAME% of {DECK} ({', '.join(sorted(tokens))})")
        values[name] = value
    name = "_".join(f"{o.partition('=')[0].lower()}_{o.partition('=')[2]}" for o in overrides)
    sets = " ".join(f"--set {key}={value}" for key, value in values.items())
    # the run, then the same report as every run's: _report.py finds a --set run in logs/ and parquets/
    report = f'!cd "{HERE.parents[2].as_posix()}" && python docs/notebooks/notebook_5/_report.py "{case.as_posix()}/{name}.nav"'
    return f'# the deck\'s other case: {" ".join(overrides)}\n!cd "{case.as_posix()}" && python -m navigate {DECK} --name {name} {sets}\n{report}'


def main() -> int:
    arguments = sys.argv[1:]
    overrides = None
    if "--command" in arguments:
        at = arguments.index("--command")
        overrides = arguments[at + 1 :]
        arguments = arguments[:at]
        if not overrides:
            sys.stderr.write(__doc__ or "")
            return 2
    if len(arguments) > 1:
        sys.stderr.write(__doc__ or "")
        return 2
    folder = arguments[0] if arguments else COLAB_CASE
    case = Path(folder)
    if not (case / DECK).is_file():
        sys.stderr.write(f"no {DECK} in {folder}: rename the copied .unc to {DECK} first\n")
        return 2
    # the study and the other cases come after a clean run of the deck, never before
    problem = run_is_clean(case)
    if problem:
        sys.stderr.write(f"{problem}: fix the deck and run it until it completes with no error, then print this cell\n")
        return 2

    tokens, switches = read_deck(case)
    world_fleet = "GRID" in tokens
    template = session_cell(NOTEBOOKS / ("notebook_2/notebook_2.ipynb" if world_fleet else "notebook_1/notebook_1.ipynb"))

    if overrides is not None:
        print(command(case, tokens, switches, template, overrides))
        return 0
    lines = study_cell(case, tokens, template, world_fleet)
    if not any(line.startswith("ContinuousParameter") for line in lines):
        sys.stderr.write(f"{DECK} has no lever: add one to includes/levers.inc first, as building-a-deck.md says\n")
        return 2
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
