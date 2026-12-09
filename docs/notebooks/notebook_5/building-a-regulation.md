<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Building a regulation with an AI assistant

This page is written for the AI assistant that turns a policy, described in a
prompt or in a text such as an IMO submission or a national law, into a Navigate
regulation, and for the person checking its work. It is the second step of a case:
the first, [Building a deck with an AI assistant](building-a-deck.md), builds a deck
that runs, with a policy taken as it is from the list in its Deck rules (*Policy*);
this step designs any other policy, in that deck. The first page's rules on
finding Navigate, numbers, deck rules and reporting all apply here; this one adds
what a policy needs. Read both before writing any file. Where the prompt and this
page disagree, the prompt wins.

The deck of the first step stays as it is: its run is the case without the new
policy, to compare with. Keep its results file under another name (for example
`no_policy.parquet`) before the first run of this step.

The attributes and commands, with their units, limits and defaults, are on the
reference manual's [Regulation](../../reference_manual/regulation.md) and
[Levy](../../reference_manual/levy.md) pages: read both. This page does not repeat
them; it says which to use for which part of a policy. Tested prompts that
describe a policy are in the [regulation bank](regulation-bank.md).

## Where the regulation goes

A policy is one file, `includes/<policy>.inc`, holding its Regulation or Levy and
the Forecasts and Variables they read. The deck it goes into:

- **A global policy** (an IMO measure, a worldwide carbon price): the IMO deck,
  `docs/notebooks/notebook_5/imo_proposal/`. Start the case from it (on Colab,
  `_new_case.py imo-proposal`), then write your file over
  `includes/imo_proposal.inc`. Keep the name `imo_nzf` for an IMO-style measure: the
  deck's levers (`GLOBAL_STANDARD_TARGET`, `GLOBAL_STANDARD_PENALTY`,
  `NO_GLOBAL_STANDARD`) act on `imo_nzf`, `imo_nzf_threshold` and
  `imo_nzf_remedial_cost`. A policy that is not a fuel standard drops those levers
  and their files, and says so.
- **A regional or national policy**: the deck of the case it applies to, built as
  `building-a-deck.md` says, with the file added after `Load DefaultRegulation`.
  Its Jurisdiction lists the deck's own ports, as the example decks do.

Keep the comparison clean, as `simulations/scenarios/` does: each proposal deck
there is `business_as_usual` with one file added from `0_includes/`, so two runs
differ by the policy alone.

The EU ETS and FuelEU Maritime come with `Load DefaultRegulation` in every library
deck. A policy that replaces one of them leaves it out (`Import Regulation` the one
you keep), and says so.

## Worked examples

Read the one closest to the policy before writing. Each states, in its header, what
the policy sets and how it is modelled.

| Example | File | What it shows |
|---|---|---|
| EU ETS | `assumptions/defaults/Regulation/eu_ets.inc` | A carbon price as a Regulation: ABSOLUTE, threshold 0, every tonne paid at RemedialCost; a phase-in multiplying the price; 100 % of voyages inside the jurisdiction, 50 % of voyages in or out; the policy's own emission factors and GWPs |
| FuelEU Maritime | `assumptions/defaults/Regulation/fuel_eu.inc` | A fuel standard: INTENSITY, FLEXIBLE, WTW; the policy's default WTT values replacing Navigate's |
| CII | `assumptions/defaults/Regulation/cii.inc` | A transport measure; thresholds by ship class and size through wildcards; tracked only (RemedialCost 0) |
| MEPC 85/3/8 | `simulations/scenarios/0_includes/mepc_85_3_8.inc` | The IMO Net-Zero Framework as approved: a yearly target path, a remedial unit price, international ships only, foresight before the first target year |
| ISWG-GHG 23/2/6 | `simulations/scenarios/0_includes/iswg_ghg_23_2_6.inc` | A multiplier for zero- and near-zero-emission fuels, as a credit that counts in this regulation only |
| MEPC 85/3/17, 85/7/30 | `simulations/scenarios/0_includes/mepc_85_3_17.inc`, `mepc_85_7_30.inc` | Detention in place of remedial units, as a high remedial price |
| EU rules on a deck's own ports | `simulations/examples/example_1/includes/eu_ets.inc`, `fuel_eu.inc`; `example_3/includes/` | The library's EU ETS and FuelEU copied with the deck's named ports as Jurisdiction, emission factors kept only for the fuels the deck has; example 3 applies them to a Baltic network |
| A net-zero framework on named ports | `simulations/examples/example_1/includes/net_zero_framework.inc`, `example_2/includes/` | A fuel standard written as reductions, a fraction times the reference of 93.3 gCO2e/MJ (`Multiplier = 93.3`) |
| CII by ship size | `simulations/examples/example_1/includes/cii.inc` | One reduction path copied per size (`Copy Forecast`) and scaled to each size's reference line (`Multiplier`); `set_vessel_capacity` for the transport measure |
| MEPC 83 draft, two tiers | the Caribbean entry of `prompt-bank.md` | Two Regulations that add up: a direct-compliance tier and a base tier, each with its own price |
| National CO2 price | the Rhine entry of `prompt-bank.md` | A copy of `eu_ets` with its own Jurisdiction and price |

## The regulation sheet

Before writing any file, read the policy text and show the person a **regulation
sheet**: one row for each design choice below that the policy settles, in the
order of the table. Each row gives what the policy says, the setting you will
write, and where the value comes from: the policy text (cite it), GIVEN by the
person, INVENTED by you, or **not modelled**, with the reason. A choice the text
leaves open is INVENTED, and the row says what you chose. Ask only for the sheet's
approval, and write no file before it.

Keep the sheet to what the policy changes: a row for a setting left at its default
only when the policy text mentions it.

## Design choices and their settings

| Choice | Setting | Notes |
|---|---|---|
| **Instrument** | `Regulation` (a limit, with a penalty for missing it) or `Levy` (a charge or subsidy per tonne) | A carbon price can be either: a Levy charges the fuel bunkered in its ports; a Regulation counts the voyages, so its share of a voyage can be set (below). A fee-and-rebate scheme is a Levy with `Scheme = BOTH` |
| **What is measured** | `Measure`: ABSOLUTE (t/year), INTENSITY (kg/GJ, the same number as g/MJ), TRANSPORT_NOMINAL or TRANSPORT (g per cargo-mile) | A Levy always works on intensity against its thresholds |
| **Which emissions** | `Scope` (WTT, TTW, WTW), `Emissions`, `Fuels`, `IncludeSlip` | A policy that counts methane slip through its own TTW factors sets `IncludeSlip = FALSE`, as the EU rules do |
| **How they are counted** | `set_gwp`, `EmissionsLifetime`; `set_fuel_wtt`, `set_fuel_ttw` | The policy's own GWPs and default emission factors replace Navigate's in this regulation only. Write `set_fuel_wtt(fuel, "*", 0)` before the factors you set, so none of Navigate's remain |
| **Where it applies** | `Jurisdiction`; `IntraFraction`, `InterFraction`, `ExtraFraction` | The share of a voyage counted when both ports, one port or no port are in the jurisdiction. Every port listed must be on a route of the deck. A Levy has no fractions: it charges by bunkering port |
| **Which ships** | `set_include_vessel`, with wildcards on the vessel names; `set_vessel_capacity` for a transport measure | A Regulation or Levy you write covers no ship until it includes one. Library names end in `_international` or `_domestic` and start with the class and size (`bulk_carrier_80k_dwt*`), so the wildcards select by trade, class or size |
| **Target path** | `set_vessel_threshold("*", Forecast(...))`; a threshold per vessel name if they differ, each a `Copy Forecast` of one path with its own `Multiplier` (example 1's CII) | Enter the policy's values in its own unit; one value per year held through the year is `Interpolate = PREVIOUS`; after the last year, `Extrapolate = FLAT`. A target given as a reduction is a fraction of the reference times the reference (`Multiplier`), as Session 2's `gfs` does |
| **Tiers** | one Regulation per tier, each with its threshold and its price | The costs add up: the second tier's price is what the policy charges beyond the first's |
| **Compliance flexibility** | `Scheme`: INDIVIDUAL (each ship complies) or FLEXIBLE (ships that beat the target sell surplus units to ships that miss it, within the year) | Under FLEXIBLE the remedial price caps the surplus unit price |
| **Banking and borrowing** | *to come* | Surplus carried to later years, or shortfall paid back later. This section will say how. Until then, mark it "not modelled" in the sheet |
| **Penalty** | `RemedialCost`, a price per tonne of shortfall | A penalty that is not a price (detention, loss of a certificate) is a high price standing in for it, marked as a proxy; the MEPC 85/3/17 file says how high a price still keeps the model stable |
| **Multipliers and rewards for some fuels** | an Emission of your own with GWP 0 in the library, `set_gwp` 1 in this regulation, and a negative `set_fuel_wtt` of it for each eligible fuel | The credit lowers those fuels' intensity in this regulation only (ISWG-GHG 23/2/6). Say that a regulation sets factors per fuel, not per engine |
| **Phase-in** | a Forecast multiplying the price or the threshold | As `eu_ets_maritime_phase_in` does for the EU ETS |
| **Start and foresight** | the regulation in force from the start, non-binding until its first year (a threshold no ship exceeds, a remedial price of 0); or `Active = FALSE`, switched on in EVENTS | The first lets investors see the policy coming, as the IMO files do; the second makes it a surprise. Say which in the sheet |

`AllowThresholdAdjustment` lowers the target to what the ships can reach when they
cannot comply. Leave it at FALSE unless the policy says the target adapts, or the
run fails to converge and the person agrees.

## Rules for every regulation

- A Regulation or Levy you write covers no ship unless it says
  `set_include_vessel("*", TRUE)` (or names the vessels). The library's `eu_ets` and
  `fuel_eu` already cover every ship: to cover only some, write
  `set_include_vessel("*", FALSE)` first, then the vessels it covers.
- The simplest national carbon price is a copy of the library's `eu_ets` Regulation
  with its Jurisdiction and RemedialCost changed (the Rhine entry of the prompt
  bank).
- Name every Regulation, Levy, Forecast and Variable once across the deck: a
  Regulation cannot share its name with the Forecast that sets its price.
- A copied or imported library regulation brings every reference it makes: copying
  `eu_ets` needs all the fuels it names to exist, so import every one your deck does
  not already have rather than deleting lines from the copy.
- Check the time grid against the policy's dates: a coarse grid with no step in the
  first target year never simulates it (`building-a-deck.md`, Deck rules).
- A Levy with `UpperThreshold` below `LowerThreshold` at any active date stops the
  run.
- Every number of the policy carries a comment citing the text, paragraph or table
  it comes from. A value the text does not give (a price after its last year) is
  INVENTED, and the header says so, as the IMO files do.
- The header of the file states, as the files in `simulations/scenarios/0_includes/`
  do, *what the policy sets, as entered* and *how it is modelled*, including what
  is not modelled.

## Before you say it works

Report as `building-a-deck.md` says, then, for the regulation, from the results
file (its fields are in the reference manual's
[results file](../../reference_manual/results_file.md) page, sections *Expenses and
compliance* and *Regulation*):

- the threshold and the compliance achieved in the first target year, a middle
  year and the last year (`regulation.vessel_threshold`,
  `regulation.vessel_compliance`), for the ships it covers;
- the remedial units and the regulation's cost (`remedial_units`,
  `regulation_expenses`, or `levy_expenses` for a Levy), and under FLEXIBLE the
  surplus unit price (`regulation.flexibility_cost`);
- the first step's run, without the new policy, side by side: emissions,
  transport costs and fuel mix in 2050.

A regulation whose remedial units stay large to the end means the ships cannot
meet it at its price: say so, rather than read its emissions as the policy's
effect.

## Testing this page

The four IMO files carry their own reference: hand a fresh assistant the *What the
proposal sets, as entered* lines of one file as the policy text, with the IMO deck
as the base, and compare its run with the shipped file's
(`python docs/notebooks/notebook_5/_compare_runs.py BUILT.parquet REFERENCE.parquet`,
PASS within 0.2 %).
