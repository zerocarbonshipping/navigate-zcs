<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Architecture

Navigate simulates the maritime transition as two sides that decide, shipowners
(`simulation/fleet/`) and fuel producers (`simulation/fuel/`), which interact
only through `core` expectations and the bunkering LP. `Simulation` in
`simulation/time_stepping.py` steps them through the dates of a deck, and
`driver/` runs it from the deck to the results file.

## Vocabulary

- General node: `ModelDefinition` or `BunkerOptions` (`core/general_nodes/`),
  one of each per run, with DEFINE attributes only.
- Calculator: a node evaluated through `.get` (`CALCULATOR_TYPES` in
  `core/node_type.py`); a `Scalar` (`core/scalar.py`) may stand in for one.
- Expectation: `node.expectation` (`core/expectations/`), a domain-owned node's
  state over the timeline, held as plain fields.
- Path: a quantity's value at every time step, the form most expectation
  fields take, alone or in a list or dict of paths. Writing it at `[idx:]`
  revises the outlook from a step on; writing it at `[idx]` records what one
  step realised.
- Results: `node.results` (`core/results/`) and the run-wide `GlobalResults`,
  what the results file reports: the fields declared with `result(unit)`,
  over the reported dates.
- Node map: a node attribute derived from other nodes' attributes, such as
  `Vessel.usable_fuels`, written by `core/node_maps.py` only.
- Cohort: the assets of one age bin, held with their count in an `Increment`
  (`core/increment.py`), in service in `Fleet.increments` and
  `Producer.increments`, awaiting delivery in `Producer.pipeline`;
  `simulation/cohort.py` accounts for them. An increment is built with the
  time it enters service, on the timeline, and its origin, the time step whose
  attributes it carries; its age at a time is read off that entry time, never
  accumulated step by step. Its assets are spread uniformly over its age span,
  the ages they hold, so a decision on an asset's age, such as scrapping at the
  lifetime, acts on the share of the span it holds for, never on the whole
  cohort by one of its ages. Removing the oldest assets, past the lifetime
  (`retire_past_age`) or oldest first, shortens the span to the ages left, and
  a split at an age (`split_at_age`) divides count and span alike. A retrofit
  or a fuel conversion acts on the vessels at their retrofit cycle alone:
  `split_at_cycle` (`simulation/fleet/_composition.py`) splits them off as
  increments of their own, and `rejoin_unchanged` joins back the parts the
  decision left unchanged once it is applied. A fleet keeps each vessel type's
  increments sorted by entry time, oldest first.
- Count: the number of vessels or plants a value stands for, fractional as
  cohorts split and scrap in shares. A `Vessel` node is a vessel type and a
  `Plant` node a plant type; their expectations, and a vessel's results, hold
  the values of one vessel or plant. A total is such a value times a count: a
  port's bunker mass adds each vessel's bunkered mass times its count, and a
  fleet's results add its vessels' results weighted by their counts.
  A vessel type is in service at a step where its count is not negligible
  against its fleet's total (`is_in_service` in
  `simulation/fleet/_composition.py`). Only a type in service enters the
  existing LP, counts toward the fleet's fuel-type totals and shows `in_fleet`
  in its results. `FleetExpectation.count` holds each vessel type's count per
  bunkering scope, exact zero for a type not in service, as the LP admits on a
  positive count; in the expected scope a type allowed as a newbuild but not in
  service carries a small count instead, so that it enters the LP.
- Time is measured on one axis, in calendar years: a date is its year plus
  the fraction of that year's days before it (`dates_to_years` in
  `util/dates.py`), so every calendar year is exactly one year long.
  `Simulation.timeline` counts from the start date, and a step's size is its
  difference from the date before, one year for the first step
  (`step_lengths` in `util/numeric.py`, which `Simulation` and the results file
  share). Ages, lead times, lifetimes and the numeric x-values of `Forecast`
  and `Timetable` tables are on the same axis. Whole years from a 1 January
  date end on a 1 January date, to rounding; from another date they can end up
  to 0.84 days off its anniversary, from 1 March, as the calendar years between
  differ in length. A time rebuilt from durations carries a rounding remainder, which a
  test on it drops (`CODESTYLE.md`, Numerics). Days remain only in physical
  averages, such as a vessel's operating days per year or a plant's tons per
  day, converted through `DAYS_PER_YEAR`.
- Timeline and reported dates: the timeline holds every date of the deck and is
  what the model looks ahead over: expectations span it, and the expected
  scope bunkers at held dates to its end. The reported dates are the timeline to
  `EndDate`, the whole timeline by default: the run steps through them,
  applying their events, and results span them
  (`ResultsContext.reported_timeline`). Code that sizes or slices by time names
  which of the two it means.
- Bunkering LP (`simulation/bunker/`), run as two `BunkerAlgorithm`s: the
  existing scope solves the current step for the fleet as it stands, the
  expected scope the dates from the step to the horizon for the decisions.
  Each solves one LP per step, of a date block (`DateBlock`) per held date, a
  date of the timeline the LP holds (`BunkerAlgorithm.get_held_dates`): the
  existing scope the step's own date, the expected scope a list of dates from
  the step on (`HeldDates` in `util/numeric.py`): every date to the end of the
  timeline, or, where `BunkerOptions` sets `AnnualAnticipation` and
  `AnticipationPeriod`, the first `AnnualAnticipation` years from the step, then
  the first of each later calendar period (`lay_out_held_dates`). A date from
  the step on that the expected scope does not hold is skipped. A held date's
  gap is the years its decisions stand for, those from the held date before, the
  first's the time step ending at it. Its period is the years its annual rates
  stand for, those to the next held date, the last's to the end of the timeline,
  as far past the last date as the step ending there; the existing scope's date
  stands for one year. A block's costs weigh by the discount to the step of the
  years of its period (`bunker/_block_weights.py`). A producer's orders and EPC
  sector at a held date stand for its gap: an order's capital weighs by the
  periods of the blocks its plants run in, the EPC sector's costs over the gap.
  Fuel writes what an order runs and costs and how the EPC sector decays over
  the gap of each held date, which `Simulation` hands it. Each column of a
  vessel type holds the total of its vessels (`bunker/_vessel_totals.py`). Its
  count is an input of each block, not a column: a row of the type holds the
  count times a vessel's quantity on its right-hand side, and the bunkering
  writes on the vessel a vessel's values, the totals over the count.
- Domain: a package under `simulation/`; fleet and fuel are the two sides.

## A run

`main` in `app/cli.py` calls `run_deck` in `driver/run.py`, which the test
suites also call and which holds the sequence: parse, `Simulation.initialize`,
per reported date `Parser.read_events` then `Simulation.step`,
`Simulation.finish`, `write_results`. `parser/parser.py` and its phase modules
describe the parser's four phases. A declaration no chain of references
connects to a root type is pruned, never constructed.

`Simulation._perform_time_step` holds the exact order of a step: the first sets
up the existing fleet and production, evolution runs from the second on. The
expected scope runs before the decisions it informs and the existing scope
after them, each on inputs recalculated just before it, so the step's fuel goes
to the fleet those decisions left. The expectations derived from the deck's
inputs alone, the emission coefficients among them, are recalculated only at
the first step and at a step whose events change the inputs, and serve both
scopes of every step until then.

A speed-managed vessel type's speed is decided inside the expected scope, with
its fuel, so the order around it follows from what each part reads. A step
starts at the mean speed the existing scope sailed the step before. The fleet
offers the expected scope one table of speed bins around it, each marked with
the first year that may sail it: the step's own year the bins within one step's
`MaximumSpeedChange`, a later year also those out to the limit summed over the
steps to it, up to the technical limits. The LP also holds the mean speed of
each later held date's work within reach of the held date before: the limit
summed over the steps between them. The expected
scope's choice for the step's own year becomes the year's operation before the
fleet evolution, which sizes the fleet to it. The fleet then rebuilds the table
at the technology the step left, around that choice, for the existing scope,
whose year may choose again among the bins of the step's own year; its mean
speed is where the next step starts. Where the fleet takes the route's speed as
optimal, a vessel type is offered no bins until a step's expected scope holds
it in its own year with a speed beside the route's within reach, whose prices
calibrate the cost of a ship-year once.

Both scopes book a vessel type's energy at its last plan, with or without
speed management: the technology mix groups the latest expected scope was built
with and the bins it chose for each year. The fleet keeps the plan right after
that scope's solve, before the step's technology installation and evolution
change the groups, so the existing scope of a step books at the step's own
expected scope, and the next step's expected scope at it too. The step's
technology installation values each technology at that plan as well: on its
groups, at the operation of each year, at the expected scope's prices.

## Package map

- `simulation/`: the model; `Simulation` orchestrates and does no model work.
  - `fleet/` owns `Fleet` and `Vessel`, `fuel/` owns `Fuel`, `Producer`,
    `Plant` and `Port`, `policy/` owns `Regulation` and `Levy`. Each such
    `core/nodes/x.py` has `core/expectations/x_expectation.py` and, `Fuel`
    aside, `core/results/x_results.py`. The node's calculations live in its
    owning domain.
  - `bunker/` owns no node; its settings are the general node `BunkerOptions`.
    It reads the LP's regulation inputs from the expectations `policy/` writes;
    each fuel's market, and each producer's EPC sector, its capacity, costs
    and decay over each gap and the capital to build its plants, from those
    `fuel/` writes on fuels, producers and plants; and each vessel type's
    operating point, the energy booked for it, the need and window of its
    energy rows, its speed bins and cost of a ship-year from those `fleet/`
    writes on vessels. It writes back on a fuel's expectation what its
    solutions leave of the supply, on a producer's the capacity it orders of
    each plant type and its EPC sector's investment and slot price at each
    held date, on a plant's the part of each order at the sites of each site
    tier, and on a vessel's the prices of its energy and of the allowance its
    cargo-miles earn, the energy delivered, the work it moved to each speed
    bin, the cargo-miles of the work it sailed and each date it held the vessel
    type in; on a vessel's results it writes the energy burnt above the need of
    its energy rows.
  - Speed management is split between the two sides of that boundary. In
    `fleet/`, `speed.py` runs a step's speeds from start to record,
    `speed_range.py` holds the speeds a vessel type can sail, `speed_bins.py`
    builds the table of bins, `ship_year_cost.py` prices and calibrates a
    ship-year, and `_speed_mix.py` holds the arithmetic of a mix of bins; the
    energy of a bin and of the operating point alike comes from
    `technology_effect.py`. `Simulation` derives each vessel type's speed
    limits and speed range once a step and passes them to the functions that
    read them, the booking's among them. `SpeedBins.takes_moved_work` and
    `SpeedBins.first_steps` mark for both sides the bins a year may move work
    to. In `bunker/`, `_moved_work.py` lets the LP move a vessel type's work to
    those bins, and `_constraints/speed_change.py` holds a later held date's
    speed within reach of the held date before.
  - `fleet/booking.py` books each vessel type's energy rows for both scopes,
    with or without speed management: it keeps the type's last plan, writes the
    need and window of each row and the energy booked at the operating point
    and at each bin, and reads back at the solution the booking error and the
    rows booked below zero. `fleet/_plan_operation.py` holds the operations a
    type's rows are booked at, the last plan's among them, and the layout of
    its energy rows, read by the booking and the technology valuation.
  - `economics/` (valuation and choice) and `cohort.py` serve fleet and fuel.
- `core/`: the model definition only.
  - Node classes, which hold state and, for the calculators, value semantics.
    A file in `nodes/` holds one class, a node class or a base shared by node
    classes, and nothing else: no module-level helper or constant. Beyond a
    calculator's value semantics, node methods stay thin, delegating rather
    than computing. Logic or a table they need lives in a flat module of
    `core/`.
  - `expectations/` and `results/`.
  - Flat modules for the DSL values, the registries, the sweeps and the node
    maps.
- `parser/`, `output/`, `driver/`, `app/` (its `RunLog` alone configures
  logging), `util/` and `exceptions.py`, as their docstrings say.

Fleet, fuel and policy share a file layout:

- `initialization.py` (fleet and fuel only) sets up the first step's fleet or
  production.
- `expectation.py` holds expectations from the deck's inputs at the start of
  each step. In fleet it also holds the forecast of the fleet's own evolution,
  which applies the rules the evolution step applies, through the functions the
  step calls, so that a forecast one step ahead equals what the step then does.
  In fuel, the markets (`market.py`) forecast the delivery and decommissioning
  of the plants in service and in the pipeline, and of the plants a producer
  can still order at each held date of the expected bunkering, over its gap,
  by the rules the evolution step applies,
  through the functions it calls; the expected bunkering decides the orders
  and the EPC sectors' investment, and the step commits the orders of its own
  year and, from the capital they take and the investment foreseen for it,
  the EPC sector's capacity at the next step, then delivers and decommissions,
  so the plants in service are those it foresaw, those delivered within the
  step included.
- `results.py` records results at the end of each step, except one read off a
  value the step replaces before then, which it records before the value is
  replaced.
- `post_process.py` derives results from the time steps' results after the
  run.

Every other module of these domains is named for a concept of the domain. It
writes the expectations it computes itself, deck-derived or not.

A package's public names are what its `__init__.py` re-exports, imported from
the package. A leading underscore means imported only inside the package.

`core/` and `util/` re-export only part, the rest imported by module path.

An `__init__.py` holding only a docstring is deliberate and gains no
re-exports, for one of two reasons:

- In `navigate/`, `simulation/`, `core/nodes/` and `core/general_nodes/`,
  re-exports would load far more than an import needs.
- In `simulation/bunker/_constraints/` and `simulation/bunker/_transfer/`, the
  bunker modules import each module of these packages by name.

## Layering

In the table:

- A unit is a package or module with a row.
- `__init__` stands for `navigate/__init__.py`, and `simulation` for
  `simulation/__init__.py` alone.
- `foundation` stands for `util/` and `exceptions.py`.
- `domains` stands for the five domains.

```
util, __init__, simulation         → (nothing)
exceptions                         → util
core                               → foundation
simulation.economics               → core, foundation
simulation.cohort                  → core, foundation
simulation.fleet, simulation.fuel  → simulation.economics, simulation.cohort,
                                     core, foundation
simulation.bunker,
simulation.policy                  → core, foundation
parser, output                     → core, foundation
app                                → driver, foundation
simulation.time_stepping           → domains, core, foundation
driver                             → simulation.time_stepping, domains,
                                     parser, output, core, foundation
__main__                           → app
```

A file belongs to the longest unit containing it. It imports only its own unit
and the units right of that unit's arrow, type-only imports included. Units
sharing a row do not import each other.

The table says what a unit may import, not where code belongs. Code goes in
the package of its topic, never in one chosen because every caller may import
it: `simulation/economics/` holds valuation and choice, not whatever fleet and
fuel share. Logic two domains share that has no home on its topic is a
structure to rework upstream, raised with the owners, not a reason to use a
package both may import.

A new top-level module or package needs a row, as does a new module or package
directly under `simulation/`.

No row may let either side of these pairs import the other:

- Any two of bunker, fleet, fuel and policy.
- Economics or cohort, and bunker or policy.
- `parser` and `output`.
- `parser` or `output`, and a simulation unit.

Inside `core/`, runtime imports run one way:

- `nodes/` imports `expectations/`, `results/` and the flat modules directly
  in `core/`.
- `expectations/`, `results/` and `general_nodes/` import only the flat
  modules.
- The flat modules import no subpackage. One that needs a node class imports
  it under `TYPE_CHECKING`. The exception is `core/node_registry.py`, whose
  registries read the classes of `nodes/` and `general_nodes/` at runtime, by
  design.

Imports are absolute (ruff `TID252`).

Nothing checks the layering mechanically; review holds it. A task that needs
the layering changed changes the table with the code.

## Data-flow invariants

- A value computed during the time loop that one of fleet, fuel, policy and
  bunker reads from another lives on the `expectation` of the node it
  describes, whichever domain owns the node: the computing domain writes it,
  the others only read it. The one other route is
  `Simulation` handing a value on as a call argument, such as the counts a
  bunkering LP ran with to the policy functions settling it.
- Speed management crosses between fleet and bunker on a vessel's expectation,
  and between policy and bunker on a regulation's. The fleet writes the
  operating point, the `speed_bins` and the `ship_year_cost`; policy writes,
  beside a vessel's allowance, the allowance a cargo-mile on each leg earns it
  (`allowance_per_cargo_mile*`); the bunkering writes back the
  `moved_work_shares` of the work it moved, the `energy_delivered_*`, the
  energy prices and the price of the allowance a cargo-mile on each leg earns
  (`allowance_pi_leg*`), and, after each solve, the cargo-miles on each leg of
  the work it sailed (`cargo_miles_leg*_sailed`), on which policy settles the
  regulations. The fleet calibrates the `ship_year_cost` at the bunkering's
  prices of the energy, the shore-power limits and that allowance. Across that
  exchange:
  - The LP's right-hand sides read a vessel type at its operating point, the
    count times a vessel's quantity there, an energy row's the count times the
    need booked there. The operating point, its residual and its booked energy
    alike, is exactly the mix of the bins of the step's own year, which every
    year is offered, so an LP that moves no work keeps the operating point,
    and a choice of one bin is that bin exactly. Where it moves none, the
    cargo-miles sailed are the operating point's exactly, and so is a
    regulation's measure of them.
  - A vessel type without bins enters the LP with its operating point alone,
    as with speed management off.
  - The existing scope's choice does not rewrite the operations: a vessel's
    cargo-miles stay the work the fleet was sized for, and the ship-years that
    work took are reported beside them.
  - The next step starts at the mean speed the existing scope sailed.
- The energy crosses from fleet to bunker as a booking (`fleet/booking.py`):
  before each LP the fleet writes on a vessel's expectation the energy booked at
  the operating point and at each bin, and each energy row's need and window per
  year; the LP holds the row of the type's `n` vessels as
  `n need <= delivered <= n (need + window)`, with the moved work's terms
  taken from the booked energy, and knows nothing of technology. A row without
  a window is an equality, and where the need is exact by rule it is the
  residual energy itself. The fleet books at the vessel's `last_plan`, which it
  alone writes and reads. The row's energy at the solution is its need, its
  right-hand side less the moved work's terms, plus what it burns above that.
  A vessel's share of it, the row's over `n`, is what the expected scope writes
  back as the vessel's energy delivered; a vessel's share of what the row burns
  above its need is what the existing scope adds to its `overburned_energy`.
- A `BunkerAlgorithm` builds each LP on a model of its own, created by its
  `Solver` (`bunker/_solver.py`), so nothing of an earlier build stays in it.
  Rows are added, and a row's width set, during the build alone; between its
  solves the LP changes in coefficients and right-hand sides, and may gain
  columns, each with its cost and its coefficients in the rows. A
  row holds the columns of one date block, which reads the inputs of its date
  alone, but for five kinds of row. Two hold the plants a producer orders while
  they run (`bunker/_orders.py`): the capacity of an order's output at a date
  and a feed's limit at a date hold the order columns of the blocks ordered at,
  the date's own and earlier ones. The third holds a vessel type's speed at a
  date (`_constraints/speed_change.py`), and holds the moved-work columns of the
  block before too. The fourth holds the sites a plant type's orders take in a
  site tier (`_constraints/site_capacity.py`): it belongs to the first block and
  holds the site-order columns of every block, as a site stays taken once
  ordered. The fifth carries a producer's EPC capacity from a held date to the
  next (`_constraints/epc_capacity_change.py`): it belongs to the earlier
  date's block and holds the capacity column of the next. Every other row
  links no blocks.
- A solve is one run of the solver, and the values and duals it ends at are
  the step's, whichever of several optimal solutions they are
  (`bunker/_solver.py`). In the expected scope, `BunkerAlgorithm.transfer`
  ends by solving again with a GJ more demanded of each vessel on each energy
  row of every year that needs and delivers no energy at the solution, to price
  those rows (`bunker/_energy_without_demand.py`).
  That solve leaves the model at another solution, so it comes after every
  other transfer and nothing reads the model after it.
- The fleet reads the expected scope's solution at every date from the step.
  A skipped date carries each vessel type's rates, prices and moved work on
  the line between the held dates that held the type, where the type is
  counted, and elsewhere what a held date without the type carries
  (`BunkerAlgorithm.transfer_skipped_dates`). Nothing that stands for a held
  date's gap, such as an order, is written there: what is committed and
  reported is the step's own date, which is always held.
- The plain node attributes another domain reads are:
  - DSL inputs;
  - what the lifecycle hooks derive from them (`Route.distinct_ports`,
    `Plant.has_site_tiers`, `Producer.epc_sector`);
  - node maps;
  - `Vessel.primary_fuel_type` and `Vessel.fleet_assignment`, which the first
    step's fleet initialization sets once and the bunkering LP reads.

  The rest of a node's `# internal variables` group, such as
  `Fleet.increments`, is state its owning domain keeps for itself.
- A node map that derives from DEFINE-only attributes is written once, by
  `Simulation.initialize`. A node map that derives from what events can change
  is written every time step.
- An expectation field holds what its writer stored, or the default its
  constructor gave it, as `core` holds no model work. A quantity derived from
  stored values is computed in the domain that reads it. Where the parts of a
  sum are never read on their own, the writer stores the sum.
- `results` is output for the results file, never a decision's input. A step
  writes a result where it computes it. A result computed from other results is
  written after the run, once those are final, by the domain's `post_process`
  module or, for the global sums, `Simulation.finish`.
- `simulation/` handles no files, console output or arguments. Its one file
  output is an infeasible bunkering LP, written to the path `Simulation` is
  given, with its IIS beside it where the solver finds one.

## Node lifecycle

`Builder` (`parser/_build.py`) runs steps 1 to 8 as the DEFINE pass, and step 9
follows that pass once, before the first date. At every date, events or none,
steps 2 to 8 run again, then step 10.

1. `__init__(name)`: once per kept declaration, in the DEFINE pass only.
2. The DSL setters:
   - in the DEFINE pass, the last assignment of each attribute;
   - at each date, every assignment of the date's events.
3. The parser raises where a `required=True` setter never ran for the node.
4. `initialize_dependencies(...)`, from `seed_dependencies` in
   `core/lifecycle.py`, the one method handed the registries.
5. The DSL commands: one call per command.
6. `build_table` on every table calculator, which builds a table set since
   the last pass.
7. The sweep that applies defaults:
   - in the DEFINE pass, the `initialize` sweep: `apply_defaults`, then
     `apply_command_defaults`;
   - at each date, the `reinitialize` sweep: `apply_command_defaults` only.
8. The `validate` sweep: `check_requirements`, then `check_consistency`, on
   every node, then the rules relating nodes that do not reference each other.
9. `Simulation.initialize`, once: `initialize_expectation`,
   `initialize_results`.
10. `Simulation` calls `check_dynamic_consistency` at the start of each step,
    never in the DEFINE pass.

`Node` (`core/node.py`) declares five hooks: `apply_defaults`,
`apply_command_defaults`, `check_requirements`, `check_consistency` and
`check_dynamic_consistency`. A node overrides these, never the `@final`
`initialize` and `reinitialize`. The three `initialize_*` methods are not
declared on `Node`. `seed_dependencies` and `Simulation` call them type by
type.

`None` on a DSL input means unassigned; no DSL value is `None`. General nodes
take their assignments, the required-attribute check and `check_requirements`,
in the DEFINE pass alone (`Builder.build_general_nodes`).
