# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Print one section of building-a-deck.md, building-a-regulation.md or a bank, short enough to read whole in a cell's output.

    python docs/notebooks/notebook_5/_section.py                  # list the guide's sections
    python docs/notebooks/notebook_5/_section.py "Deck rules"     # print that section
    python docs/notebooks/notebook_5/_section.py --bank Index     # the prompt bank's index
    python docs/notebooks/notebook_5/_section.py --bank copper    # one entry, by its name in <!-- bank:copper -->
    python docs/notebooks/notebook_5/_section.py --regulation    # building-a-regulation.md: its opening rules, its sections
    python docs/notebooks/notebook_5/_section.py --regulation "Design choices"
    python docs/notebooks/notebook_5/_section.py --regbank reg-eu-ets   # a regulation bank entry (--bank finds it too)

The heading is matched without regard to case, on any part of it; the section runs
to the next heading of the same or a higher level. A bank entry is matched by its
name first, then by its heading.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUIDE = HERE / "building-a-deck.md"
BANK = HERE / "prompt-bank.md"
REGULATION = HERE / "building-a-regulation.md"
REGULATION_BANK = HERE / "regulation-bank.md"


def entry(lines: list[str], name: str) -> list[str] | None:
    """Return a bank entry, from its heading to its closing marker, or None."""
    opening = f"<!-- bank:{name} -->"
    if opening not in lines:
        return None
    start = lines.index(opening)
    if start > 0 and lines[start - 1].startswith("### "):
        start -= 1
    end = lines.index(f"<!-- /bank:{name} -->", start)
    return lines[start : end + 1]


def main() -> int:
    arguments = sys.argv[1:]
    files = {"--bank": BANK, "--regulation": REGULATION, "--regbank": REGULATION_BANK}
    source = files.get(arguments[0], GUIDE) if arguments else GUIDE
    if arguments[:1] and arguments[0] in files:
        arguments = arguments[1:]
    # a regulation entry asked from the prompt bank is in the regulation bank
    if source == BANK and arguments[:1] and arguments[0].startswith("reg-"):
        source = REGULATION_BANK
    bank = source in (BANK, REGULATION_BANK)
    lines = source.read_text(encoding="utf-8").splitlines()
    headings = [(i, len(line) - len(line.lstrip("#"))) for i, line in enumerate(lines) if line.startswith(("## ", "### "))]
    if not arguments:
        if source == REGULATION:  # its opening rules come before the first section
            first = headings[0][0] if headings else len(lines)
            start = next(i for i, line in enumerate(lines) if line.startswith("# "))
            print("\n".join(lines[start:first]).rstrip() + "\n\nIts sections:")
        for i, level in headings:
            print(("  " if level == 3 else "") + lines[i].lstrip("# "))
        return 0
    wanted = " ".join(arguments)
    if bank and (found_entry := entry(lines, wanted)):
        print("\n".join(found_entry).rstrip())
        return 0
    found = [(i, level) for i, level in headings if wanted.lower() in lines[i].lower()]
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
