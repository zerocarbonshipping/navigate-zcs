<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Building a regulation: rules for the AI assistant

Step 2 of a case: write a policy (from a prompt, an IMO submission, a law) as a
Navigate regulation in the deck step 1 built. `building-a-deck.md` applies too;
read both before writing a file. The prompt wins over this page.

- Keep step 1's deck as it is: its run is the case without the policy. Write the
  policy in a file of its own, `includes/<policy>.inc`, then add and run it with
  `python docs/notebooks/notebook_5/_add_policy.py --file includes/<policy>.inc`:
  it keeps step 1's run in `parquets/`, adds the file's line to the `.nav` (and
  the `.unc`), runs the deck, and prints what the policy changes and its own
  numbers. After a fix to the file, run the same command again. Add the line no
  other way.
- Attributes, units, limits, defaults: `docs/reference_manual/regulation.md` and
  `docs/reference_manual/levy.md`; read both.
- Tested prompts, one per kind of policy: `regulation-bank.md`. Take the entry of
  the policy's kind, or the line of its Variants table, and change what differs.

## Where the regulation goes

One file, `includes/<policy>.inc`: its Regulation or Levy, and the Forecasts and
Variables they read.

- Global policy on the world fleet (IMO measure, worldwide carbon price): the
  IMO deck without its policy (`_new_case.py imo-proposal --policy none`),
  which drops the deck's levers on it. An IMO-style measure keeps the names
  `imo_nzf`, `imo_nzf_threshold` and `imo_nzf_remedial_cost`, as the IMO files.
- Any policy on a case of its own (a trade, a regional network), global or
  not: the case's deck; Jurisdiction = the deck's ports it covers.
- Two runs differ by the policy alone, as in `simulations/scenarios/`
  (`business_as_usual` plus one file from `0_includes/`).
- `Load DefaultRegulation` brings the EU ETS and FuelEU Maritime. A policy that
  replaces one: drop the Load, `Import Regulation` the one kept; say so.

## Worked examples

Read the one closest to the policy before writing; its header says what the policy
sets and how it is modelled.

| Example | File | What it shows |
|---|---|---|
| EU ETS | `assumptions/defaults/Regulation/eu_ets.inc` | Carbon price as a Regulation: ABSOLUTE, threshold 0, every tonne paid at RemedialCost; phase-in multiplying the price; 100 % of legs inside the jurisdiction, 50 % in or out; the policy's own emission factors and GWPs |
| FuelEU Maritime | `assumptions/defaults/Regulation/fuel_eu.inc` | Fuel standard: INTENSITY, FLEXIBLE, WTW; the policy's default WTT values replacing Navigate's |
| CII | `assumptions/defaults/Regulation/cii.inc` | Transport measure; thresholds by ship class and size through wildcards; tracked only (RemedialCost 0) |
| MEPC 85/3/8 | `simulations/scenarios/0_includes/mepc_85_3_8.inc` | IMO Net-Zero Framework as approved: yearly target path, remedial unit price, international ships only, foresight before the first target year |
| ISWG-GHG 23/2/6 | `simulations/scenarios/0_includes/iswg_ghg_23_2_6.inc` | Multiplier for zero- and near-zero-emission fuels, as a credit counting in this regulation only |
| MEPC 85/3/17, 85/7/30 | `simulations/scenarios/0_includes/mepc_85_3_17.inc`, `mepc_85_7_30.inc` | Detention in place of remedial units, as a high remedial price |
| EU rules on a deck's own ports | `simulations/examples/example_1/includes/eu_ets.inc`, `fuel_eu.inc`; `example_3/includes/` | Library EU ETS and FuelEU with the deck's named ports as Jurisdiction, emission factors only for the deck's fuels; example 3: a Baltic network |
| Net-zero framework on named ports | `simulations/examples/example_1/includes/net_zero_framework.inc`, `example_2/includes/` | Fuel standard written as reductions: a fraction times the reference 93.3 gCO2e/MJ (`Multiplier = 93.3`) |
| CII by ship size | `simulations/examples/example_1/includes/cii.inc` | One reduction path copied per size (`Copy Forecast`), scaled to each size's reference line (`Multiplier`); `set_vessel_capacity` for the transport measure |
| MEPC 83 draft, two tiers | Caribbean entry of `prompt-bank.md` | Two Regulations that add up: a direct-compliance tier and a base tier, each with its price |
| National CO2 price | Rhine entry of `prompt-bank.md` | Copy of `eu_ets` with its own Jurisdiction and price |

## The plan: the case sheet's Policy section

- The approved case sheet's Policy section (`building-a-deck.md`, Deck rules,
  *Policy*) is this step's plan: build it as approved, without asking again.
- A design choice it left open, or a number that must change once you write the
  file: show only those lines, marked as changes, in the section's format, and
  ask before writing. Never change a GIVEN number on your own: suggest, and wait
  for approval.
- No case sheet (a prompt that brings the policy alone, as the regulation bank's
  entries): show the Policy section first, in that format, and ask whether the
  person wants to change any number and for approval. Write no file before it.
- Rows in the table's order below. A setting left at its default gets a row only
  when the policy text mentions it.

## Design choices and their settings

| Choice | Setting | Notes |
|---|---|---|
| **Instrument** | `Regulation` (a limit, penalty for missing it) or `Levy` (charge or subsidy per tonne) | Carbon price: either. A Levy charges the fuel bunkered in its ports; a Regulation counts voyages, so its share of a voyage can be set. Fee-and-rebate: a Levy with `Scheme = BOTH` |
| **What is measured** | `Measure`: ABSOLUTE (t/year), INTENSITY (kg/GJ = g/MJ), TRANSPORT_NOMINAL or TRANSPORT (g per cargo-mile) | A Levy always works on intensity against its thresholds |
| **Which emissions** | `Scope` (WTT, TTW, WTW), `Emissions`, `Fuels`, `IncludeSlip` | Slip counted in the policy's own TTW factors: `IncludeSlip = FALSE`, as the EU rules |
| **How they are counted** | `set_gwp`, `EmissionsLifetime`; `set_fuel_wtt`, `set_fuel_ttw` | The policy's GWPs and factors replace Navigate's in this regulation only. Scope WTT or WTW: write `set_fuel_wtt(fuel, "*", 0)` before the WTT factors you set for that fuel, so none of Navigate's remain; a fuel given no WTT factor keeps Navigate's own (an e-fuel computed from its production chain), so never zero `"*"` fuels at once; Scope TTW sets no WTT |
| **Where it applies** | `Jurisdiction`; `IntraFraction`, `InterFraction`, `ExtraFraction` | Share of a leg counted when both, one or no port is in the jurisdiction; time in a port inside it counts at `IntraFraction`, in a port outside not at all. Every port listed is on a route of the deck. A Levy has no fractions: it charges by bunkering port |
| **Which ships** | `set_include_vessel`, wildcards on vessel names; `set_vessel_capacity` for a transport measure, in the unit of the policy's reference line (the IMO CII lines: dwt, also for container ships) | Covers no ship until it includes one. Library vessel names start with class and size (`bulk_carrier_80k_dwt*`) and end in `_international` or `_domestic`: select by trade, class or size |
| **Target path** | `set_vessel_threshold("*", Forecast(...))`; per vessel name if they differ, each a `Copy Forecast` of one path with its own `Multiplier` (example 1's CII) | Values in the Measure's unit (Rules for every regulation, *Units*); one value per year held through the year: `Interpolate = PREVIOUS`; after the last year: `Extrapolate = FLAT`. A target as a reduction: the fraction times the reference (`Multiplier`), as Session 2's `gfs` |
| **Tiers** | one Regulation per tier, each with its threshold and price | Costs add up: the second tier's price is what the policy charges beyond the first's |
| **Compliance flexibility** | `Scheme`: INDIVIDUAL (each ship) or FLEXIBLE (surplus units sold to ships that miss, within the year) | Under FLEXIBLE the remedial price caps the surplus unit price |
| **Banking and borrowing** | not modelled: each year stands alone | Surplus carried forward or shortfall paid back later: say in the Policy section that it is left out |
| **Penalty** | `RemedialCost`, price per tonne of shortfall | A penalty that is not a price (detention, lost certificate): a high price standing in for it, marked as a proxy; the MEPC 85/3/17 file says how high still keeps the model stable |
| **Multipliers and rewards for some fuels** | an Emission of your own with GWP 0 in the library, `set_gwp` 1 in this regulation, a negative `set_fuel_wtt` of it per eligible fuel | Lowers those fuels' intensity in this regulation only (ISWG-GHG 23/2/6). Factors are per fuel, not per engine: say so |
| **Phase-in** | a Forecast multiplying the price or the threshold | As `eu_ets_maritime_phase_in` for the EU ETS |
| **Start and foresight** | in force from the start, non-binding until its first year (threshold no ship exceeds, remedial price 0); or `Active = FALSE`, switched on in EVENTS | The first lets investors see it coming (the IMO files); the second is a surprise. Say which in the Policy section |

`AllowThresholdAdjustment` (lowers the target to what ships can reach): FALSE,
unless the policy says the target adapts, or the run fails to converge and the
person agrees.

## Rules for every regulation

- Coverage: a Regulation or Levy you write needs `set_include_vessel("*", TRUE)`
  (or the vessels it covers). The library's `eu_ets` and `fuel_eu` cover every
  ship: to cover some, `set_include_vessel("*", FALSE)` first, then those vessels.
  An IMO file covers only `*_international`: on a deck without such names, change
  that line.
- National carbon price: copy the library's `eu_ets`, change Jurisdiction and
  RemedialCost (Rhine entry of the prompt bank).
- A value computed from nodes goes in angle brackets:
  `<Forecast("a") * Forecast("b")>`; a bare `*` between nodes stops the parse
  (`docs/reference_manual/dsl_reference.md`, Expressions).
- One name per Regulation, Levy, Forecast and Variable across the deck: a
  Regulation cannot share its name with its price Forecast.
- A copied regulation brings every reference it makes: import the fuels it names
  (`building-a-deck.md`, Deck rules, *Policy*).
- Time grid against the policy's dates: a coarse grid with no step in the first
  target year never simulates it (`building-a-deck.md`, Deck rules).
- A Levy with `UpperThreshold` below `LowerThreshold` at any active date stops the
  run.
- Units: every number in the unit `regulation.md` or `levy.md` gives its
  attribute, never the policy text's:
  - threshold, by `Measure`: ABSOLUTE t a year; INTENSITY kg per GJ (g per MJ is
    the same number); TRANSPORT, TRANSPORT_NOMINAL g per cargo-mile;
  - a Regulation's `RemedialCost`, a Levy's `Rate`: USD of 2024 per t of the
    emission counted (t CO2e when `set_gwp` is set);
  - a Levy's thresholds: kg per GJ; emission factors: t per t of fuel; GWP: t
    CO2e per t.

  A GIVEN number in another unit, currency or year: convert it as
  `building-a-deck.md`, Numbers, says (original, each factor with its source,
  result; in the comment, the header and the Policy section). Any doubt on a
  GIVEN number or its conversion: ask, with your suggestion, and wait for the
  answer (`building-a-deck.md`, Numbers). Compute every
  conversion with `python -c`, never by head, and check the result is in the
  attribute's unit. Common cases:
  - EUR or another currency, money of another year: rate and index as
    `building-a-deck.md`, Numbers, proposes;
  - a price per t of fuel: divide by the fuel's CO2 factor (t CO2 per t fuel)
    to get USD per t CO2;
  - gCO2e per MJ: same number in kg per GJ; per kWh: divide by 3.6 for per MJ;
  - a reduction in %: the fraction times the reference, in kg per GJ.
- Every number of the policy: a comment citing the text, paragraph or table. A
  value the text does not give (a price after its last year): INVENTED, said in
  the header, as the IMO files do.
- File header, as in `simulations/scenarios/0_includes/`: *what the policy sets,
  as entered* and *how it is modelled*, including what is not modelled.

## Before you say it works

Report as `building-a-deck.md` says, then from the results file
(`docs/reference_manual/results_file.md`, *Expenses and compliance*, *Regulation*):

- threshold and compliance achieved, for the ships covered, in the first target
  year, a middle year and the last year (`regulation.vessel_threshold`,
  `regulation.vessel_compliance`);
- remedial units and cost (`remedial_units`, `regulation_expenses`; a Levy:
  `levy_expenses`); under FLEXIBLE, the surplus unit price
  (`regulation.flexibility_cost`);
- step 1's run side by side: emissions, transport costs, fuel mix in 2050.

`_add_policy.py --file` prints all three: the policy's threshold, what the ships
achieve, remedial units and cost in the first year it binds, a middle year and
the last (a Levy: what it collects), and the difference from step 1's run.

A limit (a threshold above 0) with remedial units still large at the end: the
ships cannot meet it at its price. Say so; do not read its emissions as the
policy's effect. A carbon price (threshold 0) charges every tonne: its remedial
units are the emissions it covers, and the change in emissions is its effect.
