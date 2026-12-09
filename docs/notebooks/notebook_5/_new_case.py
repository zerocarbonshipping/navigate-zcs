# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Start a case in simulations/user/my_simulation from the deck of a prompt bank entry.

    python docs/notebooks/notebook_5/_new_case.py ENTRY

ENTRY is the bank entry the case follows, as prompt-bank.md marks it
(<!-- bank:ENTRY -->): copper, gulf-china, world-fleet, rhine, ... The script

- moves a case already in my_simulation to my_simulation_1 (or the next free number);
- copies the entry's working deck into my_simulation, without the outputs of
  earlier runs, and names it my_simulation.nav (and its levers deck
  my_simulation.unc); Session 2's deck is fixed to its coarse time grid, so that
  the .nav runs without --set;
- for an entry whose full prompt gives every file (rhine, norway, caribbean),
  makes an empty my_simulation/includes/ instead;
- prints what it did.

Run it from the repository root, once the case sheet is approved.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
USER = ROOT / "simulations" / "user"
CASE = USER / "my_simulation"

SESSION_1 = ("docs/notebooks/notebook_1/copper_trade", "copper_trade")
SESSION_2 = ("docs/notebooks/notebook_2/global_case", "basecase_mid_regulation")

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
    "world-fleet": SESSION_2,
    "other-regulation": SESSION_2,
    "cost-of-waiting": SESSION_2,
    "world-simplified": SESSION_2,
    "business-as-usual": ("docs/notebooks/notebook_2/global_case", "business_as_usual"),
    "rhine": None,
    "norway": None,
    "caribbean": None,
}

# what earlier runs leave in a deck's folder
OUTPUTS = shutil.ignore_patterns("*.parquet", "*.log", "*.prof", "*.lp", "plots", "parquets", "logs", "study*", "levers.hor", "levers_test.hor", "__pycache__")


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in ENTRIES:
        sys.stderr.write(__doc__ or "")
        sys.stderr.write("\nentries: " + ", ".join(ENTRIES) + "\n")
        return 2
    entry = sys.argv[1]

    if CASE.exists():
        number = 1
        while (USER / f"my_simulation_{number}").exists():
            number += 1
        CASE.rename(USER / f"my_simulation_{number}")
        print(f"moved the earlier case to simulations/user/my_simulation_{number}")

    source = ENTRIES[entry]
    if source is None:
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
    print(f"{entry}: copied {folder}/{deck}.nav to simulations/user/my_simulation/my_simulation.nav")
    if (CASE / "my_simulation.unc").exists():
        print("its levers deck is my_simulation.unc")
    else:
        print("it has no levers deck: write my_simulation.unc and includes/levers.inc before the Horizon study, as colab-rules.md says")
    print("the case is copied and named: change only its .inc files, and never copy, rename or move its files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
