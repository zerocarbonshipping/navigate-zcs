# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Print what a deck-building assistant reports about a run, from its log and results.

    python docs/notebooks/notebook_5/_report.py DECK.nav [YEAR ...]

Reads DECK.log and DECK.parquet next to the deck, or in the logs/ and parquets/
folders beside it, where a run with --set writes them, and prints: whether the run completed, the warning and error
counts of the log summary and its distinct warnings, the years whose bunkering
did not converge; then, for the first year, 2030, 2040 and the last (or the
YEARs given), the fleet's well-to-wake emissions, the energy by fuel and the
share of alternative fuels, the ships of each design, and the fuel conversions.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import polars as pl

FOSSIL = {"fossil_fuel_oil", "liquefied_natural_gas"}


def read_log(path: Path) -> None:
    """Print the run's state from its log, read from the end where the summary is."""
    if not path.exists():
        print(f"no log at {path}")
        return
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    print("completed:", any("Simulation completed successfully" in line for line in lines))
    # the summary's table follows its last "Log summary" line; a list of the distinct warnings may follow the table
    start = max((i for i, line in enumerate(lines) if "Log summary" in line), default=len(lines))
    for level in ("WARNING", "ERROR"):
        count = next((line.split("|")[2].strip() for line in lines[start:] if re.match(rf"\|\s*{level}\s*\|", line)), "?")
        print(f"{level.lower()}s: {count}")
    warnings = dict.fromkeys(re.sub(r"^\S+ \[WARNING\] ", "", line) for line in lines if "[WARNING]" in line)
    for warning in list(warnings)[:10]:
        print("  warning:", warning[:200])
    if len(warnings) > 10:
        print(f"  ... and {len(warnings) - 10} more distinct warnings")
    date, failures = None, []
    for line in lines:
        found = re.search(r"current date: (\d{4})", line)
        if found:
            date = found[1]
        if "convergence status: Failure" in line:
            failures.append(date)
    print("convergence failures:", ", ".join(dict.fromkeys(str(year) for year in failures)) or "none")


def read_results(path: Path, asked: list[int]) -> None:
    """Print the headline results in the report years."""
    results = pl.read_parquet(path).with_columns(year=pl.col("date").dt.year())
    present = sorted(results["year"].unique().to_list())
    years = [year for year in (asked or [present[0], 2030, 2040, present[-1]]) if year in present]
    years = list(dict.fromkeys(years))

    wtw = results.filter(pl.col("kind") == "global", pl.col("attribute") == "total_equivalent_wtw").sort("year")
    values = dict(zip(wtw["year"].to_list(), wtw["value"].to_list(), strict=True))
    steps = list(values)
    # a step counts for the years until the next one, the last step for one year
    weights = [b - a for a, b in zip(steps, steps[1:], strict=False)] + [1]
    print("\nwell-to-wake emissions, kt CO2e a year:")
    for year in years:
        print(f"  {year}: {values[year] / 1e3:,.0f}")
    print(f"  summed over {steps[0]}-{steps[-1]}: {sum(values[y] * w for y, w in zip(steps, weights, strict=True)) / 1e3:,.0f}")

    energy = results.filter(pl.col("kind") == "global", pl.col("attribute") == "consumed_energy")
    print("\nenergy by fuel, PJ a year (alternative = all but fuel oil and LNG):")
    for year in years:
        rows = energy.filter(pl.col("year") == year, pl.col("value") > 0).sort("value", descending=True)
        total = rows["value"].sum()
        alternative = rows.filter(~pl.col("key1").is_in(list(FOSSIL)))["value"].sum()
        fuels = ", ".join(f"{fuel} {value / 1e6:,.1f}" for fuel, value in zip(rows["key1"], rows["value"], strict=True))
        print(f"  {year}: total {total / 1e6:,.1f}; alternative {100 * alternative / total if total else 0:.1f} %; {fuels}")

    ships = results.filter(pl.col("kind") == "fleet", pl.col("attribute") == "existing_vessels")
    print("\nships of each design, by fleet:")
    for year in years:
        rows = ships.filter(pl.col("year") == year, pl.col("value") >= 0.5).sort("node", "key1")
        fleets: dict[str, list[str]] = {}
        for node, design, value in zip(rows["node"], rows["key1"], rows["value"], strict=True):
            fleets.setdefault(node, []).append(f"{design.removeprefix(node + '_')} {value:,.0f}")
        print(f"  {year}: " + "; ".join(f"{node}: {', '.join(designs)}" for node, designs in fleets.items()))

    conversions = (results.filter(pl.col("kind") == "fleet", pl.col("attribute") == "fuel_conversions")
                   .group_by("key1", "key2").agg(pl.col("value").sum()).filter(pl.col("value") >= 0.5)
                   .sort("value", descending=True))
    print("\nfuel conversions over the run:",
          "; ".join(f"{a} -> {b} {v:,.0f}" for a, b, v in
                    zip(conversions["key1"], conversions["key2"], conversions["value"], strict=True)) or "none")


def main() -> int:
    """Print the report; return 2 on a wrong call."""
    if len(sys.argv) < 2:
        sys.stderr.write(__doc__ or "")
        return 2
    deck = Path(sys.argv[1])
    years = [int(year) for year in sys.argv[2:]]
    read_log(run_file(deck, ".log", "logs"))
    read_results(run_file(deck, ".parquet", "parquets"), years)
    return 0


def run_file(deck: Path, suffix: str, folder: str) -> Path:
    """The run's log or results file: next to the deck, or, for a run with --set, in logs/ or parquets/ beside it."""
    beside = deck.with_suffix(suffix)
    return beside if beside.exists() else deck.parent / folder / (deck.stem + suffix)


if __name__ == "__main__":
    sys.exit(main())
