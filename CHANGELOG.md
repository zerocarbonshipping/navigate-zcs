<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Changelog
All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
A patch release keeps every deck running; any other release may break old
decks. `CONTRIBUTING.md`, Versions and releases, says what each release may
change.

<!-- What gets an entry: CONTRIBUTING.md, Changelog. -->

## [Unreleased]

### Added
- The `BunkerOptions` attributes `AnnualAnticipation` and `AnticipationPeriod`,
  set together, let the expected bunkering hold every date of its first years
  and one date per calendar period after them; unset, it holds every date.
- The `.log` file gives the size of each bunkering LP once it is built, its rows,
  columns and nonzeros, with the scope and date it is built for.
- `--threads N` sets the number of threads of the LP solver, overriding the
  deck's `BunkerOptions` `Threads`.
- The fleet attribute `SpeedBins` sets the number of mean speeds offered to
  each vessel type under speed management: an odd number, at least 3, 17 by
  default.
- `fleet.ship_years` and `vessel.ship_years` give, under speed management, the
  ship-years the work of a ship took at the speeds sailed: 1 where it sailed at
  the speed the fleet was sized for.
- The `ModelDefinition` attribute `EndDate` ends the time steps and the results
  at a date of the deck before its last; the expectations the fleets and
  producers decide on still reach the last date. Events after it never apply.
- The `ModelDefinition` attribute `DiscountRate` discounts the costs of later
  years in the bunkering the fleets and producers foresee, and so what a plant
  earns in its later years against its capital; 0 by default.
- The plant attributes `SiteCapacity` and `SiteCapexFactor` give a plant type
  site tiers, bands of sites at a rising factor on its CAPEX that its orders
  use up; `plant.site_capex_factor` reports the factor of the cheapest left.
- `booking_error`, `overburned_energy` and `booking_window`, of `vessel`, `fleet`
  and `global`, and `vessel.booking_cap_price` report how the energy booked
  differs from the energy demand; a warning names the rows booked below zero.
- A producer may have an EPC sector (EPC sector in the producer page):
  - `EpcCapacity` gives it a capacity, in the capital of the plants it can
    deliver a year, that the plants it orders take and pay for at a price
    rising with the share used: `EpcMargin`, `EpcNormalUtilization`, `EpcTiers`.
  - The capacity grows where the sector invests, by at most `EpcMaximumGrowth`,
    and decays by `EpcDecay`, faster where it idles: `EpcIdleShare`,
    `EpcIdleDecay`.
  - `producer.epc_capacity`, `epc_investment`, `epc_utilization` and
    `epc_slot_price` report it.

### Changed
- A fuel from producers is one market, which all its plants in service supply
  to the vessels at every port selling it. Its `port.bunker_price` is no longer
  the levelized cost of the plants serving the port, but the port's handling
  cost plus the market's price:
  - the operating cost of the dearest plants in use, while supply is unsold;
  - where the vessels use it up and would buy more, what a ton saves the next
    buyer on other fuels and regulations, less its handling cost and levies on
    the ton, which can be far above any plant's cost;
  - where none buys it, anywhere from what a first ton would save a vessel,
    less the same, and at least 0, up to the cheapest plants' cost;
  - where the vessels buy exactly what the plants in use make, anywhere
    between the prices on either side.
- A scarce fuel goes to the vessel types that value it most, not in proportion
  to their needs. Where they value it alike, which of them bunkers it is one of
  the equally cheap solutions below.
- A port sells a fuel from producers only where a producer of the fuel exports
  to it: to every port allowing the fuel alike, or by the export weights where
  any is positive. The weights no longer split a producer's fuel among the
  ports, but weigh the cost and WTT emissions of delivering it to each.
- A ton of a fuel from producers carries the same `port.bunker_wtt` at every
  port selling it, the average of its plants', unless the port sets its own.
- A finite `set_bunkering_limit` holds all vessels at the port together; where
  it binds, it adds its value per ton to `port.bunker_price` and the fuel
  expenses there, and fuel it keeps out is left for the other ports.
- A producer orders plants on what the bunkering foreseen to the last date buys
  from them at prices that pay for their capital, within its feed limits and,
  where it has one, its EPC sector's capacity.
- A fleet converts vessels to a fuel only within its share of the fuel left
  spare the time step before, in the fuel's market and under the bunkering
  limits of the ports it calls at.
- A producer's plants delivered within the time step they are ordered at, as
  with a `LeadTime` shorter than the step, count in its `production_energy`,
  `feed_mass` and `plant_tied_capital` from that step, where they already
  supply the fuel; plants delivered past their `Lifetime` are decommissioned at
  once.
- A plant whose `LeadTime` plus `Lifetime` does not exceed its `LeadTime`
  rounded up to whole years runs; it no longer stops the run.
- `set_fuel_price` on a fuel from producers is an error: mark the fuel
  `LiquidMarket = TRUE` to price it at the port, or remove the price.
- `computational_time` books the fuel markets to `PRODUCER_EVOLUTION`.
- A run returns the equally cheap bunkering solution the solver ends at, with
  no rules choosing, and solves the LP faster. Results at such ties move, and
  can differ by solver, version, `SolverMethod` and deck order (`BunkerOptions`
  page):
  - how a vessel splits a fuel of one price among ports, and with it what a
    bunkering limit leaves spare for fuel conversions;
  - the price of a fuel no vessel buys, or of one the vessels buy exactly all
    of;
  - which of the vessel types valuing a scarce fuel alike bunkers it;
  - how a binding `FLEXIBLE` regulation's cut is split among vessel types, and
    with it the flexibility and surplus units;
  - which of two speeds of the same cost is sailed.
- Under speed management, the bunkering chooses each vessel type's speed for the
  year with its fuel, among `SpeedBins` speeds within `MaximumSpeedChange` of
  last year's, and the fleet is sized for the speed chosen. Such decks move.
  - `RouteSpeedOptimal = TRUE` has a vessel type sail its route's speeds through
    the first year it is expected in service under speed management with a
    `MaximumSpeedChange` above 0, takes them as optimal at that year's prices of
    the fuel each speed burns and the allowance its work earns, and moves the
    speed only as prices move.
  - `cargo_charter_rate` and `investment_freight_rate` of such a vessel type
    count the charter of the ship-years its expected speeds take.
  - The bunkering the fleets and producers foresee for a later year may move the
    speed `MaximumSpeedChange` further for each year ahead, out to the technical
    speed limits, and its mean over the year's work by no more than
    `MaximumSpeedChange` from the year before.
  - A `TRANSPORT` or `TRANSPORT_NOMINAL` regulation holds such a vessel type to
    the allowance of its work at each speed the bunkering can choose, and its
    allowance, compliance and flexibility results are those of the speed sailed.
- Where the vessels of a type carry different technologies, the bunkering may
  buy fuel beyond their energy demand, up to `booking_window`, and under speed
  management the fuel it buys can differ from the energy demand at the speeds it
  chooses, by `booking_error` (`Technologies` in the fleet page). Results move
  where a fleet with `Technologies` manages its speed, and where an expected
  bunkering burns up to a window.
- A technology's saving is valued as follows (`Technologies` in the fleet
  page), and results move wherever a fleet has `Technologies`:
  - on each group of a vessel type's vessels carrying the same technologies, at
    the speeds foreseen for each year, not on the type's average vessel at the
    year's starting speed;
  - where the bunkering foreseen would burn beyond a type's energy demand if it
    could, only on the vessels burning more than the type's average vessel;
  - except for a vessel type with no vessel in the bunkering foreseen, which is
    still valued on its average vessel at the year's starting speed.
- An infeasible bunkering problem:
  - names the date of the time step in its error message;
  - ends each constraint and variable name, in the message and in
    `bunkering_infeasible.ilp`/`.lp`, with the date of its year, as
    `tank_capacity("vessel","port",0,"tank")@2031-01-01`, `2031_01_01` in files;
  - writes every year from the time step on into the `bunkering_infeasible.lp`
    of expected bunkering.
- The log line on energy rows without demand that keep their first prices
  names the date of the time step and the years of those rows.
- `AUTOMATIC` uses HiGHS where Gurobi has only a size-limited license, such as
  the one `pip install gurobipy` installs: an expected bunkering problem holds
  every year from the time step on, which takes even the example decks above
  its limit of 2,000 constraints or variables. `GUROBI` still uses it.
- The reference scenarios foresee the bunkering at every date of its first five
  years, then at one date per five calendar years (`AnnualAnticipation` and
  `AnticipationPeriod`, in `0_includes/anticipation_periods.inc`). Their results
  move, and a run takes half to two thirds as long.

### Removed
- The port command `set_bunkering_inertia` is removed, with the floor it set on
  a vessel's bunkering of a fuel: a decayed share of what it bunkered at the
  port the time step before. A deck calling it fails at that line; delete it.
- `BunkerOptions` `FairShareMaximumIterations` and `FairShareTolerance` are
  removed with the fair-share iterations and their log line; delete them.
- The fleet attribute `SpeedAlignment` is removed with its `SpeedAlignmentID`:
  the bunkering chooses the speed of every vessel type of a fleet on its own,
  as `INDIVIDUAL` had each keep its own. A deck setting it fails at that line;
  delete it.
- The `Producer` attribute `JumpStart` is removed with the producer's forecast
  of its own newbuilds: the fleets expect the plants it orders in the bunkering
  they foresee. Delete it from a deck.
- The `Producer` attributes `MinimumOfftakeDuration`, `FuelSensitivity` and
  `VariantSensitivity` are removed: a producer orders the plants whose fuel
  pays for them, not a split of its development by demand and cost. A deck
  setting one fails at that line; delete it. `DefaultCalibration` no longer
  sets them.
- The Producer attribute `MaximumDevelopment` and the result
  `producer.maximum_development` are removed. A producer without an EPC sector
  orders every plant that pays for itself; a deck setting `MaximumDevelopment`
  fails at that line: delete it, or give the producer an EPC sector.
- The results `bunker_supply_mass` and `bunker_supply_energy`, of `port` and
  `global`, are removed: a fuel from producers has one supply for all the ports
  selling it, not one per port.
- The result `producer.fair_share_fuel_fraction` is removed: a fuel's market
  decides by their cost which producers' new plants its demand goes to, within
  each producer's feed limits and, where it has one, its EPC sector's capacity.
- `bunkering_infeasible.lp` no longer holds the `bunker_peak` variables and
  their `bunker_below_peak` constraints.
- The results `fleet.optimal_speed` and `vessel.optimal_speed` are removed: the
  bunkering chooses the speed sailed, `actual_speed`, itself.
- The warning that a vessel does not have convex load functions is removed. A
  warning names instead a vessel type whose loads leave no cost of a ship-year
  at which its route's speeds are optimal, under `RouteSpeedOptimal = TRUE`.

## [1.1.0] - 2026-12-02

Writes results schema 1.

### Added
- `navigate --version` prints the Navigate version and the results file schema
  it writes, and the log file names both in its first line.
- `ModelDefinition` attribute `Currency`, `"USD"` by default, names the
  currency of every monetary input and result; the results file's units carry
  it, such as `EUR/t`, and the reference manual writes it `currency` (#793).
- `--set NAME=VALUE` fills in each `%NAME%` placeholder of the deck and its
  files, `Include` paths included, and stores the values as `params` in the
  results file metadata. A deck may end in `.unc` as well as `.nav`.
- `--name` and `--output-dir` name a run's output files and place them, so
  runs of one deck can share a folder; a run with `--set` writes its log into
  `logs/` and its results file into `parquets/` under the output folder.
- The editor syntax files in `syntax/`, for VS Code, PyCharm and Notepad++,
  highlight `%NAME%` placeholders, also inside strings but not in comments, and
  Horizon's `.hor` study files.
- Results file: every run writes all its results to `<deck>.parquet` next to
  the deck: every profile result
  of the global profile and of each fleet, vessel, port, plant, producer,
  regulation and levy, one row per series and date, the values as 32-bit
  floats, with the unit of each result and the fuel and emission constants in
  the file metadata. [Lantern](https://github.com/zerocarbonshipping/lantern-zcs)
  opens it to plot the results in the browser. The layout is described on the
  new reference-manual page "Results file".
- Vessel report property `InFleet`: whether the vessel is part of its fleet.
- Report commands take a fourth argument, `CUMULATIVE`, which reports a
  property accumulated over the time steps up to and including each date under
  its name prefixed with `Cumulative`: `add_fleet_property("*", FuelConversions, NONE, CUMULATIVE)`.
- The console prints the number of logged warnings at the end of a run,
  pointing at the `.log` file.
- Vessel report properties `SpeedEnergyIntensitySaving`,
  `OperationalEnergyIntensitySaving`, `TechnologyEnergyIntensitySaving` and
  `EnergyIntensitySaving` on `add_vessel_property`: energy savings per
  cargo-mile, counting the transport work lost when a vessel slows down.
- Report properties `ShorePowerEnergy`, `ShorePowerExpenses` and
  `ShorePowerEmission` at vessel, fleet and global level.
- `set_speed` on a `Route` takes a `Curve` of the share of a leg's sea time
  at each speed, and on a `TRAMP` route `set_utilization` takes a `Curve` of
  the utilization at those speeds, for ballast and laden sailing (#491).
- The `Saving`, `RemedialUnits` and `LevyUnits` report properties can now be
  requested; they used to produce no column.

### Changed
- The reference scenarios in `simulations/scenarios/` are `business_as_usual`
  and four IMO GFI proposals, each named by its IMO document, such as
  `mepc_85_3_8`; the three `basecase_*` decks are removed.
- A fleet decides on each of its `Technologies` by itself, on its saving
  against its cost, no longer on packages of them in CAPEX order. Uptake moves
  in every deck with technologies (#1065):
  - `TechnologySensitivity` is the odds ratio for a saving 10% higher relative
    to the cost, not for an NPV advantage of 5% of the ship's CAPEX; keep it
    above `1`. Half the vessels install a technology that saves what it costs.
  - A technology that saves nothing is not installed.
  - Vessels at a retrofit cycle retrofit only the gap between the share a
    technology pays back for over their remaining lifetime and the share
    already carrying it; they used to choose again among every larger package.
  - `set_newbuild_technology_limit` and `set_retrofit_technology_limit` scale
    down their own technology alone, whatever the others; vessels a retrofit
    limit holds back can retrofit at their next cycle.
  - `set_initial_technology_share` sets each technology's share as given; shares
    the packages could not hold were truncated, with a warning that is gone.
- The default fleets with speed management set `RouteSpeedOptimal = TRUE`:
  their routes' set speeds are taken as today's market optimum, so speeds
  start from them. Decks that load the default fleets move.
- The uptake of a `Technology` with `ShorePowerCapacity` responds to what the
  capacity saves in the ports a vessel calls at; it used to be valued at
  nothing. Decks where a port offers shore power move (#668).
- Technology, speed and newbuild decisions value energy, shore-power capacity
  and flexibility units at the prices of the step's expected bunkering, not
  smoothed over past steps; decks with regulation move (#1054, #957, #1038).
- `retrofit_technology_uptake`, which the `RetrofitTechnologyUptake` report
  property gave as the share retrofitted over the step, is a share per year,
  unit `1/year`.
- DSL attributes and commands are renamed to say what they set; an old name is
  a deck error. The results file keeps its series names. Write instead:
  - `Fleet` sensitivities: `InterFuelSensitivity` → `FuelSensitivity`,
    `IntraFuelSensitivity` → `VariantSensitivity`, `FuelConversionSensitivity`
    → `ConversionSensitivity`;
  - `Fleet` attributes: `FuelConversionMinimumAge` → `MinimumConversionAge`,
    `RetrofitFrequency` → `RetrofitInterval`, `AssumeReferenceSpeedOptimal` →
    `RouteSpeedOptimal`;
  - `Fleet` flags: `set_newbuild_available` → `set_allow_newbuild`,
    `set_conversion_available` → `set_allow_conversion`;
  - `Fleet` conversions: `set_fuel_conversion_cost` → `set_conversion_cost`,
    `set_fuel_conversion_limit` → `set_conversion_limit`;
  - `Producer` attributes: `FuelDemandSensitivity` → `FuelSensitivity`,
    `FuelCostSensitivity` → `VariantSensitivity`, `JumpStartFraction` →
    `JumpStart`;
  - `Producer` commands: `set_feed_constraint` → `set_feed_limit`,
    `set_export_distribution` → `set_export_weight`;
  - `Port` shore power: `ShorePowerConnectionShare` → `ShorePowerAvailability`,
    `ShorePowerCost` → `ShorePowerPrice`, `set_shore_power_emission_factor` →
    `set_shore_power_wtt`;
  - `Port` fuels: `set_bunker_price_overwrite` → `set_fuel_price`,
    `set_bunker_wtt_overwrite` → `set_fuel_wtt`, `set_bunkering_allowed` →
    `set_allow_bunkering`;
  - `Converter`: `set_consumption_ttw` → `set_ttw`, `set_slip_fraction` →
    `set_slip`;
  - `Emission`: `FuelType` → `SlipFuelType`, `GlobalWarmingPotential` → `Gwp`;
  - `Levy` and `Regulation`: `set_global_warming_potential` → `set_gwp`, and
    on a `Levy`, `Level` → `Rate`;
  - `Route`: `set_voyage_distribution` → `set_distance_share`;
  - `Tank`: `Size` → `Volume`.
- The results file keeps every series with a value other than zero; a series
  whose values all lay below 1e-5 in magnitude was left out (#911).
- An attribute that takes an integer rejects any other number, such as
  `3.000001`, which it rounded when within 1e-5 of an integer (#911).
- Values are no longer rounded to five decimals before they are compared:
  - the speed shares of a `Route` leg must sum to 1 up to floating-point
    rounding, not to five decimals;
  - `InitialSplit` (Fleet) rescales any positive total;
  - a vessel's load curve with a small concavity that rounding used to hide
    now logs the warning that its load functions are not convex;
  - a fuel conversion weighs a cohort's mean age and remaining lifetimes
    unrounded, which moves results by up to a few parts per million (#967).
- A vessel is at a retrofit cycle in the time step in which its own age reaches
  a multiple of `RetrofitFrequency` (Fleet), no longer a whole cohort by its
  youngest age (#974, #988):
  - a cohort retrofits the share of its vessels at a cycle, and converts the
    share at a cycle and at least `FuelConversionMinimumAge` old, which it
    tested by its mean age;
  - a 2e-5 change of `RetrofitFrequency` moved `example_1`'s fuel conversions
    by a fifth, and now moves them by 0.1%.
- A retrofit is amortized over the lifetime left at its vessels' mean age, no
  longer truncated to whole years (#988).
- `SolutionTolerance` applies to costs relative to the largest cost of the
  bunkering problem rather than in currency, so in decks with large fleets or
  high prices the solver's rounding no longer decides which solutions count as
  equally cheap. The results of the example decks and of the reference
  scenario `basecase_strong_regulation` are unchanged (#953).
- Time is counted in calendar years (#978):
  - A calendar year counts as exactly one year in ages and step lengths, so on
    1 January steps retrofit cycles and fuel conversions no longer come a step
    late in the years before a leap year; in `example_1` cumulative WTW CO2 +0.22%.
  - Numeric x-values in `Forecast` and `Timetable` tables are years since the
    start, no longer days.
- Building Navigate from source, as `pip install` of a checkout does, needs
  setuptools 77 or later; pip fetches it unless run with `--no-build-isolation`.
- The results `equivalent_wtt`, `equivalent_ttw` and `equivalent_wtw` of
  vessels, fleets and the global results are keyed by emission alone, summed
  over the fuels: the split between fuels followed the solver where two fuels
  burn alike in converters of different slip.
- A `Levy` charges the shore power drawn in its `Jurisdiction`, whatever its
  `Fuels`, counting the grid's emissions as WTT, so a TTW levy counts none;
  new result `shore_power_levy_expenses`. Decks with shore power under a levy
  move (#939).
- A producer's expected production follows each fuel's expected demand and
  spreads unused development evenly over its fuels, instead of following the
  plants built last; `JumpStartFraction` blends within a fuel only. (#882)
- A `Converter`'s `PowerCapacity` must be above 0 (#907).
- The default `other_electrical_power_capacity` is 0.1 MW instead of 0, so the
  default "other" vessels carry 0.1 MW of electrical converter power and cost.
- Every row of a `Table` ends with a `;`, and the cells of a row are separated
  by commas as in a list: `"01-01-2024", 1.0;`. A row without the `;` runs
  into the next, a syntax error at the next row's first cell. The committed
  assumptions, examples and tutorials are converted.
- The default library has no `user` and `installation` branches: default
  nodes sit at `<data_dir>/defaults/<NodeType>/` and modules at
  `<data_dir>/modules/`. Move an assumptions folder of the old layout up one
  level. A user file overlaying a default is replaced by an `Import` and the
  reassignments in the deck, or by an own assumptions folder passed with `-d`.
- `Load DefaultCalibration` sets ports' bunkering inertia (0.7 before) and
  fleets' `Inertia` (0.6 before) to 0; producers' `Inertia` (0.6 before) is
  removed (#1013). This moves the results of every deck that loads it (#9).
- A deck that needs the assumptions when no folder is given names the
  folder of the clone Navigate was installed from, with the command that sets
  `ASSUMPTIONS_DATA_DIR` on this system, or links the download of the
  installed version's assumptions (the dev branch for an unreleased version).
- `-p` writes the profile to `<name>.prof`, not `profile`, and an infeasible
  bunkering LP is written to `<name>_bunkering_infeasible.lp` and `.ilp`.
- The deck is read in three phases - collect every file into declarations and
  events, resolve which declarations the simulation holds, build the nodes -
  instead of acting on each statement as it is read. Nothing moves in the
  committed decks' results, but a deck author sees:
  - `End` is accepted and ignored, dates in an `EVENTS` file need no order,
    and a node block under `EVENTS` must follow a `Start` or `Date` (one
    before any date is a deck error at its line).
  - a node declared but not used is removed before any value is assigned, so
    its values are not checked; a reference it makes is looked up in the
    default library like any other, but one found nowhere is not an error;
    the warning listing such nodes reads "declared but not used"; an
    `EVENTS` block targeting only unused nodes is dropped with a warning, and
    one naming a node the deck never declared is a deck error at its line
    when the deck is read.
  - a wildcard node reference such as `Fuels = Fuel("*")` expands over every
    node of the type in the simulation, those pulled from the default library
    included; wildcards match as `fnmatch` does, so `?` matches any one
    character and `[abc]` a character of a set.
  - a reference under `EVENTS` to a node the deck does not declare pulls it
    from the default library when the deck is read and works, instead of
    failing at the first time step; `Copy` and `Import` under `EVENTS`, a
    `Date` inside a library file, a new node name or a wildcard matching
    nothing under `EVENTS`, and a `DEFINE`-only attribute or command used
    under `EVENTS` are all deck errors when the deck is read.
  - a command argument that names a node found nowhere is a deck error even
    when a later command rewrites the entry; an assignment overwritten later
    in `DEFINE` still pulls nothing.
  - a calculator a `DEFINE`-only command holds stays fixed against `EVENTS`
    even when a later `DEFINE` command rewrites the same entry.
  - a `Copy` of a calculator takes the bounds of its own holders only, not
    those of the source's holders.
  - a node referencing itself, directly, through a wildcard or inside an
    expression, is a deck error at the line of the reference.
  - the four deck error classes are one, `DeckError`; syntax errors quote
    the line with a caret and name what was expected; a wrong number of
    command arguments is reported as Python states it, at the deck line;
    `'Fuel' is not an allowed keyword in section EVENTS` becomes the
    attribute's own "does not allow setting ... in 'EVENTS'" message.
  - statements no longer need a line each; `yyyy-mm-dd` dates are accepted
    wherever a date is, quoted or bare; `%name%` is no longer a token.
- `MinimumOfftakeDuration` (Producer) accepts any duration above 0 instead of
  at least 1; a duration under one year counts as one year.
- A calculator (`Variable`, `Forecast`, `Curve`, `Timetable`, `Surface`)
  assigned in `DEFINE` to an attribute or command that `EVENTS` cannot change
  cannot be changed in `EVENTS` either; re-assigning its attributes there is a
  deck error.
- The `Route` types `ROUND_TRIP` and `REGIONAL_TRIP` are now `LINER` and
  `TRAMP`, named after the calculation, not the market segment; the old names
  are a deck error (#491).
- A calculator or expression whose value reaches an attribute's exclusive
  minimum or maximum, such as a zero `Variable` as a Plant's `Capacity`, stops
  the run with an error naming the node instead of being clamped onto it.
- An empty `InitialSplit` (Fleet), or one summing to 0, is a deck error at its
  line. Omitting `InitialSplit` still gives a uniform split.
- `CAPEX`/`OPEX` are now `Capex`/`Opex`, and report properties end in
  `Wtt`/`Ttw`/`Wtw` (`TotalEquivalentWtt`). An old report property spelling
  is a deck error at its line.
- An undersized converter raises a `PowerCapacityError` naming the vessel,
  converter, leg (by its ports), sailing condition or port (by its name), and
  the required and installed power, instead of an LP infeasibility. The check
  is also tighter:
  - port electrical demand must fit the onboard electrical converter even
    where shore power is available;
  - it holds for each sailing condition on a leg, not their mean.
- Fleet and global energy savings are energy-intensity savings against the
  energy the year-0 raw intensity would need for the transport work
  performed. The `fleet_energy_saving` and `global_energy_saving` plots follow.
- On `add_property` and `add_fleet_property`, the `*EnergySaving` properties
  are now `*EnergyIntensitySaving` (they stay on `add_vessel_property`), and
  `SpeedEnergyIntensitySaving` is new.
- The 18 timing report properties (`TotalTime`, `ExpectedBuildTime`, ...) are
  now `ComputationalTime`, one column per phase in `TimingID`:
  - with `BOTH`, it gives each time step's own time, without initialization or
    reading events, where `TotalTime` was the running time since initialization;
  - the computational-performance plots group the time into these phases.
- Three wildcard uses are rejected at their line: a glob as a command
  argument, a glob on a single-valued attribute (`Route = Route("r_*")`), and
  a node listed beside a glob that also matches it.
- A wildcard value that matches no node, such as `Vessels = Vessel("ghost*")`,
  reports "No node of type 'Vessel' matches the wildcard expression 'ghost*'.",
  as a wildcard block that matches no node does.
- A `Route`'s inputs are checked per leg, and these stop the deck (#491):
  - a command key pair that is no leg of the route, or a required leg left
    unset; `set_voyage_distribution` is required on every `TRAMP` leg;
  - an input the route type does not read, such as `TimeAtSea` on a `LINER`;
  - a speed `Curve` whose shares do not sum to 1, a `LINER` sailing a leg
    twice, or an `EVENTS` change to the number of speeds on a leg.
- Nodes that no chain of references connects to a top-level node are removed
  after `DEFINE`, with one aggregated warning. As a result:
  - a `Port` counts only through a `Route`'s `Ports`, not a `Jurisdiction`;
  - `EVENTS` statements targeting only removed nodes are dropped;
  - a command naming a removed node fails with a hint naming it;
  - an incompletely configured unused node no longer errors.
- On a `TRAMP` `Route`, the share set with `set_voyage_distribution`
  is the share of the sea miles sailed between the two ports, no longer of the
  sailing time. Results are unchanged where all legs sail the same conditions.
- Technology `Capex`/`Opex` enters the vessel cost metrics, so newbuild choice
  shifts. `TechnologyExpenses` replaces the never-populated
  `TechnologyNewbuildExpenses` and `TechnologyRetrofitExpenses`.
- Shore power is counted in `TotalConsumedEnergy`, `TotalFuelExpenses` and
  the `TotalEquivalentWtw` emissions, and so in the expense and Wtw plots.
- Fuel-conversion expenses are levelized exactly at the destination vessel's
  cost of capital and booked per service year. The old factor overstated them
  (about 21% at a 5-year window and 8% discount rate).
- The fuel-conversion business case compares the two vessel types' fuel costs
  over their common remaining-lifetime window.
- Rescaling `InitialSplit` by more than 1% is logged as a warning, so it
  counts in the end-of-run summary.
- A `Report` property request that matches no node logs a warning instead of
  silently producing no columns.
- The warning about a missing `TechnologyCostOfCapital` is removed; the
  fallback to the vessel's cost of capital is documented on the attribute.
- The fuel-conversion warning about differing installed power is logged once
  per vessel pair, and the fleet reference speed at a step with no vessels is
  NaN.
- The `.log` file is written in UTF-8, with convergence tables to three
  significant figures. Its summary comes after the plots, counts their records
  and how often each unique warning was logged, under `navigate.app.logs`.
- The command line logs its records, such as the fatal-error line, under
  `navigate.app.cli` instead of `navigate.__main__` (`__main__` under
  `python -m navigate`).
- An attribute's bounds reach the calculator it references when the
  assignment is read, so the calculator keeps them if the attribute is
  re-assigned later in `DEFINE`, as it always did across `EVENTS`.
- The minimum supported Python version is 3.13 (was 3.12).
- The 8 default bulk-carrier and tanker routes merge ballast and laden into one
  utilization per speed. At equal speeds energy and cargo miles hold, but a
  merged bin's lowest sailable speed shifts, nudging results slightly (#491).
- A regulation's default fuel WTT averages over every port on the vessel's
  route, each once, not only the jurisdiction ports, where it was 0 without
  supply. Results move where a route leaves the jurisdiction.
- A `Regulation`'s or `Levy`'s default fuel WTT is the plain mean, over every
  plant defined for the fuel, of its investment-time plus delivery WTT, not
  the port supply mix or installed plants; route ports weigh equally.
- A `Levy`'s `LowerThreshold` and `UpperThreshold` are measured per GJ of
  effective energy, (1 − slip) · LHV, as a `Regulation`'s intensity already
  is, so a threshold covers fewer emissions per ton of a fuel with converter
  slip, such as LNG.
- An `add_*_property` naming a property its command does not report stops the
  parse at its line, instead of dropping the column with an error in the
  `.log` (#105).
- A deck whose node reference is never resolved, such as a node passed where
  a name is expected, now stops at the referencing line instead of running
  with the reference ignored (#148).
- A deck that leaves a required attribute unassigned now stops with a one-line
  `Error:` message naming the node and the attribute, instead of a Python
  traceback.
- In the `.log` file:
  - an `Initialize model before start of simulation` heading opens the time
    steps, and the first time step's heading follows it, reading
    `Time-step: 0, current date: …` like every later one;
  - the time-step headings and the completion line log under
    `navigate.driver.run`, the initialization and post-processing headings
    under `navigate.simulation.time_stepping`;
  - the model's modules log under `navigate.simulation.<domain>.<module>`,
    such as `navigate.simulation.bunker.bunker_algorithm`.
- A path written with `./` or a doubled `/` in an `Include` or a report
  `Directory` now appears normalised in error and log messages, such as
  `/deck/includes/x.inc` instead of `/deck/./includes/x.inc`.
- Among equally cheap bunkering solutions, the one returned follows three
  rules and, within the limits the `BunkerOptions` page gives, no longer the
  solver, its version and build order (#499):
  - vessel types that could each cut the same emissions at the same cost
    under a binding `FLEXIBLE` `Regulation` each take the same share of their
    own room, so two identical types count the same emissions per vessel;
  - then a vessel's emissions under a `Regulation` are the least its fuels
    allow;
  - then the largest amount of a fuel it bunkers at one stop is as small as
    it can be, so it bunkers the same amount at stops that sell the fuel at
    the same price where nothing else limits them;
  - results move where the optimum or its prices were not unique; the page
    lists the five choices the rules leave to the solver;
  - `bunkering_infeasible.lp` holds a `bunker_peak` variable per vessel and
    fuel with its `bunker_below_peak` constraints, which serve the rule on
    the largest amount and limit no bunkering;
  - it also holds a `pooled_term` variable per `FLEXIBLE` regulation and
    vessel with its `pooled_term_definition` constraint: what the threshold
    constraint adds up;
  - a run takes 10 to 25% longer than in the release before this change.
- The fair-share iterations of the bunker algorithm end once the amount of
  each fuel a vessel bunkers at each port settles, its calls at the port
  taken together; a split that moved between two calls at one port kept them
  going. The convergence statistics in the log count per vessel, port and fuel.
- Remedial units below the `SolutionTolerance` count as none: a rounding
  residual above zero used to be reported and charged, and with
  `AllowThresholdAdjustment` to adjust the thresholds and solve again.
- The infeasible-bunkering error message and `bunkering_infeasible.ilp`/`.lp`
  name a constraint or variable by its quoted node names, as
  `tank_capacity("vessel","port",0,"tank")`, where `"port",0` is the vessel's
  first call at the port; the parts were joined by underscores.
- An empty `Vessels`, `Plants`, `Tanks`, `Ports`, `Emissions` or `Fuels` list,
  or a fuel type repeated in `MainFuelTypes` or `PilotFuelTypes`, is rejected
  at its line, also on a node the deck does not use.
- With the HiGHS solver, runs with an `INDIVIDUAL` or `FLEXIBLE` `Regulation`
  are several times faster. Results change where the bunkering optimum is not
  unique, by up to several percent late in a long run (#32).
- The bunkering constraints at sea and in port are named
  `energy_conservation_sea`, `energy_conservation_port`, `pilot_fuel_sea` and
  `pilot_fuel_port` instead of `..._at_sea` and `..._in_port`, in the
  infeasible-bunkering error message and in `bunkering_infeasible.ilp`/`.lp`.
- The report property `FuelTypeDemand` is now `FuelTypeCapacity`, and the
  `fuel_type_supply_demand` plot labels that line "Fleet capacity" instead of
  "Demand" (#522).
- As on the other nodes, Fleet `InitialVessels` errors read "> 0.0", Converter
  `MinimumPilotFuel` "Forecast or Variable", and Technology's `set_energy_saving`,
  `set_external_power` and `set_power_transfer` check the energy type first.
- The log line for inertia newbuilds held back by the newbuild limit reads
  `<fleet>: Deferred inertia newbuilds due to newbuild limit (N% delivered).`
  like the orderbook deferral lines, instead of `Inertia not fully applied
  due to newbuild limit`.
- The VS Code extension is downloaded from the getting-started page of the
  documentation instead of taken from the checkout.
- The errors for a bad deck path or `-d` folder now read `argument PATH: file
  not found: '...'`, `argument PATH: a directory, not a file: '...'`, `argument
  PATH: must have a '.nav' extension: '...'` and `argument -d/--data-dir:
  folder not found: '...'`.
- The error for a `Process` whose `Feeds` and `Conversions` differ in length
  names the process and reads `The length of Feeds (n) and Conversions (m)
  must correspond.`
- A calculator whose bounds admit no value - its `LowerBound` above its
  `UpperBound` or the upper bound an attribute referencing it requires, or the
  reverse - is a deck error when the deck is read instead of being clamped.
- A command given too few or too many arguments reports how many it takes and
  how many were given, such as `'set_ttw' takes 2 arguments, but 1 was given.`,
  instead of naming a missing argument.
- A `Tank` whose `FuelTypes` lists a fuel type twice is a deck error, as a
  `Converter`'s fuel types are (#813).
- A `Curve` or `Forecast` given `Below` or `Above` while `Extrapolate` is not
  `FLAT` logs a warning that the value is ignored, as a `Surface` or
  `Timetable` does for `Outside` (#814).
- A `Producer`'s `JumpStart` only blends the split between the plant types of a
  fuel in its expected production; it no longer stands in for the development
  of a producer that has built nothing.
- Vessels that scrapping leaves less than a day past a retrofit cycle can
  retrofit or convert at that cycle, and vessel cohorts of the same ages merge
  whatever their history. No example deck's results move.
- A `Technology`'s `ShorePowerCapacity`, `set_energy_saving`,
  `set_external_power` and `set_power_transfer` are allowed in `DEFINE` only; a
  deck that changes them in `EVENTS` is rejected when it is read. Such a change
  took effect in the expected bunkering one step late (#1043).

### Removed
- The `Plot` and `Report` nodes, the built-in plots and the
  `-s`/`--suppress-plots` flag are removed: a run writes its log and its
  results file, which [Lantern](https://github.com/zerocarbonshipping/lantern-zcs)
  opens to plot the results. A deck declaring a `Plot` or `Report` node, or
  loading the `DefaultPlot`, `DefaultReport` or `DebugPlot` module, fails at
  that line; delete those lines. The results the report properties gave are
  attributes of the results file, listed on its reference-manual page.
- Wildcards in enum arguments and enum lists, such as `set_slip_fraction(M*, 0.03)`
  or `MainFuelTypes = *`: name each member. An unquoted `*` is a syntax error.
- Wildcard `Import`, such as `Import Converter "electrical_*"`: import each
  node by name.
- `BunkerLogistics`: write `LiquidMarket` on `Fuel`, and `set_fuel_transport`
  and `set_fuel_distance` on `Plant`, priced at the region's
  `set_transport_cost`/`set_transport_wtt`. The examples lose their flat
  transport costs.
- The `PowerSystem` node: write its converters on the `Vessel` as three
  distinct `PropulsionConverter`, `ElectricalConverter` and `HeatConverter`,
  and add its `Capex` and `Opex` to the vessel's `Capex` and `Opex`. Its
  `Lifetime` and `Replacement` have no counterpart: that cost now lasts the
  vessel's lifetime.
- The `-e`/`--export-assumptions` CLI flag.
- The `-r`/`--replot` CLI flag and the `plot_data.pkl` file every run wrote;
  rerun the deck to regenerate the plots.
- The `SharedThreshold` attribute of `Regulation`; write
  `set_vessel_threshold("*", <value>)`. The `SharedThreshold` report property
  remains, as the fleet-level effective target of a `FLEXIBLE` regulation.
- The `CumulativeIntensityEquivalent*` and
  `CumulativeIntensityTotalEquivalent*` report properties.
- Report properties that are a reduction, accumulation or unit conversion of
  another one; they are no longer in the results file either:
  - every `Cumulative*` property: add the property with `CUMULATIVE`, e.g.
    `add_property(FuelExpenses, NONE, CUMULATIVE)`; its value at a date now
    includes the time step ending at that date;
  - `TotalEquivalentWtt`, `TotalEquivalentTtw`, `TotalLevyExpenses`,
    `TotalEnergyPort`, `TotalEquivalentBunkerWtt` and plant
    `TotalEquivalent*Wtt`: add the property without `Total` with `BOTH`;
  - the per-key `IntensityEquivalentWtt`, `IntensityEquivalentTtw` and
    `IntensityEquivalentWtw`; the `IntensityTotalEquivalent*` totals remain;
  - port `BunkerIntensityPrice`, `BunkerIntensityWtt`,
    `BunkerIntensityEquivalentWtt` and `BunkerIntensityTotalEquivalentWtt`,
    and plant `*IntensityCost` and `IntensityEquivalent*Wtt`: report the
    per-ton property (`BunkerPrice`, `BunkerWtt`, `EquivalentBunkerWtt`,
    `InvestmentCost`, `EquivalentInvestmentWtt`, ...) and divide by the
    fuel's heating value, which the results file metadata lists with the
    fuel each plant produces.
- Unused profile report properties:
  - volume-denominated output, FuelType mass aggregation, fuel-quantity
    cumulatives and non-GWP-equivalent emission variants;
  - plant Ttw/Wtw and capacity, production and feed output;
  - producer capacity, pipeline and source output;
  - vessel Opex and activity output, policy emission factors, port bunker
    Wtw, fleet scrap-age statistics and the levy level.
- The `producer_changes` plot.
- The list attributes of `Route`; write the command keyed by the leg's
  origin and destination ports instead (#491):
  - `Speeds`: `set_speed`, and `ConditionDistribution`: a speed `Curve`;
  - `CapacityUtilizations`: `set_utilization`, `Distances`: `set_distance`;
  - `PortDurations`: `set_port_duration`, the days at the leg's destination;
  - `PortCalls`: `set_port_calls`, keyed by one port.
- The debug plots `fuel_supply_demand_expectation`, `fleet_newbuild_sources`,
  `fleet_fuel_conversion_sources`, `fleet_fuel_conversion_sources_normalized`,
  `technology_install_sources` and `technology_install_sources_normalized`,
  with the `InertiaNewbuilds` and `ModelledNewbuilds` report properties.
- The belief fan in the `regulation_flexibility_cost` plot.
- The `fleet_orderbook` plot and the `PrimaryScrap`, `SecondaryScrap` and
  `OrderbookNewbuilds` report properties; `Scrap` and `Newbuilds` remain.
- The always-zero `EmissionExpenses`, `TotalEmissionExpenses` and
  `CumulativeEmissionExpenses` report properties and the "Emission storage"
  layer of the `global_expenses` plot.
- Emission offsetting: `EnableOffsetting`, `OffsettingCost`, `AllowOffsetting`
  and `OffsetThreshold`, the `regulation_offsetting_units`, `_expenses` and
  `_cost` plots, and the offset lines of the emission and compliance plots.
- A `Producer`'s `MaximumRampUp`: a producer may build up to
  `MaximumDevelopment` plants per year in every time step. A deck that sets it
  is refused; delete the line (#1007).
- A `Producer`'s `Inertia`: the plants it carried over were capped by the last
  time step's fuel demand, so it built none in the first planning step; its
  default and `Load DefaultCalibration` set it to 0. A deck that sets it is
  refused; delete the line (#1013).
- `TechnologyHorizon`, `SpeedHorizon` (Fleet) and `FlexibilityHorizon`
  (Regulation), as no price is smoothed any more. A deck that sets one is
  refused; delete the line (#1054).

### Fixed
- A fleet approximating its technology from the fleets that can retrofit no
  longer takes their `set_operational_saving_sea` and
  `set_operational_saving_port` on top of its own: it takes their technology
  effect alone. Decks with such a fleet and an operational saving in a fleet
  that can retrofit move (#1046).
- A fleet no longer expects newbuilds of a vessel type from the step it stops
  allowing it as a newbuild; it did until its `Memory` forgot the type's past
  uptake, which moves results in decks that disallow a type during a run (#1045).
- A route's port duration, distance, speed or utilization, a vessel's load or a
  fleet's operational saving that changes over time reaches the expected
  bunkering and the fleet's decisions at its own step, not one step late; a
  port duration that turns 0 during a run no longer stops it with a power
  demand of `inf MW` in that port (#1036).
- Under a plant `Lifetime` that changes over time, a producer's expected and
  guaranteed production, reserved feed and expected production cost and WTT
  retired plants at the current or decision `Lifetime`, not each step's (#919).
- A plant `Lifetime` Forecast with `Extrapolate = FALSE` that covers the
  simulation dates no longer stops a run whose producer starts with plants
  decided before them (#919).
- Vessels converted into a type that already holds their vintage keep their
  ages when merged with it; where the two had been scrapped to different ages,
  scrapping at the lifetime and the age results read the wrong ages (#1019).
- Secondary scrapping and `FixedScrapRate` scrap the oldest vessels of the fleet
  by their age, across vessel types, rather than whole cohorts ranked by their
  youngest vessel; results move in decks that use either (#1010).
- A cohort of fewer than 0.001 vessels stays in the fleet unless it is
  negligible against the fleet's count; it vanished without a trace in any
  result. Results move slightly in every deck, most in small fleets and decks
  counted in fleet shares, and a vessel type holding only such cohorts stays
  in the fleet (#1011).
- A producer's development limited by `MaximumDevelopment` no longer depends
  on the step length: on steps shorter than a year it was held back by what the
  producer built in its last step (#1007).
- A producer's development for unmet demand no longer falls as the time steps
  shorten: it plans for the shortfalls of the ports short of a fuel, and a port
  supplied beyond its demand no longer offsets another port's shortfall (#1008).
- A producer plans the output that, by its export weights, brings its share of
  each shortfall to every short port it exports to, not the shortfalls summed;
  results move in decks where a fuel goes to more than one port (#1025).
- Until a producer first plans, its forecast splits a fuel's newbuilds between
  plant types by all their pipelined plants, no longer discounting those under
  construction at the start by `Inertia`; results can move where a fuel with
  several plant types has a pipeline (#1022, #1029).
- The plants of an existing pipeline enter over the time step they are
  delivered in, as the forecast adds them. The first delivery after the start
  entered over a year whatever the step, and a delivery after a flat stretch of
  the forecast over the whole stretch. Results move in decks with
  `set_existing_pipeline` on steps other than one year or with a flat stretch
  (#1014).
- A vessel without `FuelType` whose main fuel types tie on power takes the one
  its tanks hold the most volume of, instead of the one whose last-listed tank
  is largest; a tie no tank stores stops the run with an `Error:` line (#359).
- A vessel whose tanks store no fuel type a converter needs, or whose fuel
  types match no `Fuel`, stops the run with an `Error:` line naming it instead
  of a Python traceback (#459).
- Two fleets listing the same `Vessel`, or two producers the same `Plant`, are
  rejected when the deck is read, with an `Error:` line naming both; the run
  used to stop at the first time step with a Python traceback (#459).
- A `FixedScrapRate` too low to keep a fleet's vessels within their `Lifetime`
  stops the run with an `Error:` line naming the fleet, the rate and the
  vessel type, instead of a Python traceback (#459).
- A plant whose `LeadTime` plus `Lifetime` does not exceed its `LeadTime`
  rounded up to whole years stops the run with an `Error:` line naming the
  plant and the date, instead of a Python traceback in planning (#890).
- `set_initial_technology_share` seeds each initial cohort with the uptake
  averaged over its vessels' ages rather than that of its youngest vessels;
  results move in decks whose share curves vary with age (#993).
- `weighted_average_age`, `vessel_tied_capital` and `plant_tied_capital` read a
  cohort over the ages its vessels or plants hold, not all at the youngest; the
  average age rises by half each cohort's age span, half a step for newbuilds (#992).
- Rates and carry-overs hold per calendar year whatever the length of the time
  step, so decks with steps other than one year move; yearly decks dated
  1 January do not:
  - `Memory` (Fleet) weighs each year of a past step by the memory raised to
    the years since it; it decayed per step;
  - `FixedScrapRate` (Fleet) compounds over a step: a rate of 0.25 scraps 76%
    of the fleet over a 5-year step, not all of it;
  - `TradeGrowth` (Fleet) holds the rate read at each whole year from the start
    for the year after it, so the trade no longer depends on the deck's dates;
  - a fuel conversion books its yearly charge by the share of each date's
    period within its service window.
- Retrofits and fuel conversions act on the vessels at their retrofit cycle
  alone; they acted on their whole cohort, so steps shorter than a cohort's age
  span retrofitted too few. Yearly decks dated 1 January move only where:
  - initial age bins are wider than a year;
  - the retrofit interval, a lifetime or the minimum conversion age is not a
    whole number of years.
- A table read at a time built from durations, such as a cost bin or a
  replacement a whole number of years after a date that is not 1 January, reads
  the table date it lands on, instead of raising an `Extrapolate = FALSE` error
  or taking the neighbouring `PREVIOUS` or `NEXT` value (#986).
- Speed management no longer slows a sailing condition to 0 knots or below, where
  its leg took no sea time and cost nothing. Where the propulsion load sets no
  minimum speed above 0, no condition sails below the route's lowest speed. Decks
  with speed management and such a load move (#972).
- Speed management finds each vessel type's optimal speed to convergence, not
  to about 0.1 knots, so a rounding-level difference in its inputs no longer
  moves it by hundredths of a knot. Decks with speed management move (#962).
- A plant's process CAPEX and fixed OPEX are paid on its capacity, not its
  production, so a lower `Uptime` spreads them over fewer tons. Plants with
  an uptime below 1 and positive process costs cost more per ton (#969).
- A Curve, Forecast, Surface or Timetable with `Extrapolate = FALSE` read
  outside its table stops the run with an `Error:` line naming the node and the
  table's range as the deck wrote it, instead of a Python traceback.
- A Curve, Forecast, Surface, Timetable, Variable or expression whose value
  reaches an exclusive minimum or maximum, or is NaN, during a run stops it with
  an `Error:` line naming the node instead of a Python traceback (#908).
- Speed management counts each added vessel's technology cost, the fleet's
  average per vessel, besides its charter, as the freight rate does. Fleets with
  speed management and technologies sail faster and move (#949).
- A `Regulation` with `Scope = TTW` no longer counts the shore-power grid's
  emissions, set by `set_shore_power_emission_factor`; they arise upstream of
  the vessel. Decks with shore power under a TTW regulation move (#936).
- `plant_tied_capital` takes each plant's capital from the step it was decided
  at; it took that of a plant decided one lead time later. Decks whose plants'
  costs or `Capacity` change over time move in this result alone (#935).
- An event on a `Plant` or `Producer`, such as a plant's `Uptime`, `Lifetime`
  or costs, now moves the ports' fuel supply and price, and the fleet and
  producer decisions, at its own date; they followed it a step late. The fleet
  decisions now read the expected production at the step's own date, not the
  step before. Decks without such events therefore move beyond rounding only
  where one of these varies in time:
  - a plant's `Lifetime`;
  - a producer's `JumpStartFraction`;
  - under `set_feed_constraint`, a plant's production or feed conversion (#928).
- A `Levy` enters the expenses a vessel type is expected to have, as the
  reference manual states; it changed only the fuel a vessel was expected to
  bunker. Decks with an active levy move: `investment_freight_rate`, the
  expected `cargo_charter_rate`, the newbuild split, fuel conversions and speed
  management (#910).
- An event that changes what sets a port's bunker price, supply or WTT, such
  as its handling cost, its bunkering limit or a producer's export
  distribution, now moves the fleet and producer decisions at its own date;
  they followed it a step late. Decks without such events are unchanged (#913).
- A vessel type left with a rounding remainder of vessels, such as 1e-15,
  instead of exactly zero is treated as absent from its fleet; the remainder
  could shift the results of every later year. Decks in which one arose move,
  `business_as_usual` among them (#473).
- A rounding remainder in a count, gap or split cohort no longer adds, scraps
  or admits vessels or plants, or shifts later years; decks where one arose
  move, `business_as_usual` and `basecase_mid_regulation` among them (#911).
- A vessel type counts as in its fleet when its count is more than 1e-12 of
  the fleet's, rather than above 1e-5 vessels (#911).
- A vessel whose propulsion `PowerCapacity` allows no speed above 0 in a sailing
  condition its route sails is a `PowerCapacityError` naming the vessel and the
  condition; it ran with infinite or undefined rates, or crashed (#907).
- A `Route` whose `set_utilization` is 0 on every leg it sails, at any date, is
  an error naming the route and the first such date; it ran with infinite or
  undefined freight rates and costs. A single leg may still be 0 (#412).
- A `Levy` whose `UpperThreshold` falls below its `LowerThreshold` stops the run
  with an `Error:` line instead of a Python traceback.
- A run no longer crashes when a fleet needs newbuilds but none of its vessel
  types may be built; it builds none and warns that it carried only part of
  its trade (#357).
- A retrofit is valued at the saving it adds to the vessel's current technology;
  it was valued at the saving of the current technology instead, which undervalued
  retrofits on a vessel without technology and overvalued those on one with some.
  Retrofit uptake can rise or fall (#362).
- A producer's choice of fuel pathway weighed the expected demand over a
  different span of years than the plant's cost, which favoured or penalized
  plants by the fractional part of their lead time and lifetime. The demand is
  now spread over the same years and weights as the cost.
- `vessel_tied_capital` and `plant_tied_capital` now reach zero at the end of an
  asset's operation when a component with its own lifetime outlives the asset or
  has its last replacement cut short by that end; they stayed above zero (#313).
- A plant cohort reaching the end of its life within the plant lead time had
  its whole feed counted in the producer's feed gap on top of its share still
  running then, which could block feed-limited plant builds and log a spurious
  "more ... feed is being used than is available" warning (#472).
- Where some ports do not allow a Producer's fuel, the ports that allow it
  receive its whole production, shared by their `set_export_distribution`
  weights; with unequal weights they received more or less than was produced
  (#645).
- `global.bunker_supply_mass` of a liquid-market fuel is the sum over the ports,
  present at dates no port allows it without a bunkering limit; the
  `global.bunkering_limit_*` series, never written, are no longer listed (#461).
- A wildcard in a `Levy` or `Regulation` `Jurisdiction`, such as `Port("eu_*")`,
  that matches only ports on no route no longer fails with "No node of type
  'Port' matches the wildcard expression". The matched ports on no route are
  dropped with the warning a listed one gets, and a `Jurisdiction` left empty
  fails with the unassigned-attribute error as it does for listed ports (#822).
- `global.feed_constraint`, never written, is no longer listed (#873).
- An unbounded bunkering LP, or a solve that stops at a limit, now stops the run
  with an error naming the bunkering scope, instead of a `RecursionError` on
  HiGHS or a silent continuation on Gurobi (#368).
- Technology and speed choices no longer value energy added where a vessel had
  no demand of that type, at sea or in port, at an arbitrary price such as 0:
  that energy is now priced at what supplying its first unit would cost (#534).
- The expected fleet of a `Fleet` without `FixedScrapRate` loses each cohort
  over its age span, as scrapping does, and follows a changing `Lifetime`; it
  dropped the oldest cohort whole, up to a step late (#332).
- A `FLEXIBLE` `Regulation` with `Measure = ABSOLUTE` and
  `AllowThresholdAdjustment = TRUE` (#561):
  - no longer reports `regulation.vessel_allowance`,
    `regulation.shared_allowance`, `regulation.shared_threshold` and
    `regulation.surplus_units` multiplied by the number of policed vessels;
  - reports the `regulation.flexibility_units` its vessels trade, which were
    missing;
  - reports in `regulation.adjusted_vessel_threshold` each vessel's threshold
    scaled by one factor, so the pool's thresholds add up to its emissions;
  - sets each vessel's adjusted threshold to its own emissions where the pool's
    thresholds are all 0.
- The `--help` text and the README no longer say `-p` silences other console
  output or that `-s` leaves Excel reports; reports keep their own format
  (#444).
- An expression that references a `Curve`, given to a `Route` leg by `set_speed`
  or `set_utilization`, is now refused before the run starts, with an error that
  names the route and the leg, instead of crashing at the first time step (#727).
- The `--help` text and the README named `auto` as the default of `--solver`;
  without the flag, the deck's `BunkerOptions` `Solver` applies.
- A dearer vessel type no longer lowers its fuel type's newbuild share unless the
  `set_newbuild_limit` of a cheaper vessel type of that fuel type binds, nor a
  dearer plant its fuel's plant uptake: each is valued by its cheapest option (#653).
- A `set_newbuild_limit` that is not reached no longer lowers the vessel type's
  newbuild share, and one that is reached caps the share at the limit instead of
  below it, where a fuel type has more than one vessel type in the fleet (#654).
- Fuel conversion to or from a vessel type with a `LeadTime` no longer counts the
  lead time as years of service: it weighs the fuel costs from the conversion on,
  over the years both vessel types still serve (#853).
- The VS Code extension in `syntax/vscode/` highlights the current node types:
  `Plot` and `Technology` are highlighted, and names that are no longer node
  types are not (#608).
- The producer's expected feed consumption, and hence its feed-constrained
  build-out, was overstated further into the horizon; each year now counts
  only the feed of a plant invested in that year (#587).
- A Producer's expected supply fell towards zero late in the horizon once its
  plants retired, as their feed stayed counted against `set_feed_constraint`;
  vessels then planned their late-horizon bunkering on oil (#316).
- Where a port does not allow a Producer's fuel, the Producer's choice between
  plants of that fuel undervalued their delivery costs, also with the default
  export distribution, so a plant with a dearer delivery was chosen more often
  than its delivered cost justifies (#852).
- A producer's fuel made by several plant types is no longer built up to that
  many times its supply gap: its plants share the one gap, which changes the
  results of decks with such fuels (#315).
- A producer's `Development` at the first date counts the existing pipeline
  of every plant, not only of the last plant with a pipeline.
- The warning for a plant of zero capacity states the initial capacity it
  could not initialize.
- The error for a `Fleet` whose `InitialSplit`, `InitialAgeDistribution` or
  `Orderbooks` does not match its vessels in length names the attribute
  `Vessels`, not `Vessel`.
- A fleet whose vessels differ in `Lifetime` no longer stops with a
  `ValueError` once it has `Technologies`. Technology costs are amortized over
  each vessel's own lifetime, or the years left for a retrofit, so a
  replacement outlasting them is charged only in part (#546).
- Ships at their vessel type's `Lifetime` that are still in the fleet now
  bunker. The fleet's fuel demand, fuel expenses and emissions include them
  (#543).
- Vessels past their vessel type's `Lifetime` are scrapped pro rata over their
  cohort's age span also after fuel conversions into or out of the cohort,
  secondary scrapping of part of it, and the fleet combining cohorts of equal age
  or dropping near-empty ones. Before, they could be scrapped all at once, or stay
  past the lifetime until the next cohort reached it (#565).
- `set_power_transfer` (Technology) accepts a transfer above 1 MW; the value
  is a power in MW and was capped at 1.
- `--solver auto` no longer fails with a traceback (#402).
- The `computational_performance_cumulative` plot no longer weights each time
  step's computational time by the step's length in years.
- Reference-manual corrections:
  - default nodes and modules live under `<data_dir>/defaults/` and
    `<data_dir>/modules/`, and a separate reference to a Copy source pulls
    that source from the defaults again;
  - emission intensities are in kg/GJ and both transport measures in grams
    per cargo-mile, where several entries were a factor of 1000 or a million
    out;
  - twelve accepted attributes and commands gain an entry, and five entries
    for attributes no node has are gone;
  - the report-property appendix lists what a report can export: unresolved
    rows are gone or respelled (`VesselThreshold`, `ConverterEnergy`,
    `OverheadTime`, …) and missing rows are added;
  - a Surface or Timetable header row is the y-axis and its first column the
    x-axis, not the other way round;
  - the `InitialSplit` rescale is proportional, not by equal fractions, and
    is logged above a 1% deviation;
  - the `BunkerOptions` defaults, `Threads` type and exclusive minimums;
  - `Converter` `MinimumLoad`, `Efficiency` and `set_consumption_ttw` take no
    `Forecast`, and `PowerCapacity` takes a `Variable`;
  - `set_voyage_distribution` on `Route` takes no `Forecast`;
  - the port properties are `EquivalentBunkerWtt` and
    `TotalEquivalentBunkerWtt`;
  - `set_include_vessel` on Levy and Regulation defaults to FALSE, so a vessel
    is only covered once included;
  - defaults that differed from the code: `Threads` 0, `MaximumRampUp` 1,
    `JumpStartFraction` 0.1, the Region WTT commands 0, and
    `EmissionsLifetime` on a policy falls back to the ModelDefinition's;
  - `Dependency` (Source), `Efficiency` (Converter), `LowerHeatingValue`,
    `MassDensity`, `Source` (Plant) and `MaximumDevelopment` are marked as
    required;
  - minimums that exclude 0 read `>0`, and missing minimums and maximums are
    added;
  - `ShorePowerCapacity` and `NominalCapacity` take no `Forecast`, Region
    `set_source_capex` and `set_source_opex` take no `Timetable`, and
    `Tank` `Size` and `InitialVessels` take a `Variable`;
  - `Orderbooks` is a cumulative count, `set_newbuild_limit` caps yearly
    newbuilds as a fraction of the fleet's vessel count, and ports on a
    `TRAMP` must be unique;
  - `set_process_opex` (Region) accepts negative values, and
    `MaximumRampUp` and `set_existing_pipeline` (Producer) have the right
    units;
  - the calculator pages show how `Addition`, `Multiplier` and the bounds
    combine, and which attributes take an expression or `INF`;
  - commands that accept wildcards and commands allowed only in `DEFINE`
    say so;
  - `JumpStartFraction` (Producer) blends into the expected uptake in every
    time-step, and `SolutionTolerance` is also the LP solver's tolerance;
  - a Plant's `Fuel` must not be a liquid-market fuel, a Fleet's `Vessels`
    must be unique, and an inactive Levy or Regulation is ignored.
- Deck errors that ended in a Python traceback, named no deck line or were
  badly worded now read as located deck errors:
  - a rejected attribute or command value prints the one-line error and
    exits 1;
  - a node declared, imported or copied under a name already in use;
  - a reference whose type is not a node type, such as `Foo("x")`;
  - default files that import or copy each other in a cycle;
  - a wildcard that matches nothing, or stands where one node is expected;
  - a default file that does not yield the requested node;
  - a node found in neither the deck nor the defaults, which opened with a
    bare colon;
  - a value of a kind the attribute does not take, including a table or an
    enum token in a scalar slot (`Capex = FLAT`);
  - a wrong kind on a boolean, ID or ID-list attribute (`Active = [1.0]`);
  - an integer or boolean in a scalar slot, named by kind;
  - a non-number in `InitialSplit`;
  - an unparseable expression, or two statements on one line, when the file
    is read;
  - the `Surface` and `Timetable` messages that printed `{}` for the node;
  - a rejected command value, now ending in a full stop;
  - the missing-assumptions-directory errors, now naming `-d/--data-dir` and
    `ASSUMPTIONS_DATA_DIR`;
  - a rejected bound, which now names the scalars, `-INF` and `INF` it takes;
  - an unassigned `StartDate`, `LowerHeatingValue` or `MassDensity`, now
    reported as unassigned;
  - a list of the wrong length, now reading "at least" or "at most";
  - an invalid boolean keyword in a command (`set_allow_vessel("v", MAYBE)`);
  - a `Variable`, now named `Variable("name")` instead of by its value;
  - a deck with no Fleet, now reading "No Fleets are defined." alone;
  - a command with an unknown key and an invalid value, now reporting the
    value;
  - a `Surface` or `Timetable` table with only a header, one data row or one
    header value.
- An expression (`<...>`) where a node is expected, or in
  `InitialAgeDistribution` or `set_existing_pipeline`, stops the deck at its
  line instead of being stored unevaluated; `set_feed_transport` and
  `set_fuel_transport` refuse a number.
- A `Curve` given to `set_global_warming_potential` on a `Levy` or
  `Regulation` is read at the emissions lifetime; the run used to fail.
- An expression on `Multiplier` or `Addition` of a calculator, or on `Below`,
  `Above` or `Outside` of a table, is evaluated instead of failing the run
  (#226).
- The order of the attributes in a `Curve` or `Surface` no longer matters;
  settings after `Table` were ignored. The default methane GWP and
  `technology_uptake` curves now extrapolate flat outside their tables (#273).
- The warning that `Outside` is ignored on a `Surface` or `Timetable` names the
  `Extrapolate` setting in force; it said `LINEAR` also for `FALSE` (#762).
- The `RemedialUnits` and `LevyUnits` report columns sum over the vessels at
  fleet and global scope, where they were zero.
- Setting `Active = FALSE` on a `Regulation` in `EVENTS` no longer stops the
  run with a `KeyError`; the regulation stops applying from that step (#496).
- `set_bunkering_cost` is rejected on a `Port` at its line instead of failing
  the run; use `set_handling_cost`.
- The CLI rejects a deck path whose name is only dots before `.nav`.
- The bounds an attribute imposes reach a calculator matched by a wildcard,
  as they did for one written by name.
- A wildcard matches its other characters literally; only `*` and `?` are
  wildcards, so `a.b` no longer matches `aXb`.
- On HiGHS, an infeasible bunkering problem writes both
  `bunkering_infeasible.ilp` and `bunkering_infeasible.lp`, with the model's
  own constraint and variable names instead of `r0` and `c0` (#466).
- An `INF` entry in `InitialSplit`, or entries whose sum overflows, stop the
  deck at its line instead of yielding NaN.
- `set_operational_saving_port` takes only `ELECTRICAL` and `HEAT`: an
  explicit `PROPULSION` is a deck error instead of a silently unread entry.
- `set_operational_saving_port` names the demands it accepts when it rejects
  a key: `only allows assignment of ELECTRICAL, HEAT, but got X`.
- `set_initial_technology_share` values built from expressions are honored
  instead of being ignored.
- The warning count at the end of a run no longer counts a repeated
  consistency warning once more after the last time step.
- `set_fuel_wtt`, `set_fuel_ttw` and `set_global_warming_potential` on a
  `Levy` or `Regulation` hold beyond the first time step. Results change for
  decks using them, including `simulations/examples/example_1`.
- The bunker LP's regulation coefficients reset every time step, so entries
  of vessels that left a fleet no longer leak into later steps.
- The LP is built in the same order on every run, so dual values no longer
  vary between runs in degenerate solves.
- On a `TRAMP` `Route` with unequal shares in a port pair's two
  directions, each direction's sea energy demand sat on the opposite leg in the
  bunker optimisation; decks with such shares (`business_as_usual`) shift.
- Fuel-conversion expenses are booked on the elapsed-years axis, so
  calendar-date timelines no longer drop or distort the conversion year.
- With sub-year time steps, the fuel-conversion business case no longer
  prorates a year twice.
- The expected fuel-delivery cost from plant to port is levelized against the
  plant's production over its operating years, as the production cost is.
  Results change for decks assigning `FuelTransport`.
- An integer attribute accepts a value just off a whole number from either
  side: `2.999999` is 3, where it was rejected.
- An `InitialAgeDistribution` curve starting at a negative age contributes
  zero tied capital instead of failing for vessels.
- A deck with no Emission node reports its total-equivalent emissions, their
  cumulative totals and the port bunker intensities as zero series, so the
  report keeps those columns.
- A `Variable` in `set_power_transfer` combined with another technology's
  `Curve` for the same energy-type pair no longer fails the run.
- A wildcard node declaration whose `InitialSplit` is rescaled logs the
  rescale for every matched node, not just the first.
- The fuel-conversion proposal walk skips an increment with no eligible
  destination instead of stopping there.
- Fuel conversion's supply limit counts a port's supply once however often a
  route calls there, and each vessel's share as the bunkering allocates it;
  results change where a route repeats a port or port supply is short (#520).
- `FairShareMaximumIterations` rejects a non-integer such as `2.5` at its line
  instead of truncating it, and an expression instead of ending in a Python
  error.
- An expression on `SolutionTolerance`, `FairShareTolerance` or
  `EmissionsLifetime` on `ModelDefinition` is a deck error at its line instead
  of failing the run.
- `set_slip_fraction` and `set_consumption_ttw` name the fuel types the
  Converter declares when they reject one:
  `only allows assignment of METHANE, OIL, but got AMMONIA`.
- `set_consumption_ttw` accepts a wildcard emission name, such as
  `set_consumption_ttw(OIL, "*", 0.001)`, which it rejected.
- A producer's expected production has pipeline plants enter, and plants at
  the end of their lifetime leave, spread over a time-step, as delivery and
  decommissioning do, where it moved each batch at once. Results change.
- Fuel a producer delivers above a port's `set_bunkering_limit` is
  redistributed to the other ports in proportion to their deficit instead of
  being silently dropped; a port with no limit set absorbs whatever the
  limited ports could not, and a port the producer sends no fuel to receives
  no share.
- A `Levy`'s `LowerThreshold` and `UpperThreshold` are read at every future
  time step of the bunkering expectation instead of holding the value cached
  at the current one; a time-varying threshold no longer freezes at today's
  value for the rest of the run.
- `INF` is rejected with the deck line where it has no meaning, instead of
  giving NaN results or an OverflowError; only limits, bounds and calculator
  values accept it, and tables reject `nan` and infinite coordinates (#336).
- A report property keyed by a two-element tuple summed over the wrong
  element for `FIRST` and `SECOND`; the default report's `FuelConvertedPower`
  now requests `SECOND` to keep its from-fuel columns as before (#209).
- A `Levy` whose `UpperThreshold` falls below its `LowerThreshold` at any time
  step stops the run with an error naming the date, instead of turning the
  penalty into a subsidy from then on (#335).
- A sailing condition with a zero share of its leg's sea time no longer sets
  a vessel's minimum or maximum speed, nor makes its energy NaN under a
  technology with a power transfer.
- A `Producer`'s `JumpStartFraction` now also accepts a `Variable`, and an
  expression assigned to it is evaluated where the producer's evolution
  expectation reads it, instead of crashing with a `TypeError` (#348).
- An expression assigned to a `Vessel`'s `PropulsionLoad`, `ElectricalLoadAtSea`
  or `HeatLoadAtSea` no longer crashes the run with an `AttributeError` at the
  first time step; it sets no technical speed limit and counts as non-convex,
  which logs the existing "does not have convex load functions" warning.
- With the HiGHS solver, a non-compliant `Regulation` with
  `AllowThresholdAdjustment = TRUE` and a measure other than `INTENSITY` no
  longer crashes the run with an `AttributeError` (#365).
- With the HiGHS solver, shore power in port is capped by the vessel's
  `ShorePowerCapacity` and the port's `ShorePowerConnectionShare`, as with
  Gurobi; it could cover all port electrical demand. Results change where the
  cap binds (#364).
- Where a vessel's combined `ShorePowerCapacity` is below its electrical
  load in port, shore power is now also limited to the port's
  `ShorePowerConnectionShare` of the time in port, so results change there
  (#372).
- A `FLEXIBLE` `INTENSITY` `Regulation` with a numeric vessel threshold no
  longer crashes the run with a `ZeroDivisionError` when it regulates nothing
  of a policed vessel, as with `IntraFraction`, `InterFraction` and
  `ExtraFraction` all 0 (#376).
- A `Copy` of `ModelDefinition` or `BunkerOptions` is rejected with a deck
  error naming the line, instead of crashing with a `KeyError` (#382).
- A statement with an unknown node type, or a general node declared with a name,
  is rejected with a deck error naming the line in DEFINE or EVENTS, instead of
  crashing with a `KeyError` (#386).
- Plots of a quantity below one input unit, such as under 1 GJ or 1 MW,
  showed zero or empty axes, or a wrong unit, instead of scaling up to a
  smaller prefix (#389).
- With two Plot nodes rendering the unit-trading plot, the second one
  labelled its y-axis without the unit prefix, such as "units/year" instead
  of "thousand units/year" (#394).
- A deck with an `ETHANOL` fuel, converter or vessel no longer fails ten
  plots with `KeyError: <FuelTypeID.ETHANOL: 3>`, and ethanol consumption no
  longer drops out of the fuel-type consumption stack. The fuel-type
  supply/demand, pilot-fuel share and fuel-type consumption plots now show
  the fuel types a deck declares or uses, in the standard order, instead of
  a fixed list with empty panels or legend rows for the types it does not
  (#393).
- The completion line in the `.log` file no longer reads "in elapsed time:
  ... seconds" (#404).
- A simulation whose timeline includes 1970-01-01 now runs past that date
  instead of stopping there (#403).
- `ConverterEnergy` report requests with a `FIRST`, `SECOND` or `BOTH`
  reduction now reduce over the (vessel fuel type, fuel) key instead of
  failing or being ignored (#405).
- `NominalCapacity` (Vessel), `RetrofitFrequency` (Fleet), `TimeAtSea` (Route)
  and `set_process_lifetime` (Region) must now be above 0; a 0 used to crash or
  hang the run or give invalid results.
- `PlantTiedCapital` no longer repeats the capital tied up by the plants
  invested in the last time step for every investment time; each time step
  now reports its own plant capital (#588).
- The editor grammars in `syntax/` no longer highlight `Array`, which is not a
  DSL keyword (#614).
- An infeasible bunkering problem on HiGHS now names its limiting constraints,
  or says they could not be identified, instead of listing none (#465).
- A run that logs an ERROR and finishes, as when a result cannot be read for
  the results file, now prints its error count on the console and exits with
  code 1 instead of 0 (#471).
- `pilot_fuel_share` is missing, not 1, at dates the vessels of the fuel type
  burn nothing, so a fuel type never in the fleet has no series (#400).
- A port's `bunker_supply_mass` of a liquid-market fuel is 0, not missing, at
  dates the port does not allow the fuel (#464).
- The warning for a dropped `EVENTS` block names each block's location without
  opening it with "Error in", so it no longer reads as an error (#824).
- A `Technology`'s `set_energy_saving` above 1 is a deck error; it ran and
  saved all of the demand, or less than one of its savings alone (#317).
- A Curve in a `Fleet`'s or `Producer`'s `InitialAgeDistribution` with a
  negative age or fraction is a deck error; it ran with assets entering in the
  future or negative asset counts (#214, #469).
- Vessels converted out of a vessel type that other conversions convert into
  in the same time-step keep the technology and charter rate of the cohort
  they leave; they could carry those of an older cohort (#581).
- A vessel type with no existing vessels left sets no fuel inertia floor at a
  port's `set_bunkering_inertia`; it kept the fuel mass it last bunkered, which
  forced fuel purchases in its expected bunkering or made the expected
  bunkering LP infeasible (#806).
- A run in which no vessel is left to bunker, as when a fleet's vessels have
  all been scrapped, continues; it stopped with a `ValueError` or
  `ZeroDivisionError` traceback (#485).
- Shore power counts toward a regulation's emissions, regulated energy and
  threshold from the time-step its connection is first available to a vessel;
  in that first time-step it was left out (#497).
- A `nan` no longer reaches the model as a value (#344):
  - A `nan` from a calculator or an expression, as `INF - INF` or `0 * INF`
    gives, stops the run with an error naming it; it passed every minimum and
    maximum, so a `nan` bunkering limit counted as no limit.
  - A linear table holding `INF` or `-INF` gives that infinity between the
    infinite point and its neighbours, which keep their own values; it gave
    `nan` at the neighbours. A warning names such a table, as a step
    interpolation sets where the value turns infinite. A linear table holding
    both `INF` and `-INF`, or with `Extrapolate = LINEAR` off a finite end
    next to an infinite value, which extrapolated to `-INF`, is rejected when
    the deck loads.
- A fractional `LeadTime` plus `Lifetime` no longer prices a vessel or plant as
  operating to the next whole year; its `asset_charter_rate`, `cargo_charter_rate`,
  `instantaneous_freight_rate`, `investment_cost` and delivery costs change (#662).
- The expected fleet of a `Fleet` with `FixedScrapRate` now scraps at that rate,
  oldest vessels first, rather than at the vessel `Lifetime`; the expected fleet,
  bunkering and fuel demand of such fleets change (#468).
- On a timeline that is not yearly, a vessel's achieved `cargo_charter_rate` and
  `instantaneous_freight_rate`, and the fleet's freight rate, follow its presence in
  the fleet over its lead time and lifetime in years, not in as many time-steps (#854).
- A fleet with more capacity than its trade no longer receives negative orderbook
  deliveries, which showed as negative `Newbuilds` and a negative "% delivered" in
  the log. Its due orders are postponed and, where `AllowSecondaryScrapping` is on,
  secondary scrapping removes the surplus (#493).
- A finite `set_bunkering_limit` on a liquid-market fuel no longer stops all
  bunkering of that fuel at the port: the limit is shared among the vessels
  calling there, by their demand for the fuel's type (#463).
- Shore power in port is capped per vessel, at the lesser of the combined
  `ShorePowerCapacity` of the technologies it carries and its electrical load
  in port with them, averaged over the vessels by the technologies they carry.
  Averaging the capacity and the load first overstated the cap where only part
  of a vessel type carries shore power, such as half its vessels with it and
  half without; shore power use and bunkering change there (#374).
- The starting vessels of a fleet with `Technologies` and no
  `set_initial_technology_share` start without technology and retrofit at their
  cycle. Their type's energy demand and shore-power potential averaged the
  newbuilds' technology alone, and they never retrofitted; results move in such
  fleets and in those approximating their technology from them (#1034).
- Speed management counts a fleet's `set_operational_saving_sea` and
  `set_operational_saving_port` once, not twice; managed speeds, and the fuel
  demand that follows them, move in fleets that set them (#1042).

## [1.0.0] - 2026-07-16

Initial public release of Navigate, an open-source sectoral integrated
assessment model for simulating transitions of the maritime industry.
