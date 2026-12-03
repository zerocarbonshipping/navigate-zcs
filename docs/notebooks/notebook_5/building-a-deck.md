<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Building a deck with an AI assistant

This page is written for the AI assistant that builds a Navigate deck from one of
the prompts of [Session 5](notebook_5.ipynb) or of the prompt bank, and for the
person checking its work. The prompt gives the case; this page gives what every
case shares: how Navigate works, where the deck goes, where its numbers may come
from, and what to report. Read all of it before writing any file. Where the
prompt and this page disagree, the prompt wins.

Then read `simulations/user/my-notes.md` if it exists: the lessons of the person's
earlier builds (the last section, *Improving this page*, says how they are kept).
Apply them too; where one contradicts this page, follow this page and tell the
person.

## First: find Navigate and check that it runs

This page needs an assistant that can read files and run commands on the person's
machine. If you can only chat, say so at once: the person needs a coding
assistant that works in a folder (see Session 5), or must paste files and run
commands for you.

- Navigate is the repository https://github.com/zerocarbonshipping/navigate-zcs,
  usually a folder named `navigate-zcs` holding `README.md`, `navigate/` and
  `assumptions/`. Every path on this page, and in the prompts, is relative to that
  folder: the repository root.
- If you were not opened in it, look for it on the machine, or ask the person
  where it is. If it is not there, say so and propose cloning it, and wait for the
  go-ahead. Work from its root from then on.
- Check that Navigate is installed, from the root: `python -m navigate --version`.
  If it fails, the steps are in `README.md`, section "Installation" (Python 3.13
  in its own environment, then `python -m pip install .` from the root), with a
  slower walk-through in `docs/tutorials/getting_started.md`. To see the results
  as charts the person also needs `python -m pip install lantern-zcs`. Show the
  person the commands and wait for the go-ahead before installing, upgrading or
  creating anything. Do not build a deck until Navigate runs.
- **On Colab** (Session 5's setup cell has run when `/content/navigate-zcs`
  exists): that folder is the root, and Navigate, Lantern and Horizon are
  installed. You work in the notebook: run every command in a code cell, with `!`
  in front (`!python -m navigate ...`), and write each file of the deck with a
  `%%writefile <path>` cell. The session forgets its files when it ends: at the
  end of your report, remind the person to download
  `simulations/user/my_simulation/` and `simulations/user/my-notes.md`.

## How Navigate works

- A deck is one `.nav` file plus the `.inc` files it includes. The syntax is
  explained in `docs/reference_manual/overview.md`, and every node type (Fleet,
  Vessel, Route, Port, Fuel, Plant, Producer, Regulation, ...) has its own page in
  `docs/reference_manual/`.
- `assumptions/` is the data library. `Load DefaultCalibration` reads the module
  file `assumptions/modules/default_calibration.inc`. `Import Fleet
  "tanker_127k_dwt"` reads one node from `assumptions/defaults/Fleet/tanker_127k_dwt.inc`;
  `Copy Vessel "a" "b"` imports node "a" under the new name "b".
- These decks run. Read the one closest to your case before writing a file of the
  same kind:
  - `docs/notebooks/notebook_1/copper_trade/`: Session 1's copper trade, the
    template for named ports (fleet, route, ports, fuel production, regions,
    producers, fuel delivery, EU policy), which the specific-trade prompts follow.
    Its `.unc` file and `includes/levers.inc` show how a deck takes levers;
  - `docs/notebooks/notebook_2/global_case/`: Session 2's world fleet from the
    library's modules, under no, mid and strong global regulation, on a yearly or
    a coarse time grid (`--set GRID=yearly` or `coarse`);
  - `simulations/examples/example_1`: two fleets of two ship sizes on two connected
    `LINER` routes that share a port (a mainline and its feeders);
  - `simulations/examples/example_2`: one fleet on a `TRAMP` route between five
    ports, where only some ports bunker the new fuel;
  - `simulations/examples/example_3`: two fleets of the same classes in one
    market, one fitting efficiency measures and the other not.

  Examples 1 to 3 are a few ships each, not a market segment: unless the prompt
  rebuilds one of them, do not copy their fleet size (and, as below, none of their
  numbers). `simulations/scenarios/` holds the reference scenarios: business as
  usual and four proposals for the IMO Net-Zero Framework, each one file in
  `0_includes/`.
- Run a deck from the repository root, in the environment where Navigate was
  installed from this repository:

  ```bash
  python -m navigate <path to the .nav file> -d ./assumptions
  ```

  `python -m navigate` run from the repository root uses this repository's code;
  the shorter `navigate` command may point to another copy. If you cannot run
  terminal commands, give the exact command, wait for the person to paste back the
  end of the output, and fix whatever it reports.
- A run writes `<deck>.log` and `<deck>.parquet` next to the `.nav`. The end of the
  `.log` has a "Log summary" with the number of warnings and errors and the list of
  unique warnings. Some come with the library and are expected on any deck built
  from it ("Does not have convex load functions" on some library vessels, a
  feedstock over-used by a library producer): report them,
  but do not try to fix them. The same feedstock warning on a producer you wrote
  yourself means its feedstock ceiling binds: report that as a result.
- The `.parquet` file holds every result, one row per series and date.
  `docs/reference_manual/results_file.md` lists every series, its unit and its
  keys, written `kind.attribute` (`global.total_equivalent_wtw`,
  `fleet.consumed_energy` per fuel, `fleet.existing_vessels` per vessel), in
  tonnes, GJ and currency a year: convert to kt, Mt or PJ when you report. Read
  numbers from it with polars, as that page shows (on Windows, set
  `PYTHONUTF8=1` first, or printing a table can fail); `python -m lantern <deck>.parquet`
  opens the charts in a browser.

## Where the deck goes

Build the deck in the new folder the prompt names, under `simulations/user/`, with
the `.nav` file named after the folder and its `.inc` files in `includes/`. If that
folder already exists, add `_2` to the name (then `_3`, ...), name the `.nav` after
the folder you actually use, and say which one it is. When the prompt names the
decks itself (for example two decks to compare, each with its own name), use its
names instead. Write nothing outside that folder: do not change, move or delete
any file already in the repository.

When the question is whether something makes a difference (a policy, a price, a
technology), build the deck without it as well, differing in one Include line,
and propose both in the case sheet.

## Numbers

Every number must come from `assumptions/` and be referenced by name
(`Forecast("...")`, `Curve("...")`, `Variable("...")`), never copied in as a
literal. Where the library itself stores a plain number (the conversion costs in a
Fleet file, the time at sea in a Route file), copy it with a comment naming the
file it came from. The global fuel standard has no library file: copy its
Regulation and Forecasts from `docs/notebooks/notebook_2/global_case/includes/`
(`mid_regulation.inc`, `strong_regulation.inc`) or from a proposal in
`simulations/scenarios/0_includes/`, with a comment naming the file, and set their
Jurisdiction to your own ports; they count as sourced, not INVENTED.

The person may give numbers of their own, in the prompt or in answer to your
questions, and ask for them to be used. Use those as given, in place of the
library's, and mark each one GIVEN in a comment where it appears, with what the
prompt calls it; list them in the `.nav` header next to the INVENTED ones. They
are the person's to source: do not swap them for library values. If one is far
from the library's, say so once, in the case sheet.

Navigate reads each number in the unit its property expects, and has no units of
its own to check them: the reference manual gives the unit of each attribute, and
each library file states it in its header (`# Unit: USD / ton`). Money is in US
dollars of 2024, the library's reference year. When you ask the person for a
number, give Navigate's unit for it ("the fuel oil price, in USD per tonne"). When
they give a number in another unit, currency or year, convert it and keep the
original with the conversion, so that they can check it:

- in the comment where the number appears: the original value with its unit (and,
  for money, its currency and year), each factor with its source, and the result,
  for example `# GIVEN: 12 USD/GJ x 41.2 GJ/t (lower_heating_value_oil) = 494.4 USD/t`;
- in the `.nav` header, one line per converted number, with the other GIVEN ones;
- in the case sheet, for the person to check and confirm before you build.

Take physical factors from the library where it has them (a fuel's
LowerHeatingValue, a ship's capacity). The library holds no exchange rate or
price index: ask the person for the one to use, or propose one with its date and
source. If a unit, a currency or a year is missing or can be read two ways, ask
rather than guess. Never convert a number without saying so.

A fleet is a market segment owned by many companies: hundreds of ships, or a
share of a library class, never one company's fleet or a single ship. Navigate
decides for the segment as a whole, in fractions of ships, so a case about one
owner's few ships is outside what it answers: say so, and model the segment those
ships belong to. When the person asks for the few ships all the same, as the
prompts that rebuild examples 1 to 3 do, build them, and say once that the results
are in fractions of ships.

Take structure from the example decks and none of their numbers, unless the
prompt gives them as its own: they hold values that exist nowhere in the library,
and in the file they look exactly as authoritative as a library reference.

Anything the library genuinely lacks (a port-to-port distance, a fuel transport or
port handling cost, the size of a fleet that is not the whole world fleet) is left
out where the model allows it, or marked INVENTED in a comment where it appears,
and listed in the `.nav` header.

## Deck rules

- The `.nav` DEFINE and EVENTS blocks accept only `Include` and `Load`, and only
  the `.nav` may hold them. Every node declaration, `Import` and `Copy` goes in an
  `.inc` file it includes.
- A node must exist before a block or a command refers to it, and a wildcard block
  (`Plant "*europe" {...}`) changes only the nodes the deck has declared above it,
  not those its references bring in; one that matches no node stops the parse
  (declare the named Port nodes before a `Port "*"` block). So import the nodes you
  will set by name, as
  copper_trade's `fleet.inc` imports its vessels, and write `Import Forecast "x"`
  before a `Forecast "x" {...}` block that changes a library forecast.
- Table rows end with `;` and separate their cells with commas:
  `"01-01-2026", 91.55e6;`. Numeric x-values in a Forecast or Timetable are years
  since the start. `%NAME%` is a placeholder filled by `--set NAME=VALUE`; keep `%`
  out of comments.
- A deck on a trade of its own imports the library's Fleet for its class and
  restates what makes it this trade: `InitialVessels`, and `Orderbooks` at 0 (one
  per vessel), as copper_trade's `fleet.inc` does: the library's are sized for the
  whole world. When the case renames its fleets or vessels, or leaves out a design
  the library Fleet holds, `Copy Vessel` the designs it keeps and write the Fleet
  block from the library's Fleet file instead. A vessel's engine power sits in the Converters it names
  (`PropulsionConverter`, ...): to resize a copied vessel, copy its Converters too
  and point the copy at them.
- The library's operational profiles are world-average patterns between two
  abstract ports (`port_global`, `port_europe`) that exist for regulatory scope,
  not places on a map. A deck on named ports builds a `LINER` route between them
  with `set_distance`, `set_speed`, `set_port_duration` and `set_utilization` per
  leg, taking the speed and time in port from the profile, as copper_trade's
  `route.inc` does (its comment shows the arithmetic): the most common speed of the
  profile's speed Curve, and days in port per call = (1 - TimeAtSea) x 365 / port
  calls per year. Mark the sea distance INVENTED.
- Ships that work between a region's ports in no fixed order, or inside ports
  (tugs, harbour ferries), take a `TRAMP` route, as example_2 does, with TimeAtSea,
  speeds and utilisation from the class's profile. `set_distance_share` splits the
  sea miles between port pairs (required for every pair; `"*", "*", 1` shares them
  equally) and `set_port_calls` the time in port (one call a year per port by
  default).
- A deck on named ports also rebuilds the other parts copper_trade has, with its
  own values: the ports, the fuel delivery (how fuel travels from the plants to each
  port) and the regions (where the fuels are made).
  - Fuel oil and LNG are `LiquidMarket` fuels: no plant makes them. Each port that
    sells one sets its price and upstream emissions, `set_fuel_price` and
    `set_fuel_wtt`, from the library's forecasts, as copper_trade's `ports.inc`
    does; without a `set_fuel_wtt` its upstream emissions are 0.
  - Every fuel can be bunkered at every port unless the deck says otherwise
    (`set_allow_bunkering` defaults to TRUE). Say for every fuel at every port
    whether it may be bunkered.
  - A plant's fuel reaches every port that allows it; without `set_fuel_transport`
    and `set_fuel_distance` to that port it arrives at no cost. Give a transport and
    a distance for every plant and port, as copper_trade's `fuel_delivery.inc`
    does, with the transport's cost set on the Region.
  - `Import Region` brings only the region's own lines (power prices and grid
    emissions; for Europe also the used cooking oil cost and the FAME process, so
    a deck without FAME declares `Region "europe"` itself with the lines it needs,
    as copper_trade's `regions.inc` does); the
    other process costs and most feedstocks are in the `Region "*"` block of
    `assumptions/modules/default_region.inc`, so restate the lines your plants use:
    every process in each plant's chain, the hydrogen and electrolyser stages
    included, not only the step the plant is named after. A process left out costs
    nothing and uses no power, and nothing warns. Navigate drops every node no plant,
    fleet or policy reaches, and a line naming a dropped node stops the parse: a
    region may name only the Sources its plants use. An imported region's lines
    name both `Source "grid"` and `Source "renewable"`, so when your plants use
    only one, declare the region yourself with the lines you need, as
    copper_trade's `regions.inc` declares `europe`. `Load DefaultSource` and
    `Import Source` declare the same nodes: use one or the other.
  - A plant you Import or Copy brings no Region, Source or CostOfCapital: the
    library sets those in `assumptions/modules/default_plant.inc` by wildcards on
    its own plant names. Set all three on every plant, as copper_trade's
    `fuel_production.inc` does; a plant without a cost of capital is financed at
    0 %. The regional plants (`plant_*_europe` and the like) are not files either:
    write the same `Copy Plant` lines.
  - Give the fuel producers a share of the library's feedstock ceilings
    (`set_feed_limit`), marked INVENTED, as copper_trade's `producer.inc` does. The
    library's ceilings are what all shipping may use, so size the share to the
    fleet: roughly its first-year energy divided by world shipping's, about
    13,000 PJ in 2026. A larger share hands a small fleet the world's biomass, and
    the answer follows the feedstock rather than the question. Never raise it to
    make a fuel appear. Estimate the first-year energy from the class's fuel use
    before the first run; after it, check the estimate against the results and
    say if it is off by more than a factor of two.
- The library's biogenic CO2 pool (`carbon_dioxide_biogenic_availability`) grows to
  350 Mt a year by 2050. Use it as it is unless the prompt says otherwise:
  copper_trade holds it flat at its 2026 value by choice.
- When the case puts fuel production in a country the library has no region for,
  declare a Region of your own with the lines of the nearest library region,
  marked INVENTED. The library makes FAME in Europe only: elsewhere it is a
  European import, or a copy of Europe's lines marked INVENTED.
- A Regulation or Levy you write covers no ship unless it says
  `set_include_vessel("*", TRUE)` (or names the vessels). The library's `eu_ets` and
  `fuel_eu` already cover every ship: to cover only some, write
  `set_include_vessel("*", FALSE)` first, then the vessels it covers. The simplest national
  carbon price is a copy of the library's `eu_ets` Regulation with its Jurisdiction
  and RemedialCost changed. A copied or imported library node brings every
  reference it makes: copying `eu_ets` needs all the fuels it names to exist, so
  import every one your deck does not already have rather than deleting lines from
  the copy. Node names are unique across node types: a Regulation cannot share its
  name with the Forecast that sets its price.
- With AllowSpeedManagement on, the ships may sail faster than the route's speeds,
  not only slower. Check `fleet.actual_speed` before reading energy use or ship
  counts.
- A deck that changes a vessel's CostOfCapital should set the Fleet's
  TechnologyCostOfCapital explicitly: without it, efficiency technology is financed
  at each vessel's own rate and inherits the change.
- When the case's ships fall between two library classes, take the nearest class
  by size and say so in the header; resizing it makes its values INVENTED.
- When the case states a change that can be read two ways ("20 % stricter": deeper
  reductions, or a lower limit), ask which, and write the reading down in a
  comment.
- Session 2's coarse grid (`time_steps_coarse.inc`: 2026, 2027, 2030, then every
  four years) has no step in 2028 or 2029, so a policy that starts or changes then
  is never simulated. Add a `Date` for that year to every deck you compare, and say
  so; when the prompt fixes the grid, keep it, and say which policy dates fall
  between steps. A sum over a coarse grid weights each step by the years until the next step,
  and the last step by one year: say so next to the sum.
- A deck built on the library's modules loads what every library deck needs, as
  the reference scenarios' `.nav` files do: `DefaultModelDefinition` and
  `DefaultCalibration` (last) in DEFINE, and in EVENTS `DefaultTimeStepYearly`,
  or the time grid the prompt names.
  `DefaultCalibration` sets the decision behaviour with wildcards that only match
  nodes already declared, so it goes after your own includes; a deck that sets its
  own sensitivities, as examples 1 to 3 do, leaves it out. It fails on a deck
  with no Producer (every fuel bought at a set price): restate its `Port` and
  `Fleet` blocks in an `.inc` of your own instead.
- Load `DefaultConverterAvailable` only on a deck with the library's
  twenty-three fleets: it phases alternative vessel types in with wildcards like
  `Fleet "tug*"`, which stop the parse on a cut-down deck. Without it every vessel type is orderable from year one: say so
  in the `.nav` header.

## Before you say it works

Run the deck (or have the person run it) as above. Report the exit code and the
warning and error counts from the Log summary. Then give what the prompt asks for,
from the `.parquet` file, and at least the fuel mix in the first year and the
last. Say plainly whether anything actually switched.

Things that are easy to misread:

- A methanol or ammonia ship can run entirely on its oil pilot fuel, and does when
  no alternative fuel is on offer. A growing number of these ships is not a fuel
  switch: judge it from `consumed_energy` per fuel, not from the ship count.
  `fuel_type_energy` cannot tell fuel oil, FAME and e-diesel apart: all three are
  of fuel type OIL. A `vessel` series is one ship: the `fleet` series are the
  totals.
- A bunker price of 0 for a fuel at a port (`port.bunker_price`) means there is no
  supply of it, not that it is free; a fuel never supplied there has no series at
  all. So does a price far below what making the
  fuel costs, close to the delivery cost alone, in a year before any plant
  produces it. `plant.investment_cost` gives each plant's levelised cost per ton
  every year, even when none is built: it says how far such a fuel is from
  competing. Per GJ, divide by the fuel's `lower_heating_value` from the file's
  metadata.
- Newbuilds, speed management and plant building start at the second time step:
  quote the second step if the first is asked for. Whether a plant was built shows
  in `producer.development`.
- The Log summary does not count a bunkering step that failed to converge: it is
  logged as INFO. Search the `.log` for "convergence status: Failure" and report
  the years it names.
- Fuel burnt in tonnes is `consumed_energy` divided by the fuel's
  `lower_heating_value`.

## Then prepare the case's prompt bank entry

The prompt bank grows from the cases people build. Once the decks run cleanly,
end your report with a section headed **Prompt bank entry**, ready to paste:

- the index line: the family, the question, the scale, the ships, the policy, what
  the case changes, and "built <date>";
- the model you took (a bank entry), or "none close" if no entry was;
- the case sheet as approved, written as the differences from that model
  ("Variant of <entry>, with these differences: ...");
- the test result: exit code, warnings and errors per deck, and the first-year
  well-to-wake intensity and energy.

If no entry was close, or the deck needed a structure that none of them has, also
write the full prompt that rebuilds the deck as it now is, in the style of the
bank's full prompts.

## Then offer an explanation notebook

Once the deck runs and you have reported, ask the person whether they also want an
explanation notebook for the case. Build it only if they say yes; the deck is
finished either way.

On Colab, write no new notebook: add the same cells at the end of the notebook
you are working in, under a heading `## Explore my case`, with `ROOT` set to
`/content/navigate-zcs/simulations/user`, and leave out the picture (it needs a
browser the session does not have). The rest of this section holds for both.

The notebook, `explore.ipynb` in the deck's folder, follows Session 1,
`docs/notebooks/notebook_1/notebook_1.ipynb`: copy its cells and adapt them to
this deck, rather than writing new machinery or new kinds of figures. Keep to this
deck's facts: every number it quotes comes from the deck or from your run. Keep its
prose to the minimum: short lists rather than paragraphs, at most one sentence
under each figure, and no explanations of Navigate (the sessions give those).

1. **The case**: a picture of the case, then what the case is (the ships and how
   many, the ports, the fuels that can compete, the policy and whom it covers) and
   which numbers are INVENTED or GIVEN (the library's are neither).
2. **STEP 1: Setup**: Session 1's setup cell, `# @title` line included, with
   `ROOT` set to the folder that holds the deck's folder, and no clone, install or
   copy. `ASSUMPTIONS_DATA_DIR` is the absolute path of the repository's
   `assumptions/` (Horizon runs Navigate from its own folder). Keep
   `scenarios`, the `parquets` folder and `show()` as they are, and add these
   lines after the imports:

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
   (`docs/notebooks/notebook_2/notebook_2.ipynb`, setup cell), reading the
   grammar from the repository's `syntax/vscode/syntaxes/navigate.tmLanguage.json`
   by its absolute path.
3. **The deck**, right after the setup cell, so the person sees the deck at once:
   one markdown line, then a code cell calling `show_files()` with a tab per file,
   coloured as in VS Code: each `.nav` first, then each file in `includes/` under
   its own name, in the order the deck includes them. When the case has several
   decks, pass `against=` the first one, so each tab marks what the others add.
   Leave out `levers.inc` and the switch files; STEP 3 shows them in use.
4. **STEP 2: Run the case**: Session 1's STEP 2 cell: `!{PY} -m navigate <deck>.nav`,
   `!{PY} -m lantern <deck>.parquet --scale 0.8` with its three plots in this order
   (emissions, transport costs, fuel consumed), `show(...)` and `open_viewer(...)`.
   Copy `docs/notebooks/notebook_1/copper_trade/plots.yaml` into the deck's folder
   and replace `example_4` in its `customize_runs` with the deck's name. When the
   case has several decks, run each one and show them side by side.
5. **STEP 3: Local sensitivity analysis**: Session 1's lever cell: `SCENARIO`,
   `RESET`, one multiplier per lever under the header comment `suggested span  what
   1.0 means in the deck`, the switches under `the switches: 0 or 1`, then
   `!{PY} -m navigate <deck>.unc --name {SCENARIO}` with one `--set` per lever and switch,
   then the `scenarios` list and Lantern's three plots of the runs so far, as
   Session 1 draws them. Write `<deck>.unc`, the deck with
   `Include "includes/levers.inc"` last, as copper_trade's `.unc`: a `%NAME%`
   multiplier on each INVENTED value and on the inputs the case's question turns
   on (a fuel price, a policy's level). A lever multiplies a Forecast or a
   Variable, so keep the values you want as levers in Variables. Switches (a policy
   on or off, a jurisdiction) pick one of two files, `<switch>_0.inc` and
   `<switch>_1.inc`. Check that the `.unc` with every lever at 1.0 and every switch
   at 0 gives the `.nav`'s results.
6. **STEP 4: Global sensitivity analysis with Horizon**: always included, as
   Session 1's two cells. The `%%writefile levers.hor` cell has one
   `ContinuousParameter` per STEP 3 lever, `TRIANGULAR(low, 1.0, high)` over its
   suggested span (`LOG-TRIANGULAR` when the span covers a factor of ten or more),
   `emissions_low = MAXIMUM` where the high end lowers emissions, and only the
   lever the case's question turns on `active = TRUE`; one `ScenarioParameter` per
   switch, `active = FALSE`; and Session 1's `Horizon` block with
   `UncFilePath = "<deck>.unc"`. The next cell runs `!{PY} -m horizon check`, `run`
   and `collect`, then draws the study against the reference with Lantern, as
   Session 1's does. If `horizon-zcs` is not installed, ask the person before
   installing it; the step stays in the notebook either way.

Every code cell is Session 1's, with the same helpers, comments and variable names,
and every command written `!{PY} -m navigate`, `!{PY} -m lantern` or
`!{PY} -m horizon` rather than `!navigate`. Change only the deck's name, its
levers and its switches. The markdown above each step is Session 1's, cut to what
this case needs.

The picture is drawn by a script you write in the deck's folder,
`figures/make_case_map.py`, which reuses the map code in
`docs/notebooks/notebook_5/figures/` rather than starting from nothing (read its
`README.md` first; it needs matplotlib, so ask before installing it):

- A deck on real ports gets a map: import `make_gulf_asia_map.py` as a module and
  use its basemap (`ne_110m_countries.geojson`), its label solver and its check
  that every voyage stays at sea, with your own window, ports and production sites.
- A deck without geography (`port_global`, `port_europe`) gets a schematic: take
  `make_two_fleets_schematic.py` as the model, and show the fleets, the fuels and
  where the policy applies.

If the map's sea check fails at that scale (a narrow sea, such as the Gulf of
Finland), or you cannot fit the map to the case's ports, draw the schematic
instead, with the ports in sailing order.

Rasterise the SVG with `render_map_png.py`, after setting `render_map_png.STATIC`
and `render_map_png.HERE` to your `figures/` folder, so that nothing is written
under `docs/`. It needs Chrome, Chromium or Microsoft Edge; if there is none, say
so and leave the picture out. Put the PNG in the notebook's first markdown cell as
a base64 image, written as ONE string in the cell's `source`, with `nbformat`.

Execute the notebook once before handing it over, with `PYTHONUTF8=1`: `jupyter
nbconvert --to notebook --execute --inplace`, or `nbclient` with the `python3`
kernel, Horizon's study included. Check that no output shows an error. The
outputs show paths on the person's machine: say so, and that clearing the outputs
before sharing the notebook removes them.

## Then offer a notebook on how the deck is built

After the explanation notebook, or instead of it, offer a second one: Session 3,
`docs/notebooks/notebook_3/notebook_3.ipynb`, run on this deck. It shows the deck
file by file and every number the run read from the library: ship costs and
technologies, fuel prices, production costs and feedstock caps, the policies,
and the owners' and producers' behaviour. Build it only if the person says yes.
On Colab, do not offer it: it is written for a local install.

Copy `notebook_3.ipynb` into the deck's folder as `how_it_is_built.ipynb`, with
its outputs cleared, and change only what ties it to Session 3's two cases:

- **Setup cell**: `ROOT` is the folder that holds the deck's folder, and
  `LIBRARY` the absolute path of the repository's `assumptions/`; no clone,
  install or copy; `%cd` into the deck's folder; the grammar read from the
  repository by its absolute path. Add `PY`, as the explanation notebook's
  setup does, and write every `!navigate` and `!lantern` as `!{PY} -m navigate`
  and `!{PY} -m lantern`. Quote the folder in `%cd "..."`: its path may hold
  spaces.
- **plots.yaml**: Lantern reads one `plots.yaml`, in the deck's folder. Append to
  it the groups of `docs/notebooks/notebook_3/plots.yaml` it does not have; keep
  the ones it has.
- **STEP 2**: `CASE` is the deck's name and `CASES` holds only this deck: its
  `.nav`, no options, and the log and results file next to it. Show the case's
  picture, `figures/case_map.png`, in place of the map that the cell takes from
  another notebook, or nothing if there is none. The cell lists the files the
  run read from its log: match the path as `(.+\.inc)$` after the keyword, not
  `\S+`, or a path with a space (a OneDrive folder) matches nothing and every
  later cell fails.
- **The deck's tabs**: `DECK_TABS` for this deck, in Session 3's groups (Fleet,
  Route, Fuel, Regulation, Behavioural traits, Events): each file of `includes/`
  and each library module the deck loads (`assumptions/modules/<name>.inc`),
  in the group its nodes belong to. A group the deck does not have is left out.
- **The fleet**: `FLEET` is the library class the case imports or copies, for
  the library's files. Replace the `!cd ... && grep` line, which does not run on
  Windows, with the same search in Python, for `Fleet "<FLEET>"` and, for a deck
  that copies the class's ships, `Vessel "<FLEET>`. The results name the deck's
  own fleets: filter the technologies cell on those.
- **Fuel production costs**: the cell keeps the plants whose name ends in
  `_europe`. A plant's name carries a region only when the deck writes one, so
  take the deck's plants by their names (`plant_<fuel>_<route>`, with the
  region's suffix if they have one) and rename `europe` and `plants_europe`
  after the case.
- **Emission factors**: a regulation that sets no warming potentials (CII
  counts CO2 alone) has none to look up: read them with
  `regulation["gwp"].get(gas, 1)`.
- **Behavioural traits**: the cell reads DefaultCalibration's sensitivities.
  When the deck sets its own instead, read those from its files (a node's name
  may hold any character: `"[^"]*"`), and leave out the panel of a sensitivity
  it does not set.
- **Prose**: keep Session 3's markdown; change only the sentences that name its
  two cases. A cell that has nothing to show for this deck (no policy, no
  feedstock cap) gets one markdown line saying so, in place of the cell. Drop
  the Colab badge and the list of workshop sessions: they open Session 3, not
  this deck.

Execute it as the explanation notebook, and check that every cell drew its plot
or its tabs.

## Improving this page

End your report with a short section headed **For building-a-deck.md**: anything
you had to work out, or got wrong first, that this page should have told you,
written as the sentence you would add here. Leave it out if there is nothing.

Then add those sentences to `simulations/user/my-notes.md`, creating it if it is
missing, each with the date and the case it came from. git does not track that
folder, so the notes stay on the person's machine, and your next build reads them.
Skip a lesson the file already holds, and keep the file under 50 lines: when it
grows longer, merge the lessons that say the same thing. Tell the person in one
line what you added.
