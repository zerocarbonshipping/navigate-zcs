<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Regulation bank

Each entry is a full prompt that describes a policy in words and has an AI
assistant write it as a Navigate regulation, in a deck that already runs. The rules
every regulation shares are in [Building a regulation with an AI
assistant](building-a-regulation.md), which follows [Building a deck with an AI
assistant](building-a-deck.md); the prompts here only describe their policy. The
decks themselves come from the [prompt bank](prompt-bank.md).

A draft, like its guide: kept out of the docs build until both pass their tests.

## Index

| Entry | The policy | Base deck | Reference | Tested on 1.1.0 |
|---|---|---|---|---|
| The IMO Net-Zero Framework as MEPC 85/3/8 proposes it | A fuel intensity limit with pooled surplus units and a remedial price, on international ships | Session 2's business as usual | `docs/notebooks/notebook_5/imo_proposal/`, same results expected | 2026-12-09, Haiku |

## Entries

### The IMO Net-Zero Framework as MEPC 85/3/8 proposes it
<!-- bank:reg-mepc-85-3-8 -->
<!-- tested-prompt: 76e570e4a21b -->
**A rebuild with a reference.** The policy of
`simulations/scenarios/0_includes/mepc_85_3_8.inc`, given in words only, written
into Session 2's business-as-usual deck: the result is the IMO deck of the prompt
bank's "The world fleet under an IMO proposal", so the run must give its numbers.
The same prompt, with another proposal's targets and prices, builds the other
three files of `0_includes/`.

**Tested:** 2026-12-09 on Navigate 1.1.0, built cold on Haiku from Session 2's
business-as-usual deck: only the library's expected warnings, and the reference
deck's results to the digit (1,193 Mt in 2026, 594 Mt in 2050, 51 % alternative
fuels).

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
