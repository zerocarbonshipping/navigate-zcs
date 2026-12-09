# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Print a cell for Session 5's Colab notebook, to paste unchanged as a code cell.

    python docs/notebooks/notebook_5/_colab_cell.py CELL [NAME=VALUE ...] [--case FOLDER]

CELL is one of:

- lantern: opens the case's results in Lantern, and its other cases in parquets/;
           the person runs it, and it waits for Lantern before showing the link;
- study:   writes levers.hor, and prints the cell that writes it: Session 1's Horizon
           study cell (Session 2's for a deck with its time grid), fitted to
           my_simulation.unc: the parameters whose %NAME% the deck still uses, one for
           each %NAME% the session lacks, 15 samples (5 for the world fleet), every
           switch inactive: 15 runs; with no lever active, the first one is made active;
- test:    runs levers.hor with 3 samples in study_test/, then removes them;
- run:     runs the full study and draws it against the case; the person runs it;
- compare: runs my_simulation.unc with every lever at 1.0 and every switch at its
           default, except the NAME=VALUE given (a switch at 1, say), then reads the
           run with _report.py; its results go to parquets/, which the Lantern cell
           opens. With no NAME=VALUE, it runs the .unc at its reference, to check
           that it gives the .nav's results.

FOLDER defaults to simulations/user/my_simulation. Every cell is printed only once
my_simulation.nav's last run (my_simulation.log) has completed with no error;
until then the script says why and prints nothing.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NOTEBOOKS = ROOT / "docs" / "notebooks"
DECK = "my_simulation.unc"

TOKEN = re.compile(r"%([A-Z][A-Z0-9_]*)%")
INCLUDE = re.compile(r'^\s*Include\s+"([^"]+)"', re.M)
PARAMETER = re.compile(r'^(ContinuousParameter|ScenarioParameter)\s+"([A-Z][A-Z0-9_]*)"')
DEFAULT = re.compile(r'default\s*=\s*"([^"]*)"')

LANTERN = '''# @title ▶ YOUR CELL: run it, then click "Open Lantern" to see your case's charts
import os
import socket
import subprocess
import time
from google.colab import output
CASE = "{case}"
# stop any Lantern already running: it would hold the port the new one needs
subprocess.run(["pkill", "-f", "python -m lantern"])
time.sleep(1)
log = f"{{CASE}}/my_simulation.log"
if not (os.path.exists(log) and "Simulation completed successfully" in open(log, encoding="utf-8", errors="replace").read()):
    print("my_simulation.nav has not run to the end: fix the deck and run it again first")
else:
    # the case, and its other cases in parquets/ when there are any
    paths = [f"{{CASE}}/my_simulation.parquet"] + ([f"{{CASE}}/parquets"] if os.path.isdir(f"{{CASE}}/parquets") else [])
    messages = open("/tmp/lantern.log", "w")
    viewer = subprocess.Popen(["python", "-m", "lantern", *paths], stdout=messages, stderr=subprocess.STDOUT)
    # wait until Lantern answers on its port, for a minute at most
    for _ in range(60):
        if viewer.poll() is not None:
            break
        try:
            socket.create_connection(("localhost", 8050), timeout=1).close()
            break
        except OSError:
            time.sleep(1)
    if viewer.poll() is None:
        output.serve_kernel_port_as_window(8050, anchor_text="Open Lantern")
    else:
        print("Lantern did not start:")
        print(open("/tmp/lantern.log", encoding="utf-8", errors="replace").read()[-3000:])'''

TEST = '''# @title Check the study with 3 samples (the assistant runs this once)
# a copy of levers.hor with 3 samples (the reference and the two corners), run in study_test/ and then removed
%cd {case}
import os
if not os.path.exists("levers.hor"):
    raise RuntimeError("no levers.hor yet: run the Horizon study cell above, the one that starts with %%writefile, first")
!sed -e 's/NumberOfSamples = [0-9]*/NumberOfSamples = 3/' -e 's/OutputPath = "study"/OutputPath = "study_test"/' levers.hor > levers_test.hor
!python -m horizon check levers_test.hor
!python -m horizon run levers_test.hor
!rm -rf study_test levers_test.hor'''

RUN = '''# @title ▶ YOUR CELL: run the Horizon study (several minutes) and draw it against your case
# check the study, run it, one solve per sample, and gather the runs into study/levers.parquet
%cd {case}
import os
if not os.path.exists("levers.hor"):
    raise RuntimeError("no levers.hor yet: run the Horizon study cell above, the one that starts with %%writefile, first")
!python -m horizon check levers.hor
!python -m horizon run levers.hor
!python -m horizon collect levers.hor

import html
import os

from IPython.display import HTML, display

def show(*pages):
    # the pages side by side, each in a frame of its own
    frames = ""
    for page in pages:
        with open(page, encoding="utf-8") as file:
            frames += f'<iframe srcdoc="{{html.escape(file.read())}}" style="flex: 1 1 320px; height: 360px; border: 0"></iframe>'
    display(HTML(f'<div style="display: flex; flex-wrap: wrap">{{frames}}</div>'))

# Lantern's plots: the plots.yaml of the copied deck, or Session 1's, with this deck as the reference
source = "plots.yaml" if os.path.exists("plots.yaml") else "{root}/docs/notebooks/notebook_1/copper_trade/plots.yaml"
with open(source, encoding="utf-8") as file:
    catalogue = file.read().replace("copper_trade:", "my_simulation:").replace("basecase_mid_regulation:", "my_simulation:").replace("imo_proposal:", "my_simulation:")
with open("plots.yaml", "w", encoding="utf-8") as file:
    file.write(catalogue)

# draw the study against the reference, and show the plots
!python -m lantern my_simulation.parquet study/levers.parquet --scale 0.8 --plot "session_emissions[my_simulation,levers/levers]" --plot "session_expenses_total[my_simulation,levers/levers]"
show("plots/session_emissions/my_simulation+levers.html",
     "plots/session_expenses_total/my_simulation+levers.html")'''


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


def study_cell(case: Path, tokens: set[str], switches: set[str], template: str, world_fleet: bool) -> list[str]:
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


def compare_cell(case: Path, tokens: set[str], switches: set[str], template: str, overrides: list[str]) -> str:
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
    name = "_".join(f"{o.partition('=')[0].lower()}_{o.partition('=')[2]}" for o in overrides) or "unc_check"
    what = " ".join(overrides) or "the .unc at its reference (it should give the .nav's results)"
    sets = " ".join(f"--set {key}={value}" for key, value in values.items())
    # the run, then the same report as every run's: _report.py finds a --set run in logs/ and parquets/
    return (f"# the deck's other case: {what}\n"
            f'!cd "{case.as_posix()}" && python -m navigate {DECK} --name {name} {sets}\n'
            f'!cd "{ROOT.as_posix()}" && python docs/notebooks/notebook_5/_report.py "{case.as_posix()}/{name}.nav"')


def main() -> int:
    arguments = sys.argv[1:]
    case = ROOT / "simulations" / "user" / "my_simulation"
    if "--case" in arguments:
        at = arguments.index("--case")
        case = Path(arguments[at + 1]).resolve()
        del arguments[at : at + 2]
    if not arguments or arguments[0] not in ("lantern", "study", "test", "run", "compare"):
        sys.stderr.write(__doc__ or "")
        return 2
    cell, overrides = arguments[0], arguments[1:]
    if overrides and cell != "compare":
        sys.stderr.write(f"{cell} takes no NAME=VALUE\n")
        return 2

    # every cell comes after a clean run of the deck, never before
    problem = run_is_clean(case)
    if problem:
        sys.stderr.write(f"{problem}: fix the deck and run it until it completes with no error, then print this cell\n")
        return 2
    if cell == "lantern":
        print(LANTERN.format(case=case.as_posix()))
        return 0

    if not (case / DECK).is_file():
        sys.stderr.write(f"no {DECK} in {case.as_posix()}: write it first, as colab-rules.md says\n")
        return 2
    if cell in ("test", "run") and not (case / "levers.hor").is_file():
        sys.stderr.write("no levers.hor yet: print the study cell first (_colab_cell.py study), which writes it\n")
        return 2
    if cell == "test":
        print(TEST.format(case=case.as_posix()))
        return 0
    if cell == "run":
        print(RUN.format(case=case.as_posix(), root=ROOT.as_posix()))
        return 0

    tokens, switches = read_deck(case)
    world_fleet = "GRID" in tokens
    template = session_cell(NOTEBOOKS / ("notebook_2/notebook_2.ipynb" if world_fleet else "notebook_1/notebook_1.ipynb"))
    if cell == "compare":
        print(compare_cell(case, tokens, switches, template, overrides))
        return 0
    lines = study_cell(case, tokens, switches, template, world_fleet)
    if not any(line.startswith("ContinuousParameter") for line in lines):
        sys.stderr.write(f"{DECK} has no lever: add one to includes/levers.inc first, as colab-rules.md says\n")
        return 2
    # the study is written now, so that the test cell can run straight after; the cell
    # printed writes it again when the person changes the study and runs it
    (case / "levers.hor").write_text("\n".join(lines[1:]) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
