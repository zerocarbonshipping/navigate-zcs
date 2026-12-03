# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Compare a rebuilt deck's results with its reference, as the prompt bank's tests do.

    python docs/notebooks/notebook_5/_compare_runs.py BUILT.parquet REFERENCE.parquet

Prints the headline numbers of both runs and their difference: well-to-wake
emissions in the first and last year and summed over the years, energy in the
first and last year, the share of alternative fuels and the top three fuels in
the last year. A rebuild passes when every difference is within 0.2 %. With
one file, it prints that run's numbers alone.
"""

from __future__ import annotations

import sys

import polars as pl

FOSSIL = {"fossil_fuel_oil", "liquefied_natural_gas"}
TOLERANCE = 0.2  # %


def headline(path: str) -> dict[str, float | str]:
    """Return a run's headline numbers."""
    results = pl.read_parquet(path).filter(pl.col("kind") == "global")
    wtw = results.filter(pl.col("attribute") == "total_equivalent_wtw").sort("date")
    years = wtw["date"].dt.year().to_list()
    values = wtw["value"].to_list()
    # a step counts for the years until the next one, the last step for one year
    weights = [b - a for a, b in zip(years, years[1:], strict=False)] + [1]
    energy = results.filter(pl.col("attribute") == "consumed_energy")
    first = energy.filter(pl.col("date") == energy["date"].min())
    last = energy.filter(pl.col("date") == energy["date"].max())
    total = last["value"].sum()
    alternative = last.filter(~pl.col("key1").is_in(list(FOSSIL)))["value"].sum()
    top = last.sort("value", descending=True).head(3)
    return {
        "WTW emissions, first year (kt)": values[0] / 1e3,
        "WTW emissions, last year (kt)": values[-1] / 1e3,
        "WTW emissions, summed (kt)": sum(v * w for v, w in zip(values, weights, strict=True)) / 1e3,
        "energy, first year (PJ)": first["value"].sum() / 1e6,
        "energy, last year (PJ)": total / 1e6,
        "alternative fuels, last year (%)": 100 * alternative / total if total else 0.0,
        "top fuels, last year": ", ".join(
            f"{fuel} {100 * value / total:.1f}%" for fuel, value in zip(top["key1"], top["value"], strict=True)
        ),
    }


def main() -> int:
    """Print the comparison; exit 1 when a rebuild is outside the tolerance."""
    runs = [headline(path) for path in sys.argv[1:3]]
    failed = False
    for name, value in runs[0].items():
        if len(runs) == 1:
            print(f"{name}: {value:,.2f}" if isinstance(value, float) else f"{name}: {value}")
            continue
        reference = runs[1][name]
        if isinstance(value, float) and isinstance(reference, float):
            difference = 100 * (value - reference) / reference if reference else 0.0
            # a share is compared in percentage points, the rest relatively
            if name.endswith("(%)"):
                difference = value - reference
            failed |= abs(difference) > TOLERANCE
            print(f"{name}: {value:,.2f} vs {reference:,.2f} ({difference:+.3f})")
        else:
            print(f"{name}:\n  built     {value}\n  reference {reference}")
    if len(runs) == 2:
        print("PASS: within 0.2 %" if not failed else "FAIL: a difference exceeds 0.2 %")
    return int(failed)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    sys.exit(main())
