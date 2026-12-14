<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Regulation bank

Tested prompts that describe a policy in words, for an AI assistant to write as a
Navigate regulation in a deck that already runs (rules: `building-a-regulation.md`,
after `building-a-deck.md`; decks: `prompt-bank.md`).

## Index

One entry per kind of policy. A policy of the person's own: take the entry of its
kind, change what differs.

| Entry | Kind | The policy | Base deck | Reference |
|---|---|---|---|---|
| `reg-eu-ets` | carbon price on emissions | EU ETS: every tonne of CO2e burnt on board paid at the allowance price, at the EU ports | Session 1's copper trade | `docs/notebooks/notebook_1/copper_trade/`, same results expected |
| `reg-fuel-eu` | regional fuel intensity standard | FuelEU Maritime: a well-to-wake greenhouse gas intensity limit on the energy used, pooled within the year, the shortfall paid at a penalty, at the EU ports | Session 1's copper trade | `docs/notebooks/notebook_1/copper_trade/`, same results expected |
| `reg-cii` | transport-work intensity rating, tracked only | IMO Carbon Intensity Indicator: each ship's CO2 per capacity-mile against a reference line for its size, tightening yearly, no penalty | example 1 (`mainline-feeders`): mainliners and feeders | a fresh run of `simulations/examples/example_1/example_1.nav`, same thresholds and compliance expected |
| `reg-mepc-85-3-8` | pooled fuel intensity standard | IMO Net-Zero Framework as MEPC 85/3/8 proposes it: a fuel intensity limit with pooled surplus units and a remedial price, on international ships | Session 2's business as usual | `docs/notebooks/notebook_5/imo_proposal/`, same results expected |

## Variants

Start from the entry named, change only what the line says. Not tested on their
own: their entry's test covers them. The person's numbers are GIVEN, and any doubt
on them is a question (`building-a-deck.md`, Numbers).

| Variant | From | Change |
|---|---|---|
| National carbon price | `reg-eu-ets` | `RemedialCost` = the person's price Forecast (USD of 2024 per t CO2e), Jurisdiction = that country's ports, `set_include_vessel` as they say. Worked deck: `rhine` (`prompt-bank.md`) |
| A charge per tonne of fuel | `reg-eu-ets` | CO2 only; price per t fuel / the fuel's CO2 factor = price per t CO2 (`building-a-regulation.md`, *Units*); ask which emissions count |
| EU rules on the whole voyage | `reg-eu-ets`, `reg-fuel-eu` | add the non-EU port to Jurisdiction: every leg counts in full (`docs/notebooks/notebook_1/copper_trade/includes/eu_rules_whole_voyage_1.inc`) |
| Stricter or looser FuelEU | `reg-fuel-eu` | a target Forecast of the person's own, a reduction path with `Multiplier = 91.16`, named apart from the library's; "20 % stricter" reads two ways: ask |
| FuelEU without pooling | `reg-fuel-eu` | `Scheme = INDIVIDUAL` |
| Another FuelEU penalty | `reg-fuel-eu` | `RemedialCost` = the person's value per t CO2e; the library's 760 USD per t CO2e stands for 2,400 EUR per t VLSFO-equivalent (`assumptions/defaults/Variable/fuel_eu_remedial_cost.inc`) |
| CII with a penalty | `reg-cii` | `RemedialCost` > 0 per t CO2: the owners then see it; GIVEN, or INVENTED with a question |
| Another IMO proposal | none | a ready-made policy: copy its file unchanged (`building-a-deck.md`, Deck rules, *Policy*): `mepc_85_3_17.inc`, `mepc_85_7_30.inc`, `iswg_ghg_23_2_6.inc` in `simulations/scenarios/0_includes/` |
| IMO framework with the person's targets or prices | `reg-mepc-85-3-8` | its target table or price path; foresight and the non-binding years as the entry |
| Fuel standard written as reductions | `reg-mepc-85-3-8` | targets as fractions of a reference, `Multiplier = 93.3`: Session 2's `docs/notebooks/notebook_2/global_case/includes/mid_regulation.inc` |
| Two tiers | `reg-mepc-85-3-8` | one Regulation per tier, each with its threshold and price; the costs add up (MEPC 83 draft: Caribbean entry of `prompt-bank.md`) |
| A credit for some fuels | `reg-mepc-85-3-8` | ISWG-GHG 23/2/6's multiplier (`simulations/scenarios/0_includes/iswg_ghg_23_2_6.inc`; `building-a-regulation.md`, Design choices) |

## Entries

### The EU ETS on a specific trade
<!-- bank:reg-eu-ets -->
<!-- tested-prompt: cb4d5bcfb6ba -->
Case: the library's EU ETS (`assumptions/defaults/Regulation/eu_ets.inc`), in words
only, written into Session 1's copper trade in place of its own copy; the result is
Session 1's deck, so the run must give its numbers.

````text
You are helping me add a regulation to a Navigate deck and run it. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md and docs/notebooks/notebook_5/building-a-regulation.md in it and follow them. Where this prompt and the guides disagree, this prompt wins.

THE DECK
Session 1's copper trade: 300 Panamax bulk carriers from San Antonio, Chile, to Rotterdam and back, under the EU ETS and FuelEU Maritime at Rotterdam. Start the case from it with python docs/notebooks/notebook_5/_new_case.py copper, then delete simulations/user/my_simulation/includes/eu_ets.inc without opening it, and write that file yourself. Change nothing else in the deck. Do not open assumptions/defaults/Regulation/eu_ets.inc, any file of docs/notebooks/notebook_1/copper_trade/, or the case's levers.inc, no_eu_ets_*.inc and eu_rules_whole_voyage_*.inc: they hold the answer.

THE POLICY
The EU Emissions Trading System for shipping. Write it in includes/eu_ets.inc as one Regulation named eu_ets.
- What it prices: the greenhouse gases the ships emit on board (tank to wake): carbon dioxide, methane and nitrous oxide, each tonne in CO2 equivalent with global warming potentials 1, 28 and 265. Methane slip is counted in each fuel's methane factor, not on its own.
- How: every tonne is paid at the allowance price, with no free allowance; each ship on its own, with no pooling.
- The price: Forecast("eu_ets_carbon_credit_price") times Forecast("eu_ets_maritime_phase_in"), the share of emissions the shipping companies must surrender.
- Where: Rotterdam, the deck's only EU port. A leg (one sailing from one port to the next) between two EU ports counts in full, a leg between an EU port and a port outside the EU counts half, a leg outside the EU not at all; a port stay counts at its own port.
- Whom: every ship.
- Emission factors, from the library's EU defaults (MRV Maritime Regulation, Annex I), for every fuel the deck holds: fuel oil's carbon dioxide is Variable("eu_default_diesel_carbon_dioxide"), LNG's Variable("eu_default_methane_carbon_dioxide"). Bio-methanol, e-methanol and e-ammonia are zero-rated for carbon dioxide (0), but not for the other gases. Methane: Forecast("eu_default_methane_slip") for LNG, Variable("eu_default_diesel_ice_methane") for every other fuel. Nitrous oxide: Variable("eu_default_methane_ice_nitrous_oxide") for LNG, Variable("eu_default_diesel_ice_nitrous_oxide") for every other fuel. Every methane and nitrous oxide factor is multiplied by Forecast("eu_ets_ghg_phase_in"): these two gases enter the system in steps.
- These numbers come from the library: all DEFAULT, none INVENTED.
Show me the Policy section of the case sheet before you write the file.

BEFORE YOU TELL ME IT WORKS
Run the deck with python -m navigate simulations/user/my_simulation/my_simulation.nav -d ./assumptions, then python docs/notebooks/notebook_5/_report.py on the .nav, and report as the guides say. Then tell me: the well-to-wake emissions in 2026 and 2050 and summed over 2026-2050 (kt CO2e), and the share of alternative fuels (everything but fuel oil and LNG) in the energy of 2050. For comparison, Session 1's deck gives 5,933 kt in 2026, 3,444 kt in 2050, 125,664 kt summed, and 37.5 % alternative fuels in 2050. Say how close you are, and if you are far off, what in your regulation could explain it.
````
<!-- /bank:reg-eu-ets -->

### FuelEU Maritime on a specific trade
<!-- bank:reg-fuel-eu -->
<!-- tested-prompt: 65067e0f8d4d -->
Case: the library's FuelEU Maritime (`assumptions/defaults/Regulation/fuel_eu.inc`),
in words only, written into Session 1's copper trade in place of its own copy; the
result is Session 1's deck, so the run must give its numbers. Without FuelEU the
trade takes up no alternative fuel by 2050: a wrong rebuild shows.

````text
You are helping me add a regulation to a Navigate deck and run it. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md and docs/notebooks/notebook_5/building-a-regulation.md in it and follow them. Where this prompt and the guides disagree, this prompt wins.

THE DECK
Session 1's copper trade: 300 Panamax bulk carriers from San Antonio, Chile, to Rotterdam and back, under the EU ETS and FuelEU Maritime at Rotterdam. Start the case from it with python docs/notebooks/notebook_5/_new_case.py copper, then delete simulations/user/my_simulation/includes/fuel_eu.inc without opening it, and write that file yourself. Change nothing else in the deck. Do not open assumptions/defaults/Regulation/fuel_eu.inc, any file of docs/notebooks/notebook_1/copper_trade/, or the case's eu_ets.inc, levers.inc, no_fueleu_*.inc and eu_rules_whole_voyage_*.inc: they hold the answer.

THE POLICY
FuelEU Maritime. Write it in includes/fuel_eu.inc as one Regulation named fuel_eu.
- What it limits: the greenhouse gas intensity of the energy the ships use, well to wake (production and use of each fuel), in gCO2e per MJ: carbon dioxide, methane and nitrous oxide, in CO2 equivalent with global warming potentials 1, 25 and 298. Methane slip is counted in each fuel's methane factor, not on its own.
- The limit: Forecast("fuel_eu_target_reduction"), the same for every ship; the library's path already gives it in gCO2e per MJ (2 % below the 2020 reference of 91.16 from 2025, 80 % below in 2050).
- Compliance: the ships pool within each year: a ship below the limit sells its surplus to ships above it. No banking or borrowing. The shortfall left over is paid at Variable("fuel_eu_remedial_cost") per tonne of CO2e.
- Where: Rotterdam, the deck's only EU port. A leg (one sailing from one port to the next) between two EU ports counts in full, a leg between an EU port and a port outside the EU counts half, a leg outside the EU not at all; a port stay counts at its own port.
- Whom: every ship.
- Upstream (well to tank) factors, the regulation's defaults: fuel oil Variable("fuel_eu_default_wtt_fossil_fuel_oil"), LNG Variable("fuel_eu_default_wtt_liquefied_natural_gas"), bio-methanol Variable("fuel_eu_default_wtt_methanol_bio"), each as carbon dioxide and replacing all of Navigate's own upstream emissions for that fuel. E-methanol and e-ammonia get no upstream factor: Navigate computes theirs from the production chain in the deck.
- On-board (tank to wake) factors, the library's EU defaults: carbon dioxide Variable("eu_default_diesel_carbon_dioxide") for fuel oil, Variable("eu_default_methane_carbon_dioxide") for LNG, Variable("fuel_eu_default_methanol_ice_carbon_dioxide") for both methanols, 0 for e-ammonia. Methane: Forecast("eu_default_methane_slip") for LNG, Variable("eu_default_diesel_ice_methane") for every other fuel. Nitrous oxide: Variable("eu_default_methane_ice_nitrous_oxide") for LNG, Variable("eu_default_diesel_ice_nitrous_oxide") for every other fuel.
- These numbers come from the library: all DEFAULT, none INVENTED.
Show me the Policy section of the case sheet before you write the file.

BEFORE YOU TELL ME IT WORKS
Run the deck with python -m navigate simulations/user/my_simulation/my_simulation.nav -d ./assumptions, then python docs/notebooks/notebook_5/_report.py on the .nav, and report as the guides say. Then tell me: the well-to-wake emissions in 2026 and 2050 and summed over 2026-2050 (kt CO2e), and the share of alternative fuels (everything but fuel oil and LNG) in the energy of 2050. For comparison, Session 1's deck gives 5,933 kt in 2026, 3,444 kt in 2050, 125,664 kt summed, and 37.5 % alternative fuels in 2050. Say how close you are, and if you are far off, what in your regulation could explain it.
````
<!-- /bank:reg-fuel-eu -->

### The CII on a regional network
<!-- bank:reg-cii -->
<!-- tested-prompt: 74ff2d12c012 -->
Case: example 1's CII (`simulations/examples/example_1/includes/cii.inc`), in words
only, written into the `mainline-feeders` deck in place of its own copy. It has no
penalty, so it moves no emission: the check is each ship's threshold and achieved
CII, `_compare_runs.py --regulation cii` against a fresh run of `example_1.nav`.

````text
You are helping me add a regulation to a Navigate deck and run it. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md and docs/notebooks/notebook_5/building-a-regulation.md in it and follow them. Where this prompt and the guides disagree, this prompt wins.

THE DECK
Example 1: 5 container ships of 15,000 TEU (vessels named mainline_*) from Singapore to Rotterdam, and 50 feeders of 1,500 TEU (feeder_*) on Rotterdam - Hamburg - Aalborg. Start the case from it with python docs/notebooks/notebook_5/_new_case.py mainline-feeders, then delete simulations/user/my_simulation/includes/cii.inc without opening it, and write that file yourself. Change nothing else in the deck. Do not open simulations/examples/ or assumptions/defaults/Regulation/cii.inc: they hold the answer.

THE POLICY
The IMO Carbon Intensity Indicator (CII), tracked only. Write it in includes/cii.inc as one Regulation named cii and its Forecasts.
- What it measures: each ship's carbon dioxide emitted on board (tank to wake, no slip, every fuel) per nominal transport work, in grams of CO2 per tonne of capacity per nautical mile.
- Capacity: 160,000 t for the mainliners, 22,000 t for the feeders.
- Where: the deck's four ports, Singapore, Rotterdam, Hamburg and Aalborg; every leg (one sailing from one port to the next) counts in full.
- Whom: every ship, each on its own, no pooling.
- The required CII: a reference line per size times a yearly reduction factor. Reference lines: 5.66 for the mainliners, 14.93 for the feeders, in g CO2 per t per nm. Reduction factor, from 1 January of each year: 2019 1.00, 2020 0.99, 2021 0.98, 2022 0.97, 2023 0.95, 2024 0.93, 2025 0.91, 2026 0.89, 2027 0.87, 2028 0.85, 2029 0.83, 2030 0.81, then 0.81 to the end. Write the reduction path once and give each size its own copy of it, scaled to its reference line.
- Penalty: none. The regulation only records each ship's CII against its requirement; the owners' choices do not see it.
- CO2 factors for the CII, in t CO2 per t fuel: fuel oil 3.114 (MEPC.308(73)); bio-methanol 0.3 (example 1's reading of the MEPC 80 interim guidance for biofuels). Every other fuel keeps Navigate's own.
- These numbers are example 1's own: GIVEN.
Show me the Policy section of the case sheet before you write the file.

BEFORE YOU TELL ME IT WORKS
Run the deck with python -m navigate simulations/user/my_simulation/my_simulation.nav -d ./assumptions, then python docs/notebooks/notebook_5/_report.py on the .nav, and report as the guides say. Then tell me, from the results file, for each ship design under cii: the required CII (vessel_threshold) in 2026 and 2030, and the achieved CII (vessel_compliance) in 2030 and 2050. For comparison, example 1 gives a required CII of 5.04 in 2026 and 4.58 in 2030 for the mainliners, 13.29 and 12.09 for the feeders; an achieved CII in 2030 of 3.43 (mainline_oil), 2.61 (mainline_methanol), 9.40 (feeder_oil) and 7.86 (feeder_methanol). Say how close you are, and if you are far off, what in your regulation could explain it.
````
<!-- /bank:reg-cii -->

### The IMO Net-Zero Framework as MEPC 85/3/8 proposes it
<!-- bank:reg-mepc-85-3-8 -->
<!-- tested-prompt: 0e83ffd3b37b -->
Case: the policy of `simulations/scenarios/0_includes/mepc_85_3_8.inc`, in words
only, written into Session 2's business-as-usual deck; the result is the bank's
`imo-proposal` deck, so the run must give its numbers. With another proposal's
targets and prices, the same prompt builds the other three files of `0_includes/`.

````text
You are helping me add a regulation to a Navigate deck and run it. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md and docs/notebooks/notebook_5/building-a-regulation.md in it and follow them. Where this prompt and the guides disagree, this prompt wins.

THE DECK
Session 2's business-as-usual deck: the world fleet, split into international and domestic ships, under the EU ETS and FuelEU Maritime only, on Session 2's coarse grid. Start the case from it in simulations/user/my_simulation/ (on Colab: _new_case.py business-as-usual; on my machine, as building-a-deck.md says for the business-as-usual entry, with the coarse grid). Change one line of its .nav only: Include "includes/imo_proposal.inc" right after Load DefaultRegulation.

THE POLICY
The GHG Fuel Intensity requirement of the IMO Net-Zero Framework, as MEPC 85/3/8 (Australia, Canada, South Africa and United Kingdom) proposes it. Write it yourself in includes/imo_proposal.inc, as one Regulation named imo_nzf and its Forecasts. Do not open simulations/scenarios/ or docs/notebooks/notebook_5/imo_proposal/: they hold the answer.
- What it limits: the well-to-wake greenhouse gas intensity of the energy a ship uses, in gCO2e/MJ, counting every emission and every fuel, with methane and N2O slip.
- Whom: the international ships only (the library's fleets whose names end in _international), at the ports port_global and port_europe.
- Targets, in gCO2e/MJ, each from 1 January and held through its year: 2029 87.70, 2030 85.84, 2031 81.73, 2032 77.63, 2033 73.52, 2034 69.42, 2035 65.31, 2036 58.78, 2037 52.25, 2038 45.72, 2039 39.19, 2040 32.66, 2041 29.39, 2042 26.12, 2043 22.86, 2044 19.59, 2045 16.33, 2046 13.06, 2047 9.80, 2048 6.53, 2049 3.27, 2050 0.
- Compliance: ships below their target earn surplus units and sell them, within the same year, to ships above theirs; the shortfall left over is paid as remedial units, USD 380 per tCO2e in 2029 and 2030. The proposal gives no price after 2030: from 2031 it rises 5 % a year, rounded to whole dollars (1,008 in 2050), and this is INVENTED.
- No tiers, banking, borrowing, rewards or multipliers.
- Foresight: owners know the policy from the start of the run. It is in force from 2026, but binds no ship before 2029: until 31 December 2028 the target is 100 gCO2e/MJ and the remedial price 0.
Show me the Policy section of the case sheet before you write the file.

BEFORE YOU TELL ME IT WORKS
Report as the guides say, then tell me, from the results file: the well-to-wake emissions of all the fleets in 2026 and in 2050 (Mt CO2e per year); the share of alternative fuels (everything but fuel oil and LNG) in the energy consumed in 2050; the three biggest fuels in 2050; and for imo_nzf, the target and the intensity the international ships reach in 2030, 2038 and 2050, and the remedial units in 2050. For comparison, the same policy in docs/notebooks/notebook_5/imo_proposal/ on the same grid gives about 1,193 Mt in 2026, 594 Mt in 2050 and 51 % alternative fuels in 2050, with fuel oil, blue ammonia and bio-methanol the three biggest fuels. Say how close you are, and if you are far off, what in your regulation could explain it.
````
<!-- /bank:reg-mepc-85-3-8 -->
