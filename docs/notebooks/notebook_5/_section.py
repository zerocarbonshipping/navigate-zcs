# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Print one section of building-a-deck.md, short enough to read whole in a cell's output.

    python docs/notebooks/notebook_5/_section.py               # list the sections
    python docs/notebooks/notebook_5/_section.py "Deck rules"  # print that section

The heading is matched without regard to case, on any part of it; the section runs
to the next heading of the same or a higher level.
"""

from __future__ import annotations

import sys
from pathlib import Path

GUIDE = Path(__file__).resolve().parent / "building-a-deck.md"


def main() -> int:
    lines = GUIDE.read_text(encoding="utf-8").splitlines()
    headings = [(i, len(line) - len(line.lstrip("#"))) for i, line in enumerate(lines) if line.startswith("## ") or line.startswith("### ")]
    if len(sys.argv) == 1:
        for i, level in headings:
            print(("  " if level == 3 else "") + lines[i].lstrip("# "))
        return 0
    wanted = " ".join(sys.argv[1:]).lower()
    found = [(i, level) for i, level in headings if wanted in lines[i].lower()]
    if not found:
        print(f"no section matches '{wanted}'; the sections:")
        for i, level in headings:
            print(("  " if level == 3 else "") + lines[i].lstrip("# "))
        return 1
    start, level = found[0]
    end = next((i for i, other in headings if i > start and other <= level), len(lines))
    print("\n".join(lines[start:end]).rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
