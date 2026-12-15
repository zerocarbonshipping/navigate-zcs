<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: Apache-2.0
-->

# Simulation suite

The suite runs a fixed set of decks at any commit, keeps their results under a
label in a store outside the repository, and reports what changed between two
runs, in results and in run time. It is a results comparison, not a test:
nothing in it asserts, and its report says how much changed, never whether
that is right. Use it to see the effect of each change on the model, against
the state before the change and against a frozen baseline.

## Tiers

| Tier | Decks | Params (`--set`) | Time limit per deck | Wall time of the tier |
|---|---|---|---|---|
| `quick` | Every `quick/<deck>/<deck>.nav`; [quick/README.md](quick/README.md) lists them | `OIL_PRICE_FACTOR=1` | 5 min | about 30 s |
| `probe` | The quick decks | `OIL_PRICE_FACTOR=1.01` | 5 min | about 30 s |
| `large` | `large/<deck>/<deck>.nav`: copies of `business_as_usual`, `iswg_ghg_23_2_6` and `mepc_85_3_8` of `simulations/scenarios/` | none | 60 min | about 15 min |

Every quick deck reads the fossil oil price through the `%OIL_PRICE_FACTOR%`
placeholder, so the probe shows how smoothly each deck follows a 1 % higher
price. Quick decks come as `<feature>_on` and `<feature>_off` pairs, which the
report contrasts, as single decks, and as one family of four `horizon` decks,
which it does not contrast ([quick/README.md](quick/README.md)). They read the
library in `assumptions/` and, through `Include`, files in
`development_assumptions/`. Every deck of the suite includes
`development_assumptions/discount_rate.inc`, so the large decks are copies of
the scenarios with those includes added (`discount_rate.inc`, and
`epc_sector.inc`, the EPC sectors of the library's capacity-limited producers,
in the large decks), which do not follow later edits to the scenarios.

Each deck runs as a subprocess of the interpreter that runs the suite, against
the checkout's own `assumptions/`, with HiGHS on 4 threads, three decks at a
time. A run that fails or passes its time limit is recorded with the end of its
log, and the report shows it as failed or timed out, and not compared.

## Commands

```bash
make suite                              # quick tier; TIER=large for the scenarios
make suite-probe                        # quick decks with the probe's params
make suite-keep LABEL=<label>           # keep every tier that can be kept; TIER=<tier> for one
make suite-labels                       # list the labels in the store
make suite-report A=<side> B=<side>     # report B against A
make suite-retime BASE=<ref> TIER=quick # times of BASE and this checkout, back to back
```

A side is a label, `local` for this checkout's last runs, or a path to a runs
folder (any argument with a `/`). The report is printed and written to
`runs/report-<A>-<B>.md`, a path side named `path`. Outside make, run
`.venv/bin/python tests/simulation_suite/suite.py` with the same subcommands;
`run` takes `--timeout SECONDS` to override the tier's limit.

## Change after change

`baseline` labels the frozen state the work is measured against: keep it once,
before the first change, and never again. Every other kept state gets a label
of its own, free-form, such as one naming the change it follows. A label is
letters, digits, `.`, `_` and `-`, starts with a letter or digit, and is never
`local`; `make suite-labels` lists them with the commit, date and machine of
each tier.

For each change:

1. Commit it: only a run made at `HEAD` with no uncommitted change, from its
   start to its end, can be kept.
2. `make suite` and `make suite-probe`, plus `make suite TIER=large` where the
   change can reach the scenarios.
3. `make suite-report A=<previous label> B=local` and
   `make suite-report A=baseline B=local`, and paste the reports into the pull
   request.
4. Read every change the report shows. A deck whose inputs differ is expected
   to change. Any other change is a finding: explain it in the pull request,
   from what the change does to the model, or fix the change.
5. `make suite-keep LABEL=<label>`, so the next change compares against it.

Run times compare only between runs made back to back on one machine, and the
report says when the machines differ. For the times of a change's final
comparison, `make suite-retime BASE=<ref>` checks out `BASE` into a temporary
worktree with its own environment, installed with this environment's versions
as `make compare-results` does, runs `BASE`'s own suite there and then this
checkout's, reports the two and removes the worktree, also when it fails or is
interrupted. `BASE` must contain the suite. The retime replaces this checkout's
runs of the tier.

## The store

Kept runs live in `navigate-suite-store/` beside the repository's primary
checkout, which every worktree of the repository finds through
`git rev-parse --git-common-dir`; `NAVIGATE_SUITE_STORE` names another folder.
A label holds a folder per tier kept, `<store>/<label>/<tier>/`, and a tier
once kept under a label is never replaced. `keep` without `TIER` keeps every
tier run that can be kept and says why it skips the others; with `TIER` it
refuses a run made with uncommitted changes, one made at another commit than
`HEAD`, and a label that holds the tier already.

## A run and its manifest

`run` empties `runs/<tier>/` (git-ignored, and removed by `make clean`) and
writes into it the results file and the log of each deck and `manifest.json`
(`manifest.py`):

| Key | Content |
|---|---|
| `started` | The time the run started, UTC |
| `start`, `end` | The checkout at the start and at the end of the run: its `HEAD` as `commit`, and as `changes` a SHA-256 of the files changed since `HEAD`, by name and content, empty where there are none |
| `branch` | The checkout's branch |
| `assumptions_hash` | SHA-256 of the files of `assumptions/` |
| `versions` | Versions of navigate, highspy and Python |
| `machine` | Host name, CPU model and core count |
| `threads`, `params` | The solver threads and the params of every deck |
| `decks` | Per deck: `input_hash`, `wall_time` in s, `exit_code` (none for a run that passed its time limit), and for a run that did not exit with 0, `log_tail` |

A manifest that an older suite wrote, without these keys or without
`changes` in its checkout, is not read: the report and `keep` say so, and the
tier is to be run again.

A deck's `input_hash` covers the files it reads outside the library: the deck
itself and each file its `Include`s name. Editing a feature's include so flags
the decks that include it, and no other. Where the hash differs between two
runs, or the tier's params or `assumptions_hash` differ, the deck's results are
expected to change, and the report says so.

## The report

For each of the `quick` and `large` tiers both sides ran, deck by deck on the
dates both runs have:

- **Summary**: the decks compared, those whose inputs differ, those whose
  indicators or series changed in value, in unit or in the keys written, the
  total wall time B/A, and whether the machines, the library or the params
  differ.
- **Runs**: the commit, machine and versions of each side, and each deck's
  status on each side, its inputs flagged where they differ. A tier run at
  another commit, or with other uncommitted changes, than the side's newest run
  is flagged as possibly stale.
- **Indicators**: the largest change of each indicator and the largest relative
  to its peak, with where each happened. `indicators.py` defines the indicators
  and the results they are summed from.
- **Largest changes**: the 20 series of each deck with the largest change
  relative to their peak, `max |B - A| / max(|A|, |B|)` over the dates, then
  the series with a value on one side only at some dates, and the intensive
  series written on one side only.
- **Run time**: wall time per deck and in total, the computational time per
  phase summed over the steps, and the five steps that slowed most.
- **Pair contrasts**: the indicators of each `<feature>_on` deck against its
  `_off` deck, within side B.

Indicators and series follow the same rules:

- An extensive quantity, one that adds up such as an energy, a mass or a count,
  is 0 where the results file leaves its series out, as it leaves out a series
  that is 0 throughout. An intensive one, such as a price, a speed or a share,
  has no value there: it is compared only where both sides have a value, and a
  series or key written on one side only is listed, never shown as a 100 %
  change.
- A value on one side and none on the other at a date is a change, listed with
  the number of such dates and the first.
- A series below 1e-6 of the largest series of its unit, or a change below
  1e-6 of the series' peak, the precision of the results file, is left out.
- A result whose unit differs between the sides is listed, not compared.

Where a side ran the probe beside its quick tier, the **Probe** section shows
per deck the change in fleet stock and fuel use from the probe's params: the
largest, and the largest jump of that change from one date to the next. A deck
is compared only where its quick and probe runs share their commit, their
uncommitted changes and their inputs; otherwise it is listed as stale, to be
run again with `make suite-probe`, and a failed run is listed with its status.

## Adding a deck

A change that needs a deck to show its effect adds one to `quick/`, with any
assumptions it needs in `development_assumptions/`, as
[quick/README.md](quick/README.md) describes. A deck reports `not run` on a
side that lacks it, so a new deck is compared from the first run that has it.
