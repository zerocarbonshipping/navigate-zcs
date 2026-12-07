# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Print the Horizon study cell for a case: Session 1's levers.hor cell (Session 2's
for a deck with its time grid), fitted to the case's my_simulation.unc.

    python docs/notebooks/notebook_5/_study_cell.py [CASE_FOLDER]

CASE_FOLDER defaults to Colab's /content/navigate-zcs/simulations/user/my_simulation.
Paste what it prints, unchanged, as a code cell and run it: the cell writes
levers.hor in the case folder, as Session 1's STEP 4 does.

The cell keeps the session's parameters whose %NAME% the deck still uses (in
my_simulation.unc and the files it includes), adds one for each %NAME% the session
lacks, and sets the study to 15 samples (5 for the world fleet) with every switch
inactive, so that it is 15 runs.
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


def deck_tokens(case: Path) -> set[str]:
    """Every %NAME% in the .unc and the files it includes, followed through the includes."""
    tokens: set[str] = set()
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
            # a switch picks its file by a %NAME%: follow every file it can pick
            pattern = TOKEN.sub("*", include)
            todo.extend(sorted(case.glob(pattern)) if "*" in pattern else [case / include])
    tokens.discard("NAME")  # filled by navigate --name, not by Horizon
    return tokens


def session_cell(notebook: Path) -> str:
    cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
    return next("".join(cell["source"]) for cell in cells if cell.get("id") == "horizonstudy")


def main() -> int:
    if len(sys.argv) > 2:
        sys.stderr.write(__doc__ or "")
        return 2
    folder = sys.argv[1] if len(sys.argv) == 2 else COLAB_CASE
    case = Path(folder)
    if not (case / DECK).is_file():
        sys.stderr.write(f"no {DECK} in {folder}: rename the copied .unc to {DECK} first\n")
        return 2

    tokens = deck_tokens(case)
    world_fleet = "GRID" in tokens
    template = session_cell(NOTEBOOKS / ("notebook_2/notebook_2.ipynb" if world_fleet else "notebook_1/notebook_1.ipynb"))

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

    # a lever the session does not have: a parameter of its own, inactive, before the Horizon block
    missing = sorted(tokens - kept)
    if missing:
        at = next(i for i, line in enumerate(lines) if line.startswith("Horizon {"))
        added = ["# levers of this deck that the session does not have: set their ranges"]
        added += [f'ContinuousParameter "{name}" = TRIANGULAR(0.5, 1.0, 2.0) {{ active = FALSE }}' for name in missing]
        lines[at:at] = added + [""]
    print("\n".join(lines))
    if not any(PARAMETER.match(line) and "active = TRUE" in line for line in lines):
        sys.stderr.write("note: no lever is active; set active = TRUE on the one the case's question turns on\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
