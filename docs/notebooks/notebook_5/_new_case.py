# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Start a case in simulations/user/my_simulation from the deck of a prompt bank entry.

    python docs/notebooks/notebook_5/_new_case.py ENTRY [PROPOSAL] [--policy none] [--run]

ENTRY is the bank entry the case follows, as prompt-bank.md marks it
(<!-- bank:ENTRY -->): copper, gulf-china, imo-proposal, world-fleet, rhine, ...
PROPOSAL, for imo-proposal only, is the IMO proposal the case starts from: the
name of a file in simulations/scenarios/0_includes/ (mepc_85_3_8 by default,
iswg_ghg_23_2_6, mepc_85_3_17, mepc_85_7_30). The script

- moves a case already in my_simulation to my_simulation_1 (or the next free number);
- copies the entry's working deck into my_simulation, without the outputs of
  earlier runs, and names it my_simulation.nav (and its levers deck
  my_simulation.unc); a deck with a %GRID% time grid (Session 2, imo-proposal) is
  fixed to its coarse grid, so that the .nav runs without --set;
- for imo-proposal with another PROPOSAL, copies that proposal's file over
  includes/imo_proposal.inc;
- for an entry whose full prompt gives every file (rhine, norway, caribbean),
  makes an empty my_simulation/includes/ instead;
- with --policy none (on Colab, every base case), takes every policy
  out of the copy: Load DefaultRegulation, the Include lines of files that hold
  only Regulation and Levy nodes and their forecasts and variables (in the .nav
  and the .unc), and the Regulation and Levy blocks of the other included files
  (levers.inc); the policy's own files, no longer included, are deleted;
- prints what it did.

With --run, for a template left unchanged (but for --policy none), it then
checks the deck, runs it and reads the run, as colab-rules.md's step 4 does, and exits with the run's code.

Run it from the repository root, once the case sheet is approved.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
USER = ROOT / "simulations" / "user"
CASE = USER / "my_simulation"

SESSION_1 = ("docs/notebooks/notebook_1/copper_trade", "copper_trade")
SESSION_2 = ("docs/notebooks/notebook_2/global_case", "basecase_mid_regulation")
IMO = ("docs/notebooks/notebook_5/imo_proposal", "imo_proposal")
PROPOSALS = ROOT / "simulations" / "scenarios" / "0_includes"

# each bank entry: the folder of the deck it builds from, and that deck's name; None: no deck to copy
ENTRIES = {
    "copper": SESSION_1,
    "gulf-china": SESSION_1,
    "qatar-lng": SESSION_1,
    "eu-feeders": SESSION_1,
    "green-finance": SESSION_1,
    "two-fleets": SESSION_1,
    "mainline-feeders": ("simulations/examples/example_1", "example_1"),
    "south-pacific": ("simulations/examples/example_2", "example_2"),
    "baltic-tankers": ("simulations/examples/example_3", "example_3"),
    "imo-proposal": IMO,
    "world-fleet": SESSION_2,
    "other-regulation": SESSION_2,
    "cost-of-waiting": SESSION_2,
    "world-simplified": SESSION_2,
    "business-as-usual": ("docs/notebooks/notebook_2/global_case", "business_as_usual"),
    "rhine": None,
    "norway": None,
    "caribbean": None,
}

# a top-level line that starts a policy node: Regulation "x" {, Levy "x" {, Import Regulation "x"
POLICY = re.compile(r'^(?:Import\s+)?(?:Regulation|Levy)\s+"[^"]+"')
TOKEN = re.compile(r"%[A-Z][A-Z0-9_]*%")
# a top-level line that starts a node holding data only: a forecast or a variable, declared, imported or copied
DATA = re.compile(r"^(?:Import\s+|Copy\s+)?(?:Forecast|Variable)\s")

# what earlier runs leave in a deck's folder
OUTPUTS = shutil.ignore_patterns("*.parquet", "*.log", "*.prof", "*.lp", "plots", "parquets", "logs", "study*", "levers.hor", "levers_test.hor", "__pycache__")


def main() -> int:
    proposals = sorted(path.stem for path in PROPOSALS.glob("*.inc"))
    arguments = sys.argv[1:]
    run = "--run" in arguments
    arguments = [argument for argument in arguments if argument != "--run"]
    no_policy = False
    if "--policy" in arguments:
        at = arguments.index("--policy")
        if arguments[at + 1 : at + 2] != ["none"]:
            sys.stderr.write("--policy takes one value: none\n")
            return 2
        no_policy = True
        del arguments[at : at + 2]
    usable = (len(arguments) == 1 and arguments[0] in ENTRIES) or (
        len(arguments) == 2 and arguments[0] == "imo-proposal" and arguments[1] in proposals
    )
    if not usable:
        sys.stderr.write(__doc__ or "")
        sys.stderr.write("\nentries: " + ", ".join(ENTRIES) + "\n")
        sys.stderr.write("proposals, for imo-proposal: " + ", ".join(proposals) + "\n")
        return 2
    entry = arguments[0]

    if CASE.exists():
        number = 1
        while (USER / f"my_simulation_{number}").exists():
            number += 1
        CASE.rename(USER / f"my_simulation_{number}")
        print(f"moved the earlier case to simulations/user/my_simulation_{number}")

    source = ENTRIES[entry]
    if source is None:
        if no_policy:
            sys.stderr.write(f"{entry} has no deck to copy: write it without a policy, as its full prompt says\n")
            return 2
        if run:
            sys.stderr.write(f"{entry} has no deck to copy: --run is for a template left unchanged\n")
            return 2
        (CASE / "includes").mkdir(parents=True)
        print(f"{entry}: its full prompt gives every file; made an empty simulations/user/my_simulation/includes/")
        print("write my_simulation.nav and its includes as the entry's full prompt says")
        return 0

    folder, deck = source
    shutil.copytree(ROOT / folder, CASE, ignore=OUTPUTS)
    # keep the entry's deck, under the case's name; drop the folder's other decks
    for path in list(CASE.glob("*.nav")) + list(CASE.glob("*.unc")):
        if path.stem == deck:
            path.rename(CASE / f"my_simulation{path.suffix}")
        else:
            path.unlink()
    nav = CASE / "my_simulation.nav"
    text = nav.read_text(encoding="utf-8")
    if "%GRID%" in text:
        nav.write_text(text.replace("%GRID%", "coarse"), encoding="utf-8")
        print("fixed my_simulation.nav to the coarse time grid (my_simulation.unc keeps %GRID% for Horizon)")
    # Lantern names a run after its results file: the catalogue's entry for the deck follows the new name
    plots = CASE / "plots.yaml"
    if plots.exists():
        catalogue = plots.read_text(encoding="utf-8")
        if f"  {deck}:" in catalogue:
            plots.write_text(catalogue.replace(f"  {deck}:", "  my_simulation:"), encoding="utf-8")
    # the deck the case started from, for _check_deck.py to point at when a file will not parse
    (CASE / "started_from.txt").write_text(f"{folder}\n{deck}.nav\n", encoding="utf-8")
    print(f"{entry}: copied {folder}/{deck}.nav to simulations/user/my_simulation/my_simulation.nav")
    if len(arguments) == 2 and arguments[1] != "mepc_85_3_8":
        proposal = PROPOSALS / f"{arguments[1]}.inc"
        shutil.copyfile(proposal, CASE / "includes" / "imo_proposal.inc")
        print(f"replaced includes/imo_proposal.inc with a copy of simulations/scenarios/0_includes/{proposal.name}")
    if no_policy:
        remove_policies()
    if (CASE / "my_simulation.unc").exists():
        print("its levers deck is my_simulation.unc")
    else:
        print("it has no levers deck: write my_simulation.unc and includes/levers.inc before a comparison or a Horizon study, as colab-rules.md and horizon-rules.md say")
    if run:
        return check_run_read()
    print_map()
    print("the case is copied and named: change only what the case sheet changes (its .inc files; for a part it removes,"
          " also delete that part's files and the .nav lines that load them), and never copy, rename or move its files")
    return 0


def split_items(text: str) -> list[tuple[bool, list[str]]]:
    """Split a deck file into its top-level items, each with whether it is a policy node.

    Comment lines and blank lines are items of their own, never a policy; a node
    runs from its first line to the line that closes its braces.
    """
    items: list[tuple[bool, list[str]]] = []
    depth = 0
    for line in text.splitlines(keepends=True):
        code = line.split("#", 1)[0]
        if depth == 0:
            items.append((bool(POLICY.match(code.strip())), [line]))
        else:
            items[-1][1].append(line)
        depth += code.count("{") - code.count("}")
    return items


def remove_policies() -> None:
    """Take every policy out of the case's .nav and .unc, and out of the files they include; delete the files left unused."""
    dropped: set[Path] = set()
    for deck in (CASE / "my_simulation.nav", CASE / "my_simulation.unc"):
        if not deck.exists():
            continue
        kept = []
        for line in deck.read_text(encoding="utf-8").splitlines(keepends=True):
            code = line.split("#", 1)[0].strip()
            if code == "Load DefaultRegulation":
                print(f"{deck.name}: deleted Load DefaultRegulation")
                continue
            match = re.match(r'^Include\s+"([^"]+)"$', code)
            if match:
                files = sorted(CASE.glob(TOKEN.sub("*", match.group(1))))
                if files and all(strip_policies(path) for path in files):
                    print(f"{deck.name}: deleted {code}: it holds only policies and their data")
                    dropped.update(files)
                    continue
            kept.append(line)
        deck.write_text("".join(kept), encoding="utf-8")
    included = set()
    for deck in (CASE / "my_simulation.nav", CASE / "my_simulation.unc"):
        if deck.exists():
            for pattern in re.findall(r'^\s*Include\s+"([^"]+)"', deck.read_text(encoding="utf-8"), re.M):
                included.update(CASE.glob(TOKEN.sub("*", pattern)))
    for path in sorted(dropped - included):
        path.unlink()
        print(f"deleted {path.relative_to(CASE).as_posix()}: nothing includes it now")


def strip_policies(path: Path) -> bool:
    """Return whether a file holds only policies and data (forecasts, variables); delete the policies of a file that holds more."""
    items = split_items(path.read_text(encoding="utf-8"))
    nodes = [(policy, lines) for policy, lines in items if lines[0].split("#", 1)[0].strip()]
    if not any(policy for policy, _ in nodes):
        return False
    if all(policy or DATA.match(lines[0]) for policy, lines in nodes):
        return True
    path.write_text("".join("".join(lines) for policy, lines in items if not policy), encoding="utf-8")
    print(f"includes/{path.name}: deleted its Regulation and Levy blocks")
    return False


def check_run_read() -> int:
    """Check the case's deck, run it and read the run, as colab-rules.md's step 4 does."""
    nav = "simulations/user/my_simulation/my_simulation.nav"
    for command in (
        ["docs/notebooks/notebook_5/_check_deck.py"],
        ["-m", "navigate", nav, "-d", "./assumptions"],
        ["docs/notebooks/notebook_5/_report.py", nav],
    ):
        sys.stdout.flush()
        code = subprocess.run([sys.executable, *command], cwd=ROOT).returncode
        if code:
            return code
    return 0


def summary(path: Path) -> str:
    """Return a file's first comment line, without its marks: what the file holds."""
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip("#-= \t")
        if line.startswith("#") and text and not text.startswith("SPDX"):
            return text[:110]
    return "(no comment)"


def print_map() -> None:
    """Print what each of the case's include files holds, one line each."""
    files = sorted((CASE / "includes").glob("*.inc"))
    if not files:
        return
    print("what each include file holds (open only those the case sheet changes):")
    width = max(len(path.name) for path in files)
    for path in files:
        print(f"  {path.name:<{width}}  {summary(path)}")


if __name__ == "__main__":
    sys.exit(main())
