# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Render the simulation suite's report of one side against another, in Markdown.

A side is the runs of one checkout or label, one per tier. For each tier both
sides ran, the report compares side B with side A deck by deck, on the dates both
runs have, and shows how far each deck changed: in its indicators
(indicators.py), in every series and in run time. It decides nothing.

An extensive quantity, one that adds up such as an energy or a count of vessels,
is 0 where the results file leaves its series out, as the file leaves out a
series that is 0 throughout. An intensive one, such as a price or a speed, has
no value there: it is compared only where both sides have a value, and a series
written on one side only is listed as such.
"""

from __future__ import annotations

import functools
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

# sibling modules: the suite runs as a script, so this folder is first on sys.path
from indicators import INDICATORS, PROBED, Results, is_extensive
from manifest import deck_status, is_clean, same_checkout
from navigate.output.results_writer import LABELS, METADATA_KEY
from navigate.util.dates import dates_to_years
from navigate.util.numeric import step_lengths

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from manifest import DeckRecord, Manifest

# a series whose peak is below this share of the largest series of its unit is
# too small to rank by its relative change
RELEVANCE = 1e-6

# the results file holds about seven significant digits, so a change below this
# share of a series' peak is within its precision
PRECISION = 1e-6

TOP_CHANGES = 20

FILTER_RULE = (
    f"A series below {RELEVANCE:.0e} of the largest series of its unit, or a change "
    f"below {PRECISION:.0e} of the series' peak, the precision of the results "
    "file, is left out."
)

# whether the runs of two decks can be compared
type State = Literal["not run", "no common date", "comparable"]


@dataclass(frozen=True)
class Run:
    """One side's run of a tier: its folder and its manifest."""

    folder: Path
    manifest: Manifest

    def record(self, deck: str) -> DeckRecord | None:
        return self.manifest["decks"].get(deck)

    def ran(self, deck: str) -> bool:
        record = self.record(deck)
        return record is not None and deck_status(record) == "ok"

    def results(self, deck: str) -> Results:
        return _read_results(self.folder / f"{deck}.parquet")


@dataclass(frozen=True)
class Side:
    """One side of the report: its name and its run of each tier."""

    name: str
    runs: dict[str, Run]
    # the tiers whose manifest an older suite wrote
    unreadable: list[str]


@dataclass(frozen=True)
class IndicatorChanges:
    """A deck's indicator changes: a table row per indicator, and notes on the rest."""

    rows: list[list[str]]
    notes: list[str]

    @property
    def empty(self) -> bool:
        return not self.rows and not self.notes


@dataclass(frozen=True)
class SeriesChanges:
    """A deck's series that changed, are defined on one side only, or changed unit."""

    changed: pd.DataFrame
    gapped: pd.DataFrame
    one_sided: pd.DataFrame
    unit_changes: dict[str, tuple[str, str]]
    # the series written on both sides
    compared: int

    @property
    def empty(self) -> bool:
        frames = (self.changed, self.gapped, self.one_sided)
        return all(frame.empty for frame in frames) and not self.unit_changes


@dataclass(frozen=True)
class TierComparison:
    """A tier's runs on both sides and how each deck changed between them."""

    a: Run
    b: Run
    # every deck of either run
    states: dict[str, State]
    inputs_differ: list[str]
    # every deck compared
    indicators: dict[str, IndicatorChanges]
    series: dict[str, SeriesChanges]
    # the total over the decks compared, A and B
    wall_times: tuple[float, float]


def render(a: Side, b: Side) -> str:
    """Return the report of side B against side A."""
    lines = [f"# Simulation suite: B `{b.name}` against A `{a.name}`", ""]

    for label, side in (("A", a), ("B", b)):
        for tier in side.unreadable:
            lines += [
                f"{label}'s {tier} run has a manifest an older suite wrote, so it is "
                "left out; run the tier again.",
                "",
            ]

    # the probe has a section of its own
    for tier in ("quick", "large"):
        if tier in a.runs and tier in b.runs:
            lines += _tier_section(tier, a, b)
        elif tier in a.runs or tier in b.runs:
            label = "A" if tier in a.runs else "B"
            lines += [f"The {tier} tier ran on {label} only.", ""]

    lines += _probe_section(a, b)

    return "\n".join(lines)


@functools.cache
def _read_results(path: Path) -> Results:
    table = pq.read_table(path)
    metadata = json.loads(table.schema.metadata[METADATA_KEY])

    labels = list(LABELS)
    frame = table.to_pandas()
    frame[labels] = frame[labels].fillna("")
    series = frame.set_index([*labels, "date"])["value"].unstack("date")

    return Results(series.astype(float), metadata["units"])


# tier -----------------------------------------------------------------------------


def _tier_section(tier: str, a: Side, b: Side) -> list[str]:
    """Return the sections comparing one tier's runs."""
    comparison = _compare(a.runs[tier], b.runs[tier])

    lines = [f"## Tier {tier}", ""]
    lines += _stale_notes(tier, a, b)
    lines += _summary_section(comparison)
    lines += _runs_section(comparison.a, comparison.b)
    lines += _status_section(comparison)
    lines += _indicators_section(comparison.indicators)
    lines += _series_section(comparison.series)
    lines += _run_time_section(comparison)
    lines += _pairs_section(comparison.b)

    return lines


def _compare(a: Run, b: Run) -> TierComparison:
    """Compare two runs of a tier deck by deck."""
    decks = sorted(a.manifest["decks"].keys() | b.manifest["decks"].keys())
    states = {deck: _state(a, deck, b, deck) for deck in decks}
    compared = [deck for deck in decks if states[deck] == "comparable"]

    indicators = {}
    series = {}

    for deck in compared:
        results_a, results_b = a.results(deck), b.results(deck)
        indicators[deck] = _indicator_changes(results_a, results_b)
        series[deck] = _series_changes(results_a, results_b)

    return TierComparison(
        a=a,
        b=b,
        states=states,
        inputs_differ=[deck for deck in decks if _inputs_differ(deck, a, b)],
        indicators=indicators,
        series=series,
        wall_times=(_total_wall_time(a, compared), _total_wall_time(b, compared)),
    )


def _stale_notes(tier: str, a: Side, b: Side) -> list[str]:
    """Flag a side whose run of the tier was made on other code than its newest."""
    notes = []

    for label, side in (("A", a), ("B", b)):
        newest = max(side.runs.items(), key=lambda item: item[1].manifest["started"])
        newest_tier, newest_run = newest
        manifest = side.runs[tier].manifest

        if same_checkout(manifest, newest_run.manifest):
            continue

        made_at = _describe_checkout(manifest)
        newest_made_at = _describe_checkout(newest_run.manifest)
        notes.append(
            f"- {label}'s {tier} run was made at {made_at}, its newest run "
            f"({newest_tier}) at {newest_made_at}: the {tier} run may be stale."
        )

    return [*notes, ""] if notes else []


def _summary_section(comparison: TierComparison) -> list[str]:
    decks = list(comparison.states)
    compared = list(comparison.indicators)
    not_compared = [deck for deck in decks if deck not in comparison.indicators]
    indicators_changed = _changed_decks(comparison.indicators)
    series_changed = _changed_decks(comparison.series)
    a, b = comparison.a.manifest, comparison.b.manifest

    lines = [
        "### Summary",
        "",
        f"- Decks compared: {len(compared)} of {len(decks)}"
        + (f"; not compared: {_names(not_compared)}." if not_compared else "."),
        f"- Decks whose inputs differ: {_count_names(comparison.inputs_differ)}",
        "- Decks whose indicators changed in value, unit or keys written: "
        + _count_names(indicators_changed),
        "- Decks whose series changed in value, unit or series written: "
        + _count_names(series_changed),
    ]

    if compared:
        lines.append(f"- Total wall time B/A: {_ratio(*comparison.wall_times)}")

    if a["machine"] != b["machine"]:
        lines.append("- Machines differ: time ratios are not comparable.")

    if a["assumptions_hash"] != b["assumptions_hash"]:
        lines.append("- The assumptions library differs: any deck may change.")

    if a["params"] != b["params"]:
        lines.append("- The tier's params differ: any deck may change.")

    return [*lines, ""]


def _changed_decks(
    changes: Mapping[str, IndicatorChanges | SeriesChanges],
) -> list[str]:
    return [deck for deck, deck_changes in changes.items() if not deck_changes.empty]


def _runs_section(a: Run, b: Run) -> list[str]:
    """Return the table describing the two runs side by side."""
    described_a, described_b = _description(a.manifest), _description(b.manifest)
    rows = [[label, value, described_b[label]] for label, value in described_a.items()]

    return ["### Runs", "", *_table(["", "A", "B"], rows), ""]


def _description(manifest: Manifest) -> dict[str, str]:
    machine = manifest["machine"]
    versions = manifest["versions"]

    return {
        "commit": manifest["start"]["commit"][:12],
        "branch": manifest["branch"],
        "uncommitted changes": "no" if is_clean(manifest) else "yes",
        "started": manifest["started"],
        "machine": f"{machine['hostname']}, {machine['cpu']}, {machine['cores']} cores",
        "solver threads": str(manifest["threads"]),
        "params": _params(manifest["params"]),
        "navigate, highspy, python": ", ".join(
            (versions["navigate"], versions["highspy"], versions["python"])
        ),
        "assumptions library": manifest["assumptions_hash"][:12],
    }


def _status_section(comparison: TierComparison) -> list[str]:
    """Return each deck's run status on each side and whether its inputs differ."""
    a, b = comparison.a, comparison.b
    rows = []
    failures = []

    for deck in comparison.states:
        record_a, record_b = a.record(deck), b.record(deck)
        inputs = "differ" if deck in comparison.inputs_differ else ""

        rows.append([deck, _status(record_a), _status(record_b), inputs])

        for label, record in (("A", record_a), ("B", record_b)):
            if record and deck_status(record) != "ok":
                failures.append((f"{deck} on {label}", record.get("log_tail", [])))

    undated = [
        deck for deck, state in comparison.states.items() if state == "no common date"
    ]
    lines = [
        "A deck is compared where it ran on both sides. Where its inputs differ, "
        "its results are expected to change.",
        "",
        *_table(["deck", "A", "B", "inputs"], rows),
        "",
    ]

    if undated:
        lines += [f"No date in common, so not compared: {_names(undated)}.", ""]

    for title, tail in failures:
        lines += [f"<details><summary>{title}: end of the log</summary>", ""]
        lines += ["```", *tail, "```", "", "</details>", ""]

    return lines


def _status(record: DeckRecord | None) -> str:
    if record is None:
        return "not run"

    status = deck_status(record)

    if status == "failed":
        return f"failed (exit {record['exit_code']})"

    return status


def _inputs_differ(deck: str, a: Run, b: Run) -> bool:
    record_a, record_b = a.record(deck), b.record(deck)

    if record_a is None or record_b is None:
        return False

    return record_a["input_hash"] != record_b["input_hash"]


# indicators -----------------------------------------------------------------------


def _indicators_section(changes: dict[str, IndicatorChanges]) -> list[str]:
    """Return the indicator changes of each deck, decks without any listed."""
    lines = [
        "### Indicators",
        "",
        "The largest change of each indicator over its keys and the dates both runs "
        "have, and the largest relative to the peak of its key's series on either "
        f"side. {FILTER_RULE}",
        "",
    ]
    blocks = {
        deck: _indicator_block(deck_changes) for deck, deck_changes in changes.items()
    }

    return lines + _blocks(blocks, "No indicator changed")


def _indicator_changes(results_a: Results, results_b: Results) -> IndicatorChanges:
    """Return how each indicator changed from A to B."""
    rows = []
    notes = []

    for indicator in INDICATORS:
        attributes = [name for name in (indicator.attribute, indicator.weight) if name]
        unit_changes = _unit_changes(attributes, results_a.units, results_b.units)

        if unit_changes:
            notes.append(
                f"- {indicator.name}: unit changed, {_describe_units(unit_changes)}"
            )
            continue

        values_a = results_a.indicators[indicator]
        values_b = results_b.indicators[indicator]
        units = pd.Series(indicator.unit, index=values_a.index.union(values_b.index))

        changes = _changes(values_a, values_b, units)
        changed = changes[_changed(changes)]

        if not changed.empty:
            largest = changed.loc[changed["change"].abs().idxmax()]
            steepest = changed.loc[changed["relative"].idxmax()]
            rows.append(
                [
                    indicator.name,
                    indicator.unit,
                    _signed(largest["change"]),
                    _at(largest.name, largest["date"]),
                    _percent(steepest["relative"]),
                    _at(steepest.name, steepest["date"]),
                ]
            )

        notes += [f"- {indicator.name}: {note}" for note in _key_notes(changes)]

    return IndicatorChanges(rows, notes)


def _indicator_block(changes: IndicatorChanges) -> list[str]:
    """Return the table of a deck's indicator changes and the notes on the rest."""
    lines = []

    if changes.rows:
        header = [
            "indicator",
            "unit",
            "largest change",
            "at",
            "relative",
            "relative at",
        ]
        lines += [*_table(header, changes.rows), ""]

    if changes.notes:
        lines += [*changes.notes, ""]

    return lines


def _key_notes(changes: pd.DataFrame) -> list[str]:
    """Return a note on each key written on one side only or defined at other dates."""
    notes = []
    relevant = changes[changes["relevant"]]

    for key, row in relevant[relevant["only"] != ""].iterrows():
        notes.append(f"{key} written on {row['only']} only")

    for key, row in relevant[_gapped(relevant)].iterrows():
        first = (
            f"{row['gap_date']} (A {_number(row['gap_a'])}, B {_number(row['gap_b'])})"
        )
        notes.append(
            f"{key} has a value on one side only at {row['gaps']} of the dates, the "
            f"first {first}"
        )

    return notes


# series ---------------------------------------------------------------------------


def _series_section(changes: dict[str, SeriesChanges]) -> list[str]:
    """Return the series that changed most relative to their peak, deck by deck."""
    lines = [
        "### Largest changes",
        "",
        f"Per deck, the {TOP_CHANGES} series with the largest change relative to "
        "their peak on either side, computational time aside, then the series with "
        "a value on one side only at some dates, and the intensive series written "
        f"on one side only. {FILTER_RULE}",
        "",
    ]
    blocks = {
        deck: _series_block(deck_changes) for deck, deck_changes in changes.items()
    }

    return lines + _blocks(blocks, "No series changed")


def _series_changes(results_a: Results, results_b: Results) -> SeriesChanges:
    """Return how a deck's series changed from A to B."""
    attributes = results_a.units.keys() | results_b.units.keys()
    unit_changes = _unit_changes(sorted(attributes), results_a.units, results_b.units)
    units = {**results_a.units, **results_b.units}

    excluded = {"computational_time", *unit_changes}
    series_a = _series_but(results_a, excluded)
    series_b = _series_but(results_b, excluded)
    index = series_a.index.union(series_b.index)
    row_units = pd.Series(index.get_level_values("attribute").map(units), index=index)

    changes = _changes(series_a, series_b, row_units)
    relevant = changes["relevant"]

    return SeriesChanges(
        changed=changes[_changed(changes)],
        gapped=changes[relevant & _gapped(changes)],
        one_sided=changes[relevant & (changes["only"] != "")],
        unit_changes=unit_changes,
        compared=int((changes["only"] == "").sum()),
    )


def _series_block(changes: SeriesChanges) -> list[str]:
    """Return the tables of a deck's series that changed from A to B."""
    if changes.empty:
        return []

    lines = [
        f"{len(changes.changed)} of {changes.compared} series changed; with a value "
        f"on one side only at some dates: {len(changes.gapped)}; written on one side "
        f"only: {len(changes.one_sided)}.",
        "",
    ]

    if changes.unit_changes:
        described = _describe_units(changes.unit_changes)
        lines += [f"Units changed, not compared: {described}.", ""]

    lines += _changed_table(changes.changed)
    lines += _gapped_table(changes.gapped)
    lines += _one_sided_table(changes.one_sided)

    return lines


def _changed_table(changed: pd.DataFrame) -> list[str]:
    if changed.empty:
        return []

    rows = [
        [
            _series_name(key),
            row["unit"],
            _percent(row["relative"]),
            _signed(row["change"]),
            str(row["date"]),
            _number(row["a"]),
            _number(row["b"]),
        ]
        for key, row in changed.nlargest(TOP_CHANGES, "relative").iterrows()
    ]
    header = ["series", "unit", "relative", "change", "at", "A", "B"]

    return [*_table(header, rows), ""]


def _gapped_table(gapped: pd.DataFrame) -> list[str]:
    if gapped.empty:
        return []

    rows = [
        [
            _series_name(key),
            row["unit"],
            str(row["gaps"]),
            str(row["gap_date"]),
            _number(row["gap_a"]),
            _number(row["gap_b"]),
        ]
        for key, row in gapped.nlargest(TOP_CHANGES, "gaps").iterrows()
    ]
    header = ["series", "unit", "dates", "first at", "A", "B"]
    lines = ["With a value on one side only at some dates:", ""]

    return [*lines, *_table(header, rows), ""]


def _one_sided_table(one_sided: pd.DataFrame) -> list[str]:
    if one_sided.empty:
        return []

    one_sided = one_sided.assign(
        share=one_sided["peak"] / _largest_peak_per_unit(one_sided)
    )
    rows = [
        [_series_name(key), row["unit"], row["only"], _number(row["peak"])]
        for key, row in one_sided.nlargest(TOP_CHANGES, "share").iterrows()
    ]
    lines = ["Intensive series written on one side only:", ""]

    return [*lines, *_table(["series", "unit", "only on", "peak"], rows), ""]


def _series_but(results: Results, excluded: set[str]) -> pd.DataFrame:
    """Return a run's series but those of the excluded attributes."""
    return results.series[~results.attributes.isin(excluded)]


def _largest_peak_per_unit(changes: pd.DataFrame) -> pd.Series:
    return changes.groupby("unit")["peak"].transform("max")


# run time -------------------------------------------------------------------------


def _run_time_section(comparison: TierComparison) -> list[str]:
    """Return the wall times, the time per phase and the steps that slowed most."""
    a, b = comparison.a, comparison.b
    decks = list(comparison.indicators)
    lines = [
        "### Run time",
        "",
        "Wall time of each run, made three at a time, alongside the tier's other "
        "decks. Times compare only between runs made back to back on one machine.",
        "",
    ]

    if not decks:
        return [*lines, "No deck to compare.", ""]

    steps = {
        deck: _aligned(_step_seconds(a.results(deck)), _step_seconds(b.results(deck)))
        for deck in decks
    }

    lines += _wall_times(decks, a, b, comparison.wall_times)
    lines += _phase_times(steps)
    lines += _slowed_steps(steps)

    return lines


def _wall_times(
    decks: list[str], a: Run, b: Run, totals: tuple[float, float]
) -> list[str]:
    rows = [
        [deck, *_seconds(_wall_time(a, deck), _wall_time(b, deck))] for deck in decks
    ]
    rows.append(["total", *_seconds(*totals)])

    return [*_table(["deck", "A (s)", "B (s)", "B/A"], rows), ""]


def _phase_times(steps: dict[str, tuple[pd.DataFrame, pd.DataFrame]]) -> list[str]:
    totals_a, totals_b = (
        pd.concat(side_steps).groupby(level=0).sum().sum(axis=1)
        for side_steps in zip(*steps.values(), strict=True)
    )
    rows = [
        [phase, *_seconds(totals_a[phase], totals_b[phase])] for phase in totals_a.index
    ]
    lines = ["Computational time per phase, summed over the steps and decks:", ""]

    return [*lines, *_table(["phase", "A (s)", "B (s)", "B/A"], rows), ""]


def _slowed_steps(steps: dict[str, tuple[pd.DataFrame, pd.DataFrame]]) -> list[str]:
    slowed = []

    for deck, (steps_a, steps_b) in steps.items():
        totals_a, totals_b = steps_a.sum(), steps_b.sum()

        for date in totals_a.index:
            change = totals_b[date] - totals_a[date]
            slowed.append((change, deck, date, totals_a[date], totals_b[date]))

    # the five that slowed most
    slowed = [step for step in sorted(slowed, reverse=True) if step[0] > 0.0][:5]
    rows = [
        [deck, str(date), _number(seconds_a), _number(seconds_b), _signed(change)]
        for change, deck, date, seconds_a, seconds_b in slowed
    ]

    if not rows:
        return []

    header = ["deck", "date", "A (s)", "B (s)", "change (s)"]
    lines = [f"The {len(rows)} steps that slowed most:", ""]

    return [*lines, *_table(header, rows), ""]


def _step_seconds(results: Results) -> pd.DataFrame:
    """Return a run's computational time of each step, a row per phase, in s."""
    timing = results.select("global", "computational_time")
    timing = timing.droplevel(["node", "key2"])

    # the results hold it per year of the step, the first step counting as a year
    dates = np.array(timing.columns, dtype="datetime64[D]")
    years = dates_to_years(dates, dates[0])

    return timing * step_lengths(years)


def _wall_time(run: Run, deck: str) -> float:
    return run.manifest["decks"][deck]["wall_time"]


def _total_wall_time(run: Run, decks: list[str]) -> float:
    return sum(_wall_time(run, deck) for deck in decks)


# pairs and probe ------------------------------------------------------------------


def _pairs_section(run: Run) -> list[str]:
    """Return the indicators of each <feature>_on deck against its _off deck, in B."""
    blocks = {}

    for deck in sorted(run.manifest["decks"]):
        if not deck.endswith("_on"):
            continue

        feature = deck.removesuffix("_on")
        off = f"{feature}_off"
        state = _state(run, off, run, deck)

        if state == "no common date":
            blocks[feature] = ["No date in common.", ""]
        elif state == "comparable":
            changes = _indicator_changes(run.results(off), run.results(deck))
            blocks[feature] = _indicator_block(changes)

    if not blocks:
        return []

    lines = [
        "### Pair contrasts in B",
        "",
        "Each feature's indicators with it on (as B) against off (as A).",
        "",
    ]

    return lines + _blocks(blocks, "No effect on any indicator")


def _probe_section(a: Side, b: Side) -> list[str]:
    """Return how each side's quick decks change with the probe's params."""
    params = []
    rows = []
    notes = []

    for label, side in (("A", a), ("B", b)):
        quick, probe = side.runs.get("quick"), side.runs.get("probe")

        if quick is None or probe is None:
            continue

        quick_params, probe_params = (
            _params(quick.manifest["params"]),
            _params(probe.manifest["params"]),
        )
        params.append(f"- {label}: {probe_params} against {quick_params}.")

        for deck in sorted(quick.manifest["decks"].keys() | probe.manifest["decks"]):
            note = _probe_note(deck, quick, probe)

            if note:
                notes.append(f"- {deck} on {label}: {note}")
            else:
                rows += _probe_rows(
                    deck, label, quick.results(deck), probe.results(deck)
                )

    if not params:
        return []

    lines = [
        "## Probe",
        "",
        "The change of each quick deck from the probe's params: the largest, and the "
        "largest jump of that change from one date to the next. A change below "
        f"{PRECISION:.0e} of the series' peak, the precision of the results file, "
        "is 0.",
        "",
        *params,
        "",
    ]

    if rows:
        header = [
            "deck",
            "side",
            "indicator",
            "largest change",
            "at",
            "largest jump",
            "at",
        ]
        lines += [*_table(header, sorted(rows)), ""]

    if notes:
        lines += [*notes, ""]

    return lines


def _probe_note(deck: str, quick: Run, probe: Run) -> str | None:
    """Return why a deck's probe is not compared with its quick run, or None."""
    state = _state(quick, deck, probe, deck)

    if state == "not run":
        status_quick, status_probe = (
            _status(quick.record(deck)),
            _status(probe.record(deck)),
        )
        return f"quick {status_quick}, probe {status_probe}"

    hash_quick = quick.manifest["decks"][deck]["input_hash"]
    hash_probe = probe.manifest["decks"][deck]["input_hash"]

    if not same_checkout(quick.manifest, probe.manifest) or hash_quick != hash_probe:
        return "stale, run `make suite-probe`: its code or inputs differ from quick's"

    if state == "no common date":
        return "no date in common with quick"

    return None


def _probe_rows(
    deck: str, label: str, quick: Results, probe: Results
) -> list[list[str]]:
    rows = []

    for indicator in PROBED:
        fill = 0.0 if is_extensive(indicator.unit) else np.nan
        aligned_quick, aligned_probe = _aligned(
            quick.indicators[indicator], probe.indicators[indicator], fill
        )

        peak = np.fmax(aligned_quick.abs(), aligned_probe.abs()).max(axis=1)
        change = aligned_probe - aligned_quick
        change = change.where(change.abs().ge(PRECISION * peak, axis=0), 0.0)
        jump = change.diff(axis=1)

        rows.append(
            [
                deck,
                label,
                f"{indicator.name} ({indicator.unit})",
                *_largest(change),
                *_largest(jump),
            ]
        )

    return rows


def _largest(frame: pd.DataFrame) -> list[str]:
    """Return the largest value of a frame by magnitude and where it is."""
    magnitude = frame.abs().stack()

    if magnitude.empty or not magnitude.max() > 0.0:
        return ["0", ""]

    key, date = magnitude.idxmax()
    return [_signed(frame.loc[key, date]), _at(key, date)]


# comparison -----------------------------------------------------------------------


def _state(a: Run, deck_a: str, b: Run, deck_b: str) -> State:
    """Return whether the run of deck_a in A and of deck_b in B can be compared."""
    if not (a.ran(deck_a) and b.ran(deck_b)):
        return "not run"

    dates_a = a.results(deck_a).series.columns
    dates_b = b.results(deck_b).series.columns

    return "comparable" if dates_a.intersection(dates_b).size else "no common date"


def _aligned(
    a: pd.DataFrame, b: pd.DataFrame, fill: float = np.nan
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return both frames on the rows of either and the dates of both."""
    index = a.index.union(b.index)
    dates = a.columns.intersection(b.columns)

    return (
        a.reindex(index=index, columns=dates, fill_value=fill),
        b.reindex(index=index, columns=dates, fill_value=fill),
    )


def _changes(a: pd.DataFrame, b: pd.DataFrame, units: pd.Series) -> pd.DataFrame:
    """
    Return how each series changed from A to B.

    The rows are the series of either side, in the order of the union of their
    indexes, and the dates those both sides have. `units` holds the unit of each
    row. A series whose unit adds up is 0 on a side that leaves it out; any
    other is marked as written on the other side only.

    Per series, where both sides have a value: the date of the largest change,
    the values there, the change, and the change relative to the peak magnitude
    on either side. Where one side only has a value: the number of such dates,
    the first and the values there. Last, whether the series is relevant: its
    peak is not below RELEVANCE of the largest of its unit.
    """
    aligned_a, aligned_b = _aligned(a, b)
    index, dates = aligned_a.index, aligned_a.columns
    units = units.reindex(index)

    written_a, written_b = index.isin(a.index), index.isin(b.index)
    extensive = units.map(is_extensive).to_numpy(bool)
    values_a = aligned_a.to_numpy(float, copy=True)
    values_b = aligned_b.to_numpy(float, copy=True)

    values_a[~written_a & extensive] = 0.0
    values_b[~written_b & extensive] = 0.0
    only = np.where(written_a & ~written_b & ~extensive, "A", "")
    only = np.where(written_b & ~written_a & ~extensive, "B", only)

    defined_a, defined_b = np.isfinite(values_a), np.isfinite(values_b)
    change = np.where(defined_a & defined_b, values_b - values_a, np.nan)
    one_defined = (defined_a != defined_b) & (only == "")[:, None]

    rows = np.arange(len(index))
    at = np.nan_to_num(np.abs(change), nan=-1.0).argmax(axis=1)
    gap_at = one_defined.argmax(axis=1)
    peak = np.fmax.reduce(np.fmax(np.abs(values_a), np.abs(values_b)), axis=1)
    largest = np.abs(change[rows, at])

    relative = np.zeros(len(index))
    np.divide(largest, peak, out=relative, where=(peak > 0.0) & np.isfinite(largest))

    changes = pd.DataFrame(
        {
            "unit": units,
            "date": dates[at],
            "a": values_a[rows, at],
            "b": values_b[rows, at],
            "change": change[rows, at],
            "peak": peak,
            "relative": relative,
            "only": only,
            "gaps": one_defined.sum(axis=1),
            "gap_date": dates[gap_at],
            "gap_a": values_a[rows, gap_at],
            "gap_b": values_b[rows, gap_at],
        },
        index=index,
    )
    changes["relevant"] = changes["peak"] >= RELEVANCE * _largest_peak_per_unit(changes)

    return changes


def _changed(changes: pd.DataFrame) -> pd.Series:
    """Whether each relevant series written on both sides changed beyond precision."""
    both = changes["only"] == ""
    return changes["relevant"] & both & (changes["relative"] >= PRECISION)


def _gapped(changes: pd.DataFrame) -> pd.Series:
    """Whether each series has a value on one side only at some date."""
    return changes["gaps"] > 0


def _unit_changes(
    attributes: list[str], units_a: dict[str, str], units_b: dict[str, str]
) -> dict[str, tuple[str, str]]:
    """Return the units on A and B of each attribute written on both in other units."""
    changes = {}

    for attribute in attributes:
        unit_a, unit_b = units_a.get(attribute), units_b.get(attribute)

        if unit_a and unit_b and unit_a != unit_b:
            changes[attribute] = (unit_a, unit_b)

    return changes


def _describe_units(changes: dict[str, tuple[str, str]]) -> str:
    return ", ".join(
        f"{attribute} from {unit_a} to {unit_b}"
        for attribute, (unit_a, unit_b) in changes.items()
    )


# formatting -----------------------------------------------------------------------


def _blocks(blocks: dict[str, list[str]], unchanged: str) -> list[str]:
    """Return each non-empty block under its title, the titles of the rest listed."""
    lines = []
    empty = []

    for title, block in blocks.items():
        if block:
            lines += [f"#### {title}", "", *block]
        else:
            empty.append(title)

    if empty:
        lines += [f"{unchanged}: {_names(empty)}.", ""]

    return lines


def _params(params: dict[str, str]) -> str:
    return ", ".join(f"{key}={value}" for key, value in params.items()) or "none"


def _describe_checkout(manifest: Manifest) -> str:
    commit = manifest["start"]["commit"][:12]

    if is_clean(manifest):
        return commit

    return f"{commit}, with uncommitted changes or a new commit during the run"


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(row) + " |" for row in rows]


def _names(names: list[str]) -> str:
    return ", ".join(names)


def _count_names(names: list[str]) -> str:
    return f"{len(names)} ({_names(names)})" if names else "none"


def _series_name(key: tuple[str, ...]) -> str:
    kind, node, attribute, key1, key2 = key
    keys = ", ".join(part for part in (node, key1, key2) if part)

    return f"{kind}.{attribute}[{keys}]" if keys else f"{kind}.{attribute}"


def _at(key: str, date: object) -> str:
    return f"{key}, {date}" if key else str(date)


def _seconds(seconds_a: float, seconds_b: float) -> list[str]:
    return [f"{seconds_a:.1f}", f"{seconds_b:.1f}", _ratio(seconds_a, seconds_b)]


def _ratio(value_a: float, value_b: float) -> str:
    return f"{value_b / value_a:.2f}" if value_a > 0.0 else "-"


def _number(value: float) -> str:
    return f"{value:.4g}" if np.isfinite(value) else "-"


def _signed(value: float) -> str:
    return f"{value:+.3g}"


def _percent(share: float) -> str:
    return f"{100.0 * share:.3g} %"
