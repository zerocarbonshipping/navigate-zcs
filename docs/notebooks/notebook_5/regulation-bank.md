<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Regulation bank

Tested prompts that describe a policy in words, for an AI assistant to write as a
Navigate regulation in a deck that already runs (rules: `building-a-regulation.md`,
after `building-a-deck.md`; decks: `prompt-bank.md`). Test records:
`test-log.md`.

## Index

| Entry | The policy | Base deck | Reference |
|---|---|---|---|
| `reg-mepc-85-3-8` | IMO Net-Zero Framework as MEPC 85/3/8 proposes it: a fuel intensity limit with pooled surplus units and a remedial price, on international ships | Session 2's business as usual | `docs/notebooks/notebook_5/imo_proposal/`, same results expected |

## Entries

### The IMO Net-Zero Framework as MEPC 85/3/8 proposes it
<!-- bank:reg-mepc-85-3-8 -->
<!-- tested-prompt: 76e570e4a21b -->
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
Show me the regulation sheet before you write the file.

BEFORE YOU TELL ME IT WORKS
Report as the guides say, then tell me, from the results file: the well-to-wake emissions of all the fleets in 2026 and in 2050 (Mt CO2e per year); the share of alternative fuels (everything but fuel oil and LNG) in the energy consumed in 2050; the three biggest fuels in 2050; and for imo_nzf, the target and the intensity the international ships reach in 2030, 2038 and 2050, and the remedial units in 2050. For comparison, the same policy in docs/notebooks/notebook_5/imo_proposal/ on the same grid gives about 1,193 Mt in 2026, 594 Mt in 2050 and 51 % alternative fuels in 2050, with fuel oil, blue ammonia and bio-methanol the three biggest fuels. Say how close you are, and if you are far off, what in your regulation could explain it.
````
<!-- /bank:reg-mepc-85-3-8 -->
