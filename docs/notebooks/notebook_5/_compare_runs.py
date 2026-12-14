# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Compare a rebuilt deck's results with its reference, as the prompt bank's tests do.

    python docs/notebooks/notebook_5/_compare_runs.py BUILT.parquet REFERENCE.parquet [--regulation NAME]
    python docs/notebooks/notebook_5/_compare_runs.py WITH.parquet WITHOUT.parquet --policy

With --policy (a run with a policy against the same deck without it) it prints the
differences only, with no PASS or FAIL: they are the policy's effect.

Prints the headline numbers of both runs and their difference: well-to-wake
emissions in the first and last year and summed over the years, energy in the
first and last year, the share of alternative fuels and the top three fuels in
the last year. With --regulation, also each vessel's threshold and compliance
under that Regulation in the first year, 2030 and the last year: the check for
a regulation that is tracked only and moves no other number. A rebuild passes
when every difference is within 0.2 %. With one file, it prints that run's
numbers alone.
"""

from __future__ import annotations

import sys

import polars as pl

FOSSIL = {"fossil_fuel_oil", "liquefied_natural_gas"}
TOLERANCE = 0.2  # %


def headline(path: str, regulation: str | None) -> dict[str, float | str]:
    """Return a run's headline numbers, and the regulation's per vessel when one is named."""
    everything = pl.read_parquet(path)
    results = everything.filter(pl.col("kind") == "global")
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
    numbers: dict[str, float | str] = {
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
    if regulation:
        rows = everything.filter(
            (pl.col("kind") == "regulation")
            & (pl.col("node") == regulation)
            & pl.col("attribute").is_in(["vessel_threshold", "vessel_compliance"])
            & pl.col("value").is_not_null()
        )
        if rows.is_empty():
            sys.exit(f"{path}: no vessel_threshold or vessel_compliance for a Regulation named {regulation}")
        dates = sorted(rows["date"].unique().to_list())
        chosen = [dates[0], *[d for d in dates if d.year == 2030][:1], dates[-1]]
        for row in rows.filter(pl.col("date").is_in(chosen)).sort(["attribute", "key1", "date"]).iter_rows(named=True):
            numbers[f"{regulation} {row['attribute']}, {row['key1']}, {row['date'].year}"] = float(row["value"])
    return numbers


def main(paths: list[str], regulation: str | None, policy: bool) -> int:
    """Print the comparison; exit 1 when a rebuild is outside the tolerance."""
    runs = [headline(path, regulation) for path in paths]
    failed = False
    for name, value in runs[0].items():
        if len(runs) == 1:
            print(f"{name}: {value:,.2f}" if isinstance(value, float) else f"{name}: {value}")
            continue
        if name not in runs[1]:
            failed = True
            print(f"{name}: {value:,.2f}, missing in the reference" if isinstance(value, float) else name)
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
    if len(runs) == 2 and not policy:
        for name in runs[1].keys() - runs[0].keys():
            failed = True
            print(f"{name}: missing in the built run")
        print("PASS: within 0.2 %" if not failed else "FAIL: a difference exceeds 0.2 %")
    return 0 if policy else int(failed)


if __name__ == "__main__":
    arguments = sys.argv[1:]
    name = None
    if "--regulation" in arguments:
        index = arguments.index("--regulation")
        if index + 1 >= len(arguments):
            sys.exit(__doc__)
        name = arguments[index + 1]
        del arguments[index : index + 2]
    policy = "--policy" in arguments
    if policy:
        arguments.remove("--policy")
    if len(arguments) not in (1, 2) or (policy and (name or len(arguments) != 2)):
        sys.exit(__doc__)
    sys.exit(main(arguments, name, policy))
