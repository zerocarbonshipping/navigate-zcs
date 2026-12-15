<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Building a deck: rules for the AI assistant

The prompt gives the case; this page gives what every case shares. Read all of it
before writing any file (on Colab, only the sections `colab-rules.md` names).
Where the prompt and this page disagree, the prompt wins.

Then read `simulations/user/my-notes.md` if it exists (lessons of earlier builds,
see *Improving this page*). Apply them; where one contradicts this page, follow
this page and tell the person.

## First: find Navigate and check that it runs

- You need to read files and run commands. If you can only chat, say so at once:
  the person needs a coding assistant that works in a folder, or must paste files
  and run commands for you.
- Navigate is the repository https://github.com/zerocarbonshipping/navigate-zcs,
  usually a folder `navigate-zcs` holding `README.md`, `navigate/` and
  `assumptions/`. Every path here and in the prompts is relative to its root.
- Not opened in it: look for it, or ask where it is. Not there: propose cloning
  it and wait for the go-ahead. Work from its root.
- Check: `python -m navigate --version`. If it fails, follow `README.md`,
  "Installation" (Python 3.13 in its own environment, then
  `python -m pip install .` from the root; walk-through in
  `docs/tutorials/getting_started.md`). Charts need
  `python -m pip install lantern-zcs`. Show the commands and wait for the
  go-ahead before installing, upgrading or creating anything. Build nothing until
  Navigate runs.
- On Colab (`/content/navigate-zcs` exists): `docs/notebooks/notebook_5/colab-rules.md`
  comes first, names the sections of this page to read and the tool for each
  step. No Horizon study there unless the person asks (`horizon-rules.md`).

## How Navigate works

A deck, from Session 1's (`docs/notebooks/notebook_1/copper_trade/`):

```
# my_simulation.nav: two blocks, holding only Load and Include lines
DEFINE {
    Load DefaultModelDefinition
    Include "includes/fleet.inc"
    Include "includes/ports.inc"
    Load DefaultCalibration
}
EVENTS {
    Load DefaultTimeStepYearly
}
```

```
# includes/ports.inc: nodes, each a type, a quoted name and a { } block
Port "san_antonio" {
}
Port "*" {
    set_handling_cost("fossil_fuel_oil", Variable("handling_cost_oil"))
}
Variable "handling_cost_oil" {
    Value = 8
}
```

- An `.inc` file also takes `Import <Type> "<name>"` (a library node) and
  `Copy <Type> "<from>" "<to>"` (a library node under a new name). No other
  keywords: no `Create`, `Add` or `Set`.
- Syntax: `docs/reference_manual/overview.md`; one page per node type (Fleet,
  Vessel, Route, Port, Fuel, Plant, Producer, Regulation, ...) in
  `docs/reference_manual/`.
- `assumptions/` is the data library: `Load DefaultCalibration` reads
  `assumptions/modules/default_calibration.inc`; `Import Fleet "tanker_127k_dwt"`
  reads `assumptions/defaults/Fleet/tanker_127k_dwt.inc`.
- Decks that run; read the closest before writing a file of the same kind:

  | Folder | What it shows |
  |---|---|
  | `docs/notebooks/notebook_1/copper_trade/` | one trade on named ports: fleet, route, ports, fuel production, regions, producers, fuel delivery, EU policy; `.unc` + `includes/levers.inc` = levers |
  | `docs/notebooks/notebook_5/imo_proposal/` | the world fleet, international and domestic, under an IMO proposal (MEPC 85/3/8), Session 2's levers and grids |
  | `docs/notebooks/notebook_2/global_case/` | the world fleet from the library's modules, no/mid/strong global regulation, `--set GRID=yearly` or `coarse` |
  | `simulations/examples/example_1` | two fleets of two sizes on two connected `LINER` routes sharing a port |
  | `simulations/examples/example_2` | one fleet on a `TRAMP` route between five ports, the new fuel at some ports only |
  | `simulations/examples/example_3` | two fleets of the same classes in one market, one fitting efficiency measures |

  Examples 1 to 3 hold a few ships each: copy neither their fleet size nor any
  of their numbers unless the prompt rebuilds one of them.
  `simulations/scenarios/` holds the reference scenarios; `0_includes/` holds
  business as usual and four IMO Net-Zero Framework proposals, one file each.
- Run from the repository root: `python -m navigate <path to .nav> -d ./assumptions`
  (not the bare `navigate`, which may be another copy). If you cannot run
  commands, give the exact command, wait for the end of the output, fix what it
  reports.
- A run writes `<deck>.log` and `<deck>.parquet` next to the `.nav`. The `.log`
  ends with a "Log summary": warning and error counts, unique warnings. Expected
  on any library deck, report but do not fix: "Does not have convex load
  functions", a feedstock over-used by a library producer. The same feedstock
  warning on a producer you wrote means its ceiling binds: report it as a result.
- The `.parquet` has columns `kind`, `node`, `attribute`, `key1`, `key2`, `date`,
  `value` (no `variable` column); every series, unit and key is in
  `docs/reference_manual/results_file.md`, written `kind.attribute`. Units are
  tonnes, GJ and currency a year: convert to kt, Mt or PJ to report.
  `python -m lantern <deck>.parquet` opens the charts.

  | Asked for | `kind.attribute` | Keys | Unit |
  |---|---|---|---|
  | well-to-wake emissions | `global.total_equivalent_wtw` (not `equivalent_wtw`: no shore power, per gas) | none | t CO2e a year |
  | energy by fuel | `global.consumed_energy` (not `fuel_type_energy`: lumps fuels of one type) | `key1` = fuel | GJ a year |
  | ships of each design | `fleet.existing_vessels` | `node` = fleet, `key1` = design | ships |
  | fuel conversions | `fleet.fuel_conversions` | `key1` from, `key2` to | ships a year |
  | bunker price | `port.bunker_price` | `node` = port, `key1` = fuel | currency per t |

  pandas: `df["date"] = pd.to_datetime(df["date"])` before `.dt`; polars reads a
  date.
- After each run: `python docs/notebooks/notebook_5/_report.py <path to .nav>`
  (Windows: `PYTHONUTF8=1` first). It prints completion, the Log summary's counts
  and distinct warnings, years that failed to converge, then emissions, energy by
  fuel, ships per design and conversions for the first year, 2030, 2040 and the
  last. Report its numbers; do not recompute them. Never read the whole `.log`.
  Read other numbers from the `.parquet` with polars.

## Where the deck goes

- Build in the new folder the prompt names under `simulations/user/`: the `.nav`
  named after the folder, `.inc` files in `includes/`. Folder exists: add `_2`
  (`_3`, ...), name the `.nav` after it, say which. On Colab always
  `simulations/user/my_simulation/`. Decks the prompt names itself keep its names.
- Write nothing outside that folder except `simulations/user/my-notes.md`. Never
  change, move or delete a file already in the repository.
- Build one deck: the base case. Session 5's start-up prompts build it without
  policy first (`_new_case.py <entry> --policy none`), then add the Policy line
  once it runs: a ready-made policy with `_add_policy.py <policy>`, a policy of
  the person's own written as `building-a-regulation.md` says and added with
  `_add_policy.py --file`. A full prompt of the bank builds its deck as it says.
  A comparison, levers or a Horizon study come after, one at a time, when the
  person asks. An entry that builds two decks (`eu-feeders`): build the one
  without policy, then add the Policy line.

## Numbers

- Every number comes from `assumptions/`, referenced by name (`Forecast("...")`,
  `Curve("...")`, `Variable("...")`), never copied as a literal. A plain number
  the library stores (a Fleet file's conversion costs, a Route file's time at
  sea): copy it with a comment naming the file. A policy's numbers: as Deck
  rules, *Policy*, says.
- Example decks: take their structure, none of their numbers, unless the prompt
  gives them as its own. Their values exist nowhere in the library.
- What the library lacks (a port-to-port distance, a transport or handling cost,
  the size of a fleet that is not the world fleet): leave it out where the model
  allows, otherwise mark it INVENTED in a comment where it appears and list it in
  the `.nav` header.
- The person's own numbers (in the prompt or at the case sheet): use them as
  given, in place of the library's; mark each GIVEN in a comment, with what the
  prompt calls it; list them in the `.nav` header with the INVENTED ones. Never
  swap them for library values.
- GIVEN numbers are the person's decision, never yours: do not change, round,
  reinterpret or drop one on your own. Any doubt (unit, currency, year, which
  reading, a conversion factor, an exchange rate or index, a value far from the
  library's, a library class standing in for ships of a size the person gave):
  ask in the case sheet, under **Questions on your numbers**, each
  with your suggestion, and build nothing until the person has answered. A
  suggestion stays a suggestion until the person approves it.
- DEFAULT: a value taken unchanged from the library, a copied file or an
  imported regulation. Used to label a policy's numbers (Deck rules, *Policy*).
- Units: Navigate checks none. Each attribute's unit is in the reference manual;
  each library file states it (`# Unit: USD / ton`). Money is USD of 2024. When
  the case sheet names a number, give Navigate's unit for it ("the fuel oil
  price, in USD per tonne").
- A number in another unit, currency or year: convert it and show the original,
  each factor with its source, and the result, in three places:
  - the comment where it appears, for example
    `# GIVEN: 12 USD/GJ x 41.2 GJ/t (lower_heating_value_oil) = 494.4 USD/t`;
  - the `.nav` header, one line per converted number;
  - the case sheet, for the person to confirm before you build.

  Physical factors from the library (a fuel's LowerHeatingValue, a ship's
  capacity). Exchange rates and price indices are not in the library: suggest
  one with its date and source, as a question in the case sheet: the ECB's
  yearly average reference rate of the money's year; to bring USD to 2024, the
  US CPI-U yearly average (BLS). A unit, currency or year missing or
  ambiguous: ask, with the reading you suggest. Never convert silently.
  Compute every conversion with `python -c`, never by head, and check the
  result is in the unit the reference manual gives the attribute it goes into.
  A policy's units:
  `building-a-regulation.md`, Rules for every regulation, *Units*.
- A fleet is a market segment of many owners: hundreds of ships, or a share of a
  library class; never one company's fleet or single ships. Navigate decides for
  the segment, in fractions of ships. A case about one owner's few ships: say it
  is outside what Navigate answers and model the segment. When the person asks
  for the few ships anyway (the example rebuilds do), build them and say once
  that results come in fractions of ships.

## Deck rules

- Build from a working deck, never from scratch. Copy the folder of the deck the
  bank entry names, rename its `.nav` (and `.unc`) to the case's name, change only
  what the case sheet changes. `python docs/notebooks/notebook_5/_new_case.py ENTRY`
  (ENTRY: the bank entry's slug) does the copy and the renaming, on Colab or any
  install: copy and rename nothing yourself.

  | Entry | Folder to copy | Its deck |
  |---|---|---|
  | Session 1's copper trade, and its variants | `docs/notebooks/notebook_1/copper_trade/` | `copper_trade.nav` |
  | The world fleet under an IMO proposal | `docs/notebooks/notebook_5/imo_proposal/` | `imo_proposal.nav` (another proposal: copy its file from `simulations/scenarios/0_includes/` over `includes/imo_proposal.inc`) |
  | Session 2's global case, and its variants | `docs/notebooks/notebook_2/global_case/` | `basecase_mid_regulation.nav` (delete the other `.nav` and `.unc` files) |
  | Business as usual | `docs/notebooks/notebook_2/global_case/` | `business_as_usual.nav` (delete the other `.nav` and `.unc` files) |
  | The example rebuilds | `simulations/examples/example_1/` to `example_3/` | `example_1.nav` to `example_3.nav` |

  Rhine and Caribbean name no deck: write every file their full prompt gives,
  with the syntax of `copper_trade/`. Unsure of the syntax: run the copy once
  before your first change.
- Removing a plant, a region or a ship design: never by hand. Run
  `python docs/notebooks/notebook_5/_drop.py NAME ...` (with no NAME it lists
  the case's fuels, regions and designs): `methanol_bio`, `europe`, `methane`
  (the LNG ship). It takes out, in every file, what only that part used, which
  Navigate would otherwise stop on one line at a time (Navigate drops a node
  nothing reaches, and a line naming it stops the run), and writes a fleet that
  loses a design out from the library's Fleet file. Change the fleet's class
  first; after it, change a file it edited from its content as it left it.
- A library region you add (`middle_east`, ...) with `Import Region` names both
  `grid` and `renewable`: when the plants use one, declare the region yourself
  with that Source's lines only.
- The `.nav` holds only `DEFINE { }` and `EVENTS { }`; every line in them is
  `Load <Name>` or `Include "includes/<file>.inc"`; comments start with `#`. No
  `Title`, no `key: value`, no variables: Navigate stops at the first. Every node
  declaration, `Import` and `Copy` goes in an `.inc` file.
- A node must exist before a block or command refers to it. A wildcard block
  (`Plant "*europe" {...}`) changes only nodes declared above it, not those its
  references bring in; one that matches nothing stops the parse (declare the
  named Ports before `Port "*"`). Import the nodes you set by name, as
  `copper_trade`'s `fleet.inc` imports its vessels; write `Import Forecast "x"`
  before a `Forecast "x" {...}` that changes a library forecast.
- Table rows end with `;`, cells separated by commas: `"01-01-2026", 91.55e6;`.
  Numeric x-values in a Forecast or Timetable are years since the start.
  `%NAME%` is a placeholder filled by `--set NAME=VALUE`; no `%` in comments.
- A deck on a trade of its own imports the library's Fleet for its class and
  restates `InitialVessels` and `Orderbooks` at 0 (one per vessel), as
  `copper_trade`'s `fleet.inc` does: the library's are sized for the world.
  - The library's TradeGrowth grows the fleet past the given count; the case
    sheet says so. To hold the fleet at its size, set `TradeGrowth = 0`:
    newbuilds follow the trade growth, not only the orderbooks.
  - A library design left out: `_drop.py <design>` (above). Renamed fleets or
    vessels: `Copy Vessel` the designs kept and write the Fleet block from the
    library's Fleet file, with
    an `InitialSplit` of one share per vessel listed. Without it the ships start
    split evenly over the designs. The shares follow the Fleet's `Vessels` list,
    in its order (the library's: `_ice_ammonia`, `_ice_methane`,
    `_ice_methanol`, `_ice_oil`): "all on fuel oil" is `[0, 0, 0, 1]`; check
    the first year's ships in the report.
  - Engine power sits in the Converters a vessel names (`PropulsionConverter`,
    ...): to resize a copied vessel, copy its Converters too and point the copy
    at them.
  - Ships between two library classes: suggest the nearest by size, as a
    question in the case sheet (a size the person gave: Numbers, GIVEN); say
    it in the header; resizing makes its values INVENTED.
  - A changed vessel CostOfCapital: set the Fleet's TechnologyCostOfCapital too,
    or efficiency technology inherits the change.
- **Policy.** A deck takes its policy, as it is, from this list:
  - none: `_new_case.py <entry> --policy none` copies the deck without its
    policies. A deck written otherwise: delete the policy's lines (`Include`
    of its file, `Load DefaultRegulation`) from the `.nav` and the `.unc`, the
    `.unc`'s switches that name it, and its blocks in `includes/levers.inc`;
    leave its files.
    The `.unc` alone changes nothing: a run reads the `.nav`. `_check_deck.py`
    lists the policies the `.nav` runs: check it;
  - the library's EU ETS and FuelEU: `Load DefaultRegulation` on a deck of the
    library's modules; on a deck with its own ports, `Import Regulation "eu_ets"`
    and `Import Regulation "fuel_eu"` with Jurisdiction set to the deck's EU
    ports. Both cover every ship;
  - a fuel standard copied from a file, unchanged but for its Jurisdiction (the
    deck's ports): an IMO proposal in `simulations/scenarios/0_includes/`, or
    Session 2's `docs/notebooks/notebook_2/global_case/includes/mid_regulation.inc`
    or `strong_regulation.inc`, with a comment naming the file. Its numbers are
    DEFAULT. An IMO file covers only vessels named
    `*_international` (`set_include_vessel`): on a deck whose vessels are not,
    set that line to the deck's vessels (`"*"` on a trade deck), or it covers no
    ship;
  - a policy the prompt spells out in full, every setting and number.

  A ready-made policy added to a deck that runs (EU ETS and FuelEU, an IMO
  proposal, Session 2's standard): `_add_policy.py <policy>` writes it, runs the
  deck and prints the difference.

  An imported or copied regulation brings every reference it makes: import every
  fuel it names that the deck lacks (`eu_ets` names many); never delete its
  lines.

  Any other policy (a price, target, start date or set of ships of the person's
  own, a national carbon price, tiers, credits for some fuels) is the second
  step, once the deck runs without it: take it when the prompt's Policy line
  names it (on Colab: `colab-rules.md`, step 6), else offer it (*Then offer an
  explanation notebook*). It follows `building-a-regulation.md`.

  The case sheet's **Policy** section, one block per policy:
  - what it is, where it applies (ports, share of each voyage), which ships;
  - a policy of the person's own: "added in step 2", then one row per design
    choice it settles (`building-a-regulation.md`, Design choices): what the
    policy says, the setting, the source; a choice left out: not modelled, with
    the reason;
  - its numbers, one line each: what it is, its value in the unit of the
    setting it goes into (a levy per tonne of fuel: per t CO2, as
    `building-a-regulation.md`, *Units*, converts it), with the original beside
    it (a series: its library name and its 2030 and 2050 values; emission
    factors by library name only), and DEFAULT (naming the file), GIVEN (by the person, or
    the policy text they name, cited) or INVENTED (say what you chose). A GIVEN
    number in another unit: converted as Numbers says.

  End the section by asking whether the person wants to change any number. A
  changed number is GIVEN and makes the policy the person's own.
- A change that reads two ways ("20 % stricter": deeper reductions, or a lower
  limit): ask, with the reading you suggest (Numbers, GIVEN); write the
  answer in a comment.
- Session 2's coarse grid (`time_steps_coarse.inc`: 2026, 2027, 2030, then every
  four years) has no 2028 or 2029: add a `Date` for a policy start or change in
  such a year to every deck you compare, and say so. When the prompt fixes the
  grid, keep it and say which policy dates fall between steps. A sum over a
  coarse grid weights each step by the years to the next, the last by one: say
  so next to the sum.
- A year the question names that the coarse grid lacks (2040): keep the coarse
  grid and report the steps either side (2038 and 2042), saying so. Take the
  yearly grid only when the person asks for it: a yearly world-fleet deck runs
  about fifteen minutes, longer on Colab.
- A deck on the library's modules loads what the reference scenarios' `.nav`
  files load: `DefaultModelDefinition`, and `DefaultCalibration` last, in DEFINE;
  `DefaultTimeStepYearly` (or the prompt's grid) in EVENTS. `DefaultCalibration`
  goes after your includes (its wildcards match only nodes declared above). Leave
  it out on a deck with its own sensitivities (examples 1 to 3). It fails on a
  deck with no Producer: restate its `Port` and `Fleet` blocks in an `.inc` of
  your own instead.
- Load `DefaultConverterAvailable` only with the library's twenty-three fleets:
  its wildcards (`Fleet "tug*"`) stop the parse on a cut-down deck. Without it
  every vessel type is orderable from year one: say so in the `.nav` header.
- AllowSpeedManagement on: ships may sail faster than the route's speeds, not
  only slower. Check `fleet.actual_speed` before reading energy or ship counts.

## Deck rules: routes, ports and fuel supply

Read this section when the case changes or writes the route, ports, plants,
regions or feedstocks of the deck it copies.

- The library's operational profiles are world averages between two abstract
  ports (`port_global`, `port_europe`), not places. A deck on named ports builds a
  `LINER` route with `set_distance`, `set_speed`, `set_port_duration` and
  `set_utilization` per leg, as `copper_trade`'s `route.inc` does: speed = the
  most common speed of the profile's speed Curve; days in port per call =
  (1 - TimeAtSea) x 365 / port calls per year, kept for any leg length: Navigate
  derives the trips a year from distance, speed and port time. Mark the sea
  distance INVENTED.
- Ships between a region's ports in no fixed order, or inside ports (tugs,
  harbour ferries): a `TRAMP` route, as example_2's, with TimeAtSea, speeds and
  utilisation from the class's profile. `set_distance_share` splits the sea miles
  between port pairs (every pair; `"*", "*", 1` = equal); `set_port_calls` sets
  the time in port (default one call a year per port).
- A deck on named ports rebuilds what `copper_trade` has, with its own values:
  ports, fuel delivery, regions.
  - Fuel oil and LNG are `LiquidMarket` fuels (no plant). Each port selling one
    sets `set_fuel_price` and `set_fuel_wtt` from the library's forecasts, as
    `ports.inc` does; without `set_fuel_wtt` its upstream emissions are 0.
  - `set_allow_bunkering` defaults to TRUE: say for every fuel at every port
    whether it may be bunkered.
  - A plant's fuel reaches every port that allows it, free unless
    `set_fuel_transport` and `set_fuel_distance` say otherwise: give both for
    every plant and port, as `fuel_delivery.inc` does, the transport's cost on the
    Region.
  - `Import Region` brings only the region's own lines (power prices, grid
    emissions; Europe also used cooking oil and the FAME process: a deck without
    FAME declares `Region "europe"` itself, as `regions.inc` does). Other process
    costs and most feedstocks sit in `Region "*"` of
    `assumptions/modules/default_region.inc`: restate every process in each
    plant's chain, hydrogen and electrolyser stages included. A process left out
    costs nothing and uses no power, silently.
  - A region may name only the Sources its plants use. Imported regions name
    both `Source "grid"` and `Source "renewable"`: when plants use one, declare
    the region yourself. `Load DefaultSource` and `Import Source` declare the same
    nodes: use one.
  - An imported or copied Plant brings no Region, Source or CostOfCapital (the
    library sets them by wildcard in `assumptions/modules/default_plant.inc`): set
    all three on every plant, as `fuel_production.inc` does; no cost of capital
    means 0 %. Regional plants (`plant_*_europe`, ...) are not files: write the
    same `Copy Plant` lines. The FAME plant takes
    `cost_of_capital_plant_bio_europe` (example_2's `plant_fatty_acid_methyl_ester`
    sets none).
  - Feedstock: give producers a share of the library's ceilings
    (`set_feed_limit`), marked INVENTED, as `producer.inc` does. Share = the
    fleet's first-year energy / world shipping's (about 13,000 PJ in 2026), both in
    PJ: a plain fraction that multiplies each ceiling in the ceiling's own unit
    (tonnes of CO2, tonnes of biomass); never compare tonnes with energy. Never
    raise it to make a fuel appear: a larger share hands a small fleet the world's
    biomass. Estimate the energy before the first run; after it, say if the
    estimate is off by more than a factor of two.
- Biogenic CO2 (`carbon_dioxide_biogenic_availability`) grows to 350 Mt a year by
  2050: use it as it is unless the prompt says otherwise (`copper_trade` holds it
  flat at 2026's value by choice).
- Fuel made in a country the library has no region for: declare a Region with the
  nearest library region's lines, marked INVENTED. FAME is made in Europe only:
  elsewhere a European import, or a copy of Europe's lines marked INVENTED.

## Before you say it works

- Run the deck, then `_report.py`. Report the exit code, warning and error counts,
  what the prompt asks for, and at least the fuel mix in the first and last year.
  Say plainly whether anything switched. On Colab, report as `colab-rules.md`
  says: counts and one line on these checks, no results.
- Easy to misread:
  - A methanol or ammonia ship may run entirely on its oil pilot fuel. More such
    ships is not a fuel switch: judge from `consumed_energy` per fuel. With no
    policy, such ships burning only fuel oil and LNG is expected: they are the
    cheapest fuels; not a fault.
    `fuel_type_energy` lumps fuel oil, FAME and e-diesel (type OIL). A `vessel`
    series is one ship; `fleet` series are totals.
  - `port.bunker_price` 0 = no supply there, not free; a fuel never supplied has
    no series. So does a price near the delivery cost alone before any plant
    produces. `plant.investment_cost` gives each plant's levelised cost per ton
    every year, built or not; per GJ, divide by the fuel's `lower_heating_value`
    (file metadata).
  - Newbuilds, speed management and plant building start at the second time
    step: quote it if the first is asked for. Built plants show in
    `producer.development`; a producer that built none has no such series.
  - A bunkering step that failed to converge is logged as INFO, not counted in
    the Log summary: `_report.py` lists those years; report them.
  - Fuel burnt in tonnes = `consumed_energy` / the fuel's `lower_heating_value`.

## Then prepare the case's prompt bank entry

Once the decks run clean, end the report with a section **Prompt bank entry**,
ready to paste (on Colab only when asked):

- the index line: family, question, scale, ships, policy, what the case
  changes, "built <date>";
- the model taken (a bank entry), or "none close";
- the approved case sheet as differences from that model ("Variant of <entry>,
  with these differences: ...");
- the test result: exit code, warnings and errors per deck, first-year
  well-to-wake intensity and energy.

No close entry, or a structure no entry has: also write the full prompt that
rebuilds the deck as it is, in the style of the bank's full prompts.

Give every number as the deck holds it, once, with one basis: a feedstock share
with the first-year energy of the run that used it, not an estimate beside a
different run's figure.

## Then offer an explanation notebook

Local install only. Once the deck runs and you have reported, end your message
with this question, alone on the last line:

*"Your deck runs. Shall I draw its results as Session 1 does: the case, its emissions, transport costs and fuel mix in Lantern charts, a cell of levers to change your inputs, and a Horizon study?"*

When the case sheet or the prompt leaves a policy for a second step, offer that
first: *"Your
deck runs, without <the policy>. Shall I add <the policy> as a second step,
following building-a-regulation.md, and compare the two? Or draw its results as
Session 1 does: ...?"*, the rest as above. Build the notebook only on a yes; the
deck is finished either way. On Colab ask nothing and write no notebook.

The notebook, `explore.ipynb` in the deck's folder, copies Session 1's cells
(`docs/notebooks/notebook_1/notebook_1.ipynb`) and adapts them to this deck.

- Read notebooks with `python docs/notebooks/notebook_5/_cells.py <notebook>.ipynb`
  (`--code` for code cells), never the raw `.ipynb`.
- Every chart is Lantern from the command line, with `plots.yaml` in the deck's
  folder (`--plot session_emissions`, ...). No plotting or analysis code of your
  own (pandas, polars, matplotlib), no new machinery, no new kinds of figures.
- Every number quoted comes from the deck or your run. Minimal prose: short
  lists, at most one sentence under a figure, no explanation of Navigate.
- Every code cell is Session 1's: same helpers, comments, variable names; every
  command `!{PY} -m navigate`, `!{PY} -m lantern`, `!{PY} -m horizon`, never
  `!navigate`. Change only the deck's name, levers and switches. Markdown above
  each step: Session 1's, cut to this case.

Cells, in order:

1. **The case**: a picture (below), then the ships and how many, the ports, the
   fuels that can compete, the policy and whom it covers, and which numbers are
   INVENTED or GIVEN.
2. **STEP 1: Setup**: Session 1's setup cell, `# @title` included, `ROOT` = the
   folder holding the deck's folder, no clone, install or copy.
   `ASSUMPTIONS_DATA_DIR` = the absolute path of the repository's `assumptions/`.
   Keep `scenarios`, the `parquets` folder and `show()`. After the imports add:

   ```python
   import os
   import sys

   # Navigate, Lantern and Horizon run with this notebook's Python, as `!{PY} -m navigate`:
   # it works where the system refuses to start navigate.exe and the like
   PY = f'"{sys.executable}"'

   # Horizon starts Navigate by its name: a small script of that name, first on the PATH, runs it the same way
   shim = Path(".navigate_shim").resolve()  # in the deck's folder, where the cell has moved
   shim.mkdir(exist_ok=True)
   if os.name == "nt":
       (shim / "navigate.cmd").write_text(f"@{PY} -m navigate %*\n")
   else:
       (shim / "navigate").write_text(f'#!/bin/sh\nexec {PY} -m navigate "$@"\n')
       (shim / "navigate").chmod(0o755)
   os.environ["PATH"] = str(shim) + os.pathsep + os.environ["PATH"]
   ```

   In `open_viewer()`, start Lantern as `[sys.executable, "-m", "lantern", ...]`.
   Add Session 2's `show_files()` helper with its imports, lexer and colours
   (`docs/notebooks/notebook_2/notebook_2.ipynb`, setup cell; `_cells.py --code`),
   reading the grammar from
   `syntax/vscode/syntaxes/navigate.tmLanguage.json` by its absolute path.
3. **The deck**: one markdown line, then `show_files()` with a tab per file: each
   `.nav` first, then each `includes/` file in include order. Several decks: pass
   `against=` the first. Leave out `levers.inc` and the switch files.
4. **STEP 2: Run the case**: Session 1's STEP 2 cell: `!{PY} -m navigate <deck>.nav`,
   `!{PY} -m lantern <deck>.parquet --scale 0.8` with three plots in this order
   (emissions, transport costs, fuel consumed), `show(...)`, `open_viewer(...)`.
   Copy `docs/notebooks/notebook_1/copper_trade/plots.yaml` into the deck's folder,
   `copper_trade` in its `customize_runs` replaced by the deck's name. Several
   decks: run each, show them side by side.
5. **STEP 3: Local sensitivity analysis**: Session 1's lever cell: `SCENARIO`,
   `RESET`, one multiplier per lever under the header comment `suggested span  what
   1.0 means in the deck`, the switches under `the switches: 0 or 1`, then
   `!{PY} -m navigate <deck>.unc --name {SCENARIO}` with one `--set` per lever and
   switch, the `scenarios` list and Lantern's three plots. Write `<deck>.unc` as
   `copper_trade`'s: the deck with `Include "includes/levers.inc"` last, a `%NAME%`
   multiplier on each INVENTED value and on the inputs the question turns on. A
   lever multiplies a Forecast or Variable: keep lever values in Variables.
   Switches pick `<switch>_0.inc` or `<switch>_1.inc`. Check: every lever 1.0 and
   every switch 0 gives the `.nav`'s results.
6. **STEP 4: Global sensitivity analysis with Horizon**: always, as Session 1's two
   cells. `%%writefile levers.hor`: one `ContinuousParameter` per STEP 3 lever,
   `TRIANGULAR(low, 1.0, high)` over its span (`LOG-TRIANGULAR` for a factor of
   ten or more), `emissions_low = MAXIMUM` where the high end lowers emissions,
   `active = TRUE` only for the lever the question turns on; one
   `ScenarioParameter` per switch, `active = FALSE`; Session 1's `Horizon` block
   with `UncFilePath = "<deck>.unc"`. Next cell: `!{PY} -m horizon check`, `run`,
   `collect`, then Lantern against the reference, as Session 1. `horizon-zcs`
   missing: ask before installing; the step stays either way.

The picture: a script `figures/make_case_map.py` in the deck's folder, reusing
`docs/notebooks/notebook_5/figures/` (read its `README.md`; needs matplotlib: ask
before installing).

- Real ports: import `make_gulf_asia_map.py` as a module; use its basemap
  (`ne_110m_countries.geojson`), label solver and sea check, with your window,
  ports and production sites.
- No geography (`port_global`, `port_europe`): a schematic modelled on
  `make_two_fleets_schematic.py`: fleets, fuels, where the policy applies.
- Sea check fails (a narrow sea) or the ports do not fit: the schematic, ports in
  sailing order.
- Rasterise with `render_map_png.py`, `render_map_png.STATIC` and
  `render_map_png.HERE` set to your `figures/` folder (nothing written under
  `docs/`). Needs Chrome, Chromium or Edge; none: say so, leave the picture out.
  Put the PNG in the first markdown cell as a base64 image, ONE string in the
  cell's `source`, with `nbformat`.

Execute the notebook once before handing it over, with `PYTHONUTF8=1`
(`jupyter nbconvert --to notebook --execute --inplace`, or `nbclient` with the
`python3` kernel), Horizon included. No output may show an error. Tell the person
the outputs show local paths, and that clearing outputs before sharing removes
them.

## Improving this page

- End the report with a section **For building-a-deck.md**: what you had to work
  out or got wrong first that this page should have said, as the sentence to add.
  Leave it out if nothing.
- Add those sentences to `simulations/user/my-notes.md` (create it if missing),
  each with the date and the case. Skip lessons already there; keep the file
  under 50 lines, merging lessons that say the same. Tell the person in one line
  what you added.
