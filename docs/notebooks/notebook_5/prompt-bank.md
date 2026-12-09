<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Prompt bank

Each entry is a full prompt for one kind of study, tested by handing it to an AI
assistant with no other instructions and checking the deck it built. Pick the
entry closest to your case, change what differs, and give it to your assistant.
The rules every deck shares are in [Building a deck with an AI
assistant](building-a-deck.md); the prompts here only describe their case.
Every entry models a market segment owned by many companies, in hundreds of
ships or a share of a library class, never one company's fleet or a single ship,
except the three that rebuild examples 1 to 3: they take those decks' few ships
and own numbers as the person's, marked GIVEN.

A deck takes its policy from the list in building-a-deck.md's Deck rules
(*Policy*), or from its prompt when the prompt spells the policy out in full, as
the entries for the Rhine, Norway, the Caribbean and the example rebuilds do. Any
other policy is a second step, after the deck runs: [Building a regulation with an
AI assistant](building-a-regulation.md), whose tested prompts are in the
[regulation bank](regulation-bank.md).

[Session 5](notebook_5.ipynb) teaches the process on one case, Session 1's
copper trade, and shows a regional and a global case as cards. This bank holds
every tested prompt, so that assistants can start from the closest one and the
prompts can be improved as more people build decks. The start-up prompt of
Session 5 reads the index below. The bank itself is not a page of the site.

## Index

One line per prompt, Session 5's included, grouped by family. A new entry adds
its line here, in its family. The families are those of Session 5, and follow the
shape of the deck, not its policy: a specific trade (one route, its named ports
called in a fixed order, two or more), a regional network (several routes, or
trips between a region's ports in no fixed order), and global cases (the world
fleet or a worldwide policy, from the library's modules). Each family's decks are
built the same way, so look first for an entry of the same family. An entry
marked "variant" has no full prompt of its own: take the full prompt of the entry
it names, and change what its list of differences says. Everything the list does
not change comes from that full prompt. A variant of a variant applies both lists,
its model's first.

| Family | Entry | The question it answers | Scale | Ships | Policy | What the case changes | Tested on 1.1.0 |
|---|---|---|---|---|---|---|---|
| Specific trade | Session 1's copper trade: one long trade under EU rules (worked through in Session 5) | Which fuels do owners choose on one long trade under EU policy? | One long trade: Chile to Rotterdam | 300 Panamax bulk carriers | EU ETS and FuelEU on half the voyage | One run: the fuel choice under policy | 2026-12-04, Haiku; chain on Haiku and Sonnet, 2026-12-09 |
| Specific trade | One trade, two ports: what the model does when nothing pushes it (variant) | What does the model do on one trade when nothing pushes it? | One trade: Saudi Arabia to China | 200 Suezmax tankers | None | Nothing: the fuel choice on cost alone | 2026-12-04, Haiku and Sonnet, through the start-up prompt |
| Specific trade | LNG carriers from Qatar to Japan: which fuel wins on cost alone (variant) | Which fuel wins on cost alone on a gas-carrier trade? | One trade: Ras Laffan to Futtsu | 100 gas carriers | None | Nothing: the fuel choice on cost alone | not yet |
| Specific trade | EU short-sea feeders: what EU ETS and FuelEU make the owners do (variant) | How do owners comply with EU ETS and FuelEU, and at what cost? | One trade, both ports in the EU: Rotterdam to Gothenburg | 1,500 TEU feeders | EU ETS and FuelEU on the whole voyage | A policy: with and without it | 2026-12-03, Haiku, through the start-up prompt |
| Specific trade | Green finance: do cheaper loans bring zero-emission ships forward? (variant) | Do cheaper loans bring zero-emission ships forward? | One trade: Tubarão to Rotterdam | Panamax ore carriers | EU ETS and FuelEU on half the voyage, in both runs | Finance: cheaper cost of capital for ammonia and methanol ships | not yet |
| Specific trade | Two fleets, one market: what the owners' efficiency choices are worth (variant) | How much do the owners' efficiency choices matter on the same trade? | One trade of your choice | Two fleets of one class | Your choice | Technology: with and without it | not yet |
| Specific trade | Inland waterways in Germany: what e-fuel price and CO2 price make owners and operators switch | What e-fuel price and CO2 price lead fleet owners and operators to switch fuel? | One river trade in Germany: five ports, Duisburg to Mannheim | 300 Rhine cargo vessels | National CO2 price (a copied EU ETS Regulation) | One deck; the CO2 price and the fuel prices are the user's levers | 2026-12-04, Haiku |
| Specific trade | Coastal shipping in Norway: two ship classes under a national CO2 tax (variant) | What biofuel and e-fuel price and CO2 tax lead fleet owners and operators to switch fuel? | One coastal trade: Bergen to Tromsø | 100 general cargo ships and 50 ferries | National CO2 tax (a copied EU ETS Regulation) | One deck; two classes on one trade; every fuel bought at a set price | not yet |
| Regional network | A mainline and its feeders: two ship sizes on connected routes | How do two ship sizes on connected routes choose fuels when the ports supply them unevenly? | Two connected routes: Singapore to Rotterdam, then Rotterdam, Hamburg and Aalborg | 5 mainline ships of 15,000 TEU and 50 feeders of 1,500 TEU (GIVEN) | CII, EU ETS, FuelEU, a net-zero framework (the deck's own settings) | One run: the fuel choice where ports supply unevenly | 2026-12-04, Haiku |
| Regional network | Island trade in the South Pacific: biodiesel sold at two ports only | Can a regional bulk trade switch to biodiesel when only its main ports supply it? | A region: five ports in the South Pacific, no fixed order | 6 Handysize bulk carriers (GIVEN) | CII (tracked only) and a net-zero framework with the deck's own values | One run: the fuel choice when FAME is sold at two ports only | 2026-12-04, Haiku; chain on Haiku, 2026-12-09 |
| Regional network | Two fleets in the Baltic: what the owners' efficiency choices are worth | How much do the owners' efficiency choices matter on the same trades? | A region: four Baltic ports, two `TRAMP` routes | Two groups of owners, each 2 mid-range (47,000 DWT) and 3 coastal (7,500 DWT) tankers (GIVEN) | CII, net-zero framework, EU ETS, FuelEU (the deck's own) | Technology: eight efficiency measures, fitted by one group only | 2026-12-04, Haiku |
| Regional network | Caribbean shipping under global and EU rules | How are a region's own ships affected by global and EU rules, today and if extended to them? | A region: the Caribbean | 330 regional ships and 40 feeders | Global fuel standard (two tiers), EU ETS, FuelEU | Coverage: the feeders only, then the regional ships too | 2026-12-04, Haiku |
| Global case | The world fleet under an IMO proposal: MEPC 85/3/8 by default, or another proposal from `simulations/scenarios/` | What does the world fleet burn to 2050 under an IMO proposal? | The world | The library's fleets, split international and domestic | EU ETS, FuelEU, the IMO Net-Zero Framework's fuel intensity requirement as proposed | One run, or one proposal against another | 2026-12-09, Haiku; chain on Haiku |
| Global case | Session 2's global case: the world fleet from the library's modules (variant) | What does the world fleet burn to 2050 under a global fuel standard? | The world | The library's whole fleet | EU ETS, FuelEU, global fuel standard | One run: no comparison | 2026-12-04, Haiku, as a full prompt |
| Global case | No or strong global regulation (variant) | What does the world fleet burn under EU rules only, or a strict global standard? | The world | The library's whole fleet | EU ETS and FuelEU; with or without a strict global standard | The policy's strength | not yet |
| Global case | Business as usual: international and domestic fleets (variant) | What do international and domestic ships burn under today's rules? | The world | The library's fleets, split international and domestic | EU ETS and FuelEU | The fleets' split by coverage | not yet |
| Global case | A global study: the cost of waiting (variant) | What does starting a global fuel standard late cost? | The world | The library's whole fleet | Global fuel standard, EU ETS, FuelEU | Timing: the standard on time vs delayed | 2026-12-04, Haiku, through the start-up prompt and rebuilt from its entry |
| Global case | The world fleet, simplified: the global picture at a size you can iterate on (variant) | What does a cut-down world fleet do under EU policy? | The world, two or three classes | Library fleets | EU ETS and FuelEU | One run: no comparison | not yet |

## What "it works" means here

A deck that runs is not yet a deck that answers the question. An entry is marked
as tested only when a cold build passed all of these:

- **It runs**: exit code 0, no errors, and only the warnings
  `building-a-deck.md` lists as coming with the library.
- **Every number is traceable**: it comes from `assumptions/` by name, or it is
  marked INVENTED (or GIVEN) where it appears and listed in the `.nav` header.
- **The first year is plausible**: an oil fleet's well-to-wake intensity is close
  to 92 gCO2e/MJ, and the energy consumed matches the size of the fleet.
- **The answer moves the right way**: where the case compares runs, the one with
  the stronger push away from fossil fuels does not burn more of them.
- **The question is one Navigate can answer**: see the limits below.

Entries tested before Navigate 1.1.0 (December 2026) were rewritten for its
deck language; "not yet" in the index means the rewritten entry has not been
built again.

## What the library does not cover

Cases outside these limits can still be built, but their numbers are INVENTED
and the entry says so up front:

- **Vessels**: only seagoing classes. There is no inland vessel and no
  battery-electric or hydrogen fuel-cell ship.
- **Fuels**: no HVO. Biodiesel (FAME) and e-diesel stand in for drop-in fuels.
  The library makes FAME in Europe only.
- **Policy**: EU ETS, FuelEU Maritime and CII only. National measures are built
  with INVENTED values, a carbon price as a copy of the library's `eu_ets`
  Regulation.
- **Geography**: no distances, port handling costs or fuel transport costs.

## Levers and Horizon studies

Read this only for a Horizon study, when the person has asked for one: it is not
part of the start-up prompt (on Colab, `horizon-rules.md` gives the steps). Three
decks carry a working set: copy the one your deck was copied from, then keep
the levers whose nodes your deck has, drop the others, and rename a regional
lever to your deck's region. A number written as a literal in an `.inc` file
cannot be a lever until it is a Variable.

| Lever set | Levers (multipliers, 1.0 = the deck) | Switches (0 or 1) |
|---|---|---|
| Session 1, `docs/notebooks/notebook_1/copper_trade/` (`copper_trade.unc`, `includes/levers.inc`) | OIL_PRICE, LNG_PRICE, EU_ETS_PRICE, FUELEU_TARGET, FUELEU_PENALTY, CHILE_ELECTRICITY_PRICE, EUROPE_ELECTRICITY_PRICE, BIOMASS_AVAILABILITY, BIOGENIC_CO2_AVAILABILITY, TRADE_GROWTH | EU_RULES_WHOLE_VOYAGE, FREEZE_EFFICIENCY, NO_FUELEU, NO_EU_ETS |
| Session 2, `docs/notebooks/notebook_2/global_case/` (`basecase_*.unc`, `includes/*levers.inc`) | OIL_PRICE, LNG_PRICE, EU_ETS_PRICE, FUELEU_TARGET, FUELEU_PENALTY, GLOBAL_STANDARD_TARGET, GLOBAL_STANDARD_PENALTY, EFUEL_ELECTRICITY_PRICE, BIOMASS_SHARE_FOR_SHIPPING, BIOGENIC_CO2_AVAILABILITY, PLANT_BUILD_LIMIT, TRADE_GROWTH | NO_EU_ETS, NO_FUELEU, NO_GLOBAL_STANDARD, EU_RULES_WORLDWIDE, FREEZE_EFFICIENCY; GRID (`coarse` or `yearly`) |
| IMO proposal, `docs/notebooks/notebook_5/imo_proposal/` (`imo_proposal.unc`, `includes/*levers.inc`) | Session 2's; GLOBAL_STANDARD_TARGET and GLOBAL_STANDARD_PENALTY scale the proposal's `imo_nzf_threshold` and `imo_nzf_remedial_cost`, which every proposal in `simulations/scenarios/0_includes/` names alike | Session 2's; NO_GLOBAL_STANDARD takes every ship out of `imo_nzf` |

Tested on 1.1.0 (2026-12-04, Haiku, local install) on the crude oil case of
Session 5 (no policy, plants in the library's `middle_east`), copied from
Session 1: it kept OIL_PRICE, LNG_PRICE, an ELECTRICITY_PRICE for `middle_east`,
BIOGENIC_CO2_AVAILABILITY and TRADE_GROWTH, and FREEZE_EFFICIENCY; it dropped the
EU levers and switches and Session 1's two regional ones. The `.unc` with every
lever at 1.0 gave the deck's results exactly, and a 3-sample Horizon study ran.

A Horizon study runs Navigate once per sample: about half a minute per run for
a specific trade, about two minutes for Session 2's world fleet on its coarse
grid. On Colab, the world fleet's study takes 5 samples.

## Adding a case

The bank grows from the cases people build and test. Anyone can propose a case or
a lesson with a pull request into `dev`, tested as Session 5's *Improve the guide
and the prompt bank* says: a new conversation, the prompt alone, a clean deck at
the first attempt, and the assistant, model and Navigate version in the entry's
Tested line. When a deck
runs, the assistant ends its report with a **prompt bank entry** (building-a-deck.md
says what goes in it): the index line, the model it took, the case sheet written
as the differences from that model, the test result, and its notes for
building-a-deck.md.

The maintainers then:

- add it as a variant of its model, or as a full entry when it needs a structure
  or a fix that no entry has;
- fold its notes into building-a-deck.md, and test the chain again;
- promote a variant that several people build to a full entry.

## Entries

### Session 1's copper trade: one long trade under EU rules
<!-- bank:copper -->
<!-- tested-prompt: 2d74967205d5 -->
**The study.** 300 Panamax bulk carriers (about 80,000 DWT) carry copper
concentrate from San Antonio, Chile, to Rotterdam via the Panama Canal, 2026 to
2050. They can switch to LNG, methanol or ammonia ships, and fit efficiency
measures; e-fuels are made in Chile or in Europe; EU ETS and FuelEU Maritime cover
half of the voyage. It is the case of Session 1, which Session 5 works through
step by step, and the template of the specific-trade family.

**Tested:** 2026-12-03 on Navigate 1.1.0, built cold on Haiku: no warning, and the
same results as Session 1's deck to the digit (it copied the deck's includes, as
the prompt allows). Through Session 5's start-up prompt from a different case
(150 Supramax bulk carriers, Santos to Qingdao, under the global fuel standard),
Haiku took this entry as its model, wrote a full prompt, and a fresh Haiku built
and ran two decks with no error and an explanation notebook that executed
cleanly. 2026-12-09, through the start-up prompt with the policy step split off,
two cases took this entry as their model, and a fresh assistant rebuilt each from
its full prompt to the same numbers (PASS): chemical tankers from Houston to
Antwerp under EU rules at Antwerp (Haiku), and Capesize bulk carriers from Brazil
to China with a levy of the person's own (Sonnet), which the case sheet left for
the second step, building the deck without it and adding no policy.

````text
You are helping me build and run a simulation deck for Navigate, the shipping decarbonisation model. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md in it and follow it. docs/notebooks/notebook_1/copper_trade/ is this case, already built: take its structure, and the numbers this prompt gives. Where this prompt and the guide disagree, this prompt wins.

THE DECK
A new folder, simulations/user/my_simulation/, with my_simulation.nav and one .inc file per topic in includes/.

THE CASE
Panamax bulk carriers (~80,000 DWT) carrying copper concentrate from San Antonio, Chile, to Rotterdam via the Panama Canal, 2026 to 2050, yearly steps. The fleet starts on fuel oil. The owners can order or convert to LNG, methanol or ammonia ships and fit efficiency measures; fuel producers decide where to build plants.

1. Fleet: the library's bulk_carrier_80k_dwt fleet, with 300 ships in 2026 (INVENTED: about 8 % of the world Panamax fleet), no orderbook, and TechnologyCostOfCapital = Variable("cost_of_capital_vessel").
2. Route: a LINER from san_antonio to rotterdam and back, laden out (1.0) and in ballast home (0.0), 7,600 nm each way (INVENTED); speed and days in port from the class's operational profile.
3. Ports: fuel oil and LNG at the library's global prices and upstream emissions; every fuel can be bunkered at both ports. Handling cost, USD per t (INVENTED): fuel oil 8, LNG 15, methanol (both kinds) 18, ammonia 25.
4. Fuel production: e-methanol and e-ammonia by alkaline electrolysis on renewable power, one plant of each in "americas" (Chile) and in "europe"; bio-methanol by gasification, in europe only, on grid power. Import Region "americas"; declare "europe" with its electricity and grid lines only.
5. Producers: one owns the four e-fuel plants, one the bio-methanol plant; each may build up to Forecast("epc_global_capacity_mid") x Forecast("epc_global_share_shipping") a year. Feedstock ceilings = the library's availability x its shipping share x a trade share (INVENTED): biogenic CO2 0.003, on a pool held flat at its 2026 value (declare Forecast "carbon_dioxide_biogenic_availability_flat", 91.55e6 t a year, INVENTED); gasifiable biomass 0.01.
6. Fuel delivery (INVENTED): a Transport "fuel_shipping" at 0.02 USD per t per nm; from americas, 1,250 nm to san_antonio and 7,600 nm to rotterdam; from europe, 540 nm to rotterdam and 7,600 nm to san_antonio.
7. Regulation: EU ETS and FuelEU Maritime written from the library's eu_ets.inc and fuel_eu.inc, with only this deck's five fuels and Jurisdiction = Port("rotterdam"). Under FuelEU, set no WTT for e-methanol or e-ammonia: Navigate computes it from their production chain.

BEFORE YOU TELL ME IT WORKS
Report as the guide says, then tell me, from the results file: the fleet's well-to-wake emissions in 2026 and in 2050 (kt CO2e per year), and summed over 2026-2050; the share of alternative fuels (everything but fuel oil and LNG) in the energy consumed in 2050; the three biggest fuels in 2050. For comparison, Session 1's deck gives 5,933 kt in 2026, 3,444 kt in 2050, about 125,700 kt in total and 37.5 % alternative fuels in 2050, with fuel oil, LNG and e-ammonia the three biggest fuels. Say how close you are, and if you are far off, what in your deck could explain it.
````
<!-- /bank:copper -->

### One trade, two ports: what the model does when nothing pushes it
<!-- bank:gulf-china -->

**Variant of "Session 1's copper trade" above.** 200 Suezmax crude tankers (about 127,000
DWT), about a tenth of the world fleet of that class and owned by many
companies, on one named route, from Ras Tanura in Saudi Arabia to Ningbo in
China, sailing laden out and in ballast home. They start on fuel oil. LNG and
fuel oil are bought on the world market, while e-ammonia and e-methanol can be
made in the Middle East on dedicated solar and wind power. No regulation applies
at all, so every fuel choice is made on cost alone: the case shows what the
model does when nothing pushes it.

**Build it from the full prompt of "Session 1's copper trade", with these differences:**
- Folder `simulations/user/gulf_asia_tanker/`, one deck.
- Fleet: the library's `tanker_127k_dwt` fleet, 200 ships (INVENTED: about 9 % of
  the library's 2,255), all on fuel oil at the start.
- Route: Ras Tanura to Ningbo, laden out and in ballast home, with the class's
  own values from `operational_profile_tanker_127k_dwt.inc`.
- Fuels: fuel oil and LNG as global commodities; e-ammonia and e-methanol made in
  the Middle East (the library's `middle_east` region).
- No regulation.
- Report the fuel mix in the first year and the last, and whether anything
  switched.

**Tested:** before 1.1.0, through Session 5's start-up prompt (2026-10-26). Not
yet built on 1.1.0.
<!-- /bank:gulf-china -->

### LNG carriers from Qatar to Japan: which fuel wins on cost alone
<!-- bank:qatar-lng -->

**Variant of "Session 1's copper trade" above**, the gas-carrier counterpart of
"One trade, two ports": its fleet already burns LNG at the start. LNG carriers from Ras Laffan to Futtsu (Tokyo
Bay), 2026 to 2050, owned by many companies, with no regulation: every fuel
choice is made on cost alone, with fuels made in the Middle East. The question
is which fuel wins by 2050.

**Build it from the full prompt of "Session 1's copper trade", with these differences:**
- Folder `simulations/user/gulf_japan_lng/`, one deck.
- Fleet: the library's `gas_carrier_100k_cbm` fleet as it is (do not resize it
  to a 174,000 m3 carrier), 100 ships (INVENTED: about 4 % of the library's
  2,553), with the library's InitialSplit and age profile (about two thirds LNG,
  one third oil), no orderbook. The class has no `set_conversion_cost` lines: say so.
- Route: Ras Laffan to Futtsu via the Strait of Malacca, 6,500 nm each way
  (INVENTED), 16.6 kn both ways, 1.0 full out and empty home,
  (1 - 0.684) x 365 / 30 = 3.8 days per call (from the operational profile).
- Fuels: fuel oil and LNG as global commodities; bio-methane, e-methane, blue
  ammonia, e-ammonia and e-methanol from the library's `middle_east` plants,
  with Source "grid" for bio and blue, "renewable" for electro, and the
  `cost_of_capital_plant_*_middle_east` forecasts.
- No regulation. No DefaultConverterAvailable: every design is orderable from
  year one.
- Fuel delivery: 200 nm from the plants to ras_laffan and 6,500 nm to futtsu,
  0.02 USD per ton per nm (INVENTED). Feedstock: 0.006 of the shipping share of
  biogenic CO2 and biogas (INVENTED).
- Give each unburnt fuel's 2050 cost per GJ (`plant.investment_cost` divided by
  its lower heating value) next to the bunker price of LNG.

**Limits.** The library's gas carrier is a 100,000 m3 ship, not a 174,000 m3 LNG
carrier, and Navigate has no boil-off gas: the ships buy LNG at the port like any
fuel.

**Tested:** before 1.1.0 (2026-10-26): nothing switched; the cheapest
alternative, blue ammonia, cost about 2.6 times LNG in 2050. Not yet built on
1.1.0.
<!-- /bank:qatar-lng -->

### EU short-sea feeders: what EU ETS and FuelEU make the owners do
<!-- bank:eu-feeders -->

**Variant of "Session 1's copper trade" above.** Container feeder ships between Rotterdam
and Gothenburg, 2026 to 2050, run twice: without policy, and under EU ETS and
FuelEU Maritime at their library settings. Both ports are in the EU, so both
instruments cover the whole voyage. The question is how the owners comply (which
fuels, which ships) and what compliance costs them.

**Build it from the full prompt of "Session 1's copper trade", with these differences:**
- Folder `simulations/user/eu_feeder/`, two decks that differ in one Include
  line: `no_policy.nav`, and `eu_policy.nav` with `includes/eu_policy.inc`.
- Fleet: the library's `container_1500_teu` fleet, with its own split of
  designs, age profile and conversion costs; 80 ships (INVENTED); no orderbook.
- Route: Rotterdam to Gothenburg, 520 nm each way (INVENTED), speed and time in
  port from the class's operational profile.
- Fuels: fuel oil and LNG at their library prices; FAME, bio-methanol, e-methanol
  and e-ammonia, all made in Europe.
- Policy: `eu_policy.inc` imports the library's `eu_ets` and `fuel_eu` with the
  two ports as their Jurisdiction. Do not load DefaultRegulation: it also brings
  CII.
- Fuel delivery: 300 nm from the European plants to each port, 0.03 USD per ton
  per nm (INVENTED). Feedstock: 0.001 of the shipping share of used cooking oil,
  biomass and biogenic CO2 (INVENTED).
- Report, side by side: the energy by fuel in 2026, 2030, 2040 and 2050; WTW in
  2026 and 2050 and summed; the ships of each design in 2050 and the conversions;
  each regulation's cost in 2030 and 2050. Say how the owners comply: other
  fuel, new or converted ships, or mostly paying.

**Limits.** FuelEU pooling between companies and the ETS's free allowances are
not in Navigate.

**Tested:** before 1.1.0 (2026-10-19): the owners mostly paid until the
mid-2030s, then complied through new methanol and ammonia ships. Not yet built
on 1.1.0.
<!-- /bank:eu-feeders -->

### Green finance: do cheaper loans bring zero-emission ships forward?
<!-- bank:green-finance -->

**Variant of "Session 1's copper trade" above.** Panamax bulk carriers carrying iron ore from Tubarão (Brazil) to
Rotterdam, 2026 to 2050, under EU ETS and FuelEU Maritime as the library sets
them. The voyage leaves the EU, so both cover half of it. Two runs: the library's
cost of capital, and a green-finance case where ammonia and methanol ships borrow
two percentage points cheaper. The question is whether cheaper finance alone
changes when, and how many, such ships are ordered.

**Build it from the full prompt of "Session 1's copper trade", with these differences:**
- Folder `simulations/user/green_finance/`, two decks that differ in one
  Include line only: `reference.nav`, and `green_finance.nav` with
  `includes/green_finance.inc`.
- Trade: Tubarão (Brazil) to Rotterdam, iron ore, laden out and in ballast back,
  5,000 nm each way (INVENTED). Fleet: 150 ships (INVENTED) of the same 80,000 DWT
  class, no orderbook.
- Fuels: fuel oil and LNG at their library prices; e-ammonia and e-methanol
  made in the Americas only (no European plants, no bio-methanol). Fuel
  delivery: 500 nm from the plants to tubarao and 5,000 nm to rotterdam,
  0.02 USD per ton per nm; no port handling costs (INVENTED). Feedstock: 0.002 of
  the library's shipping share of biogenic CO2, on the library's own growing pool
  (INVENTED).
- Policy, in both decks: the library's EU ETS and FuelEU (Import Regulation
  "eu_ets" and "fuel_eu"), with rotterdam as their only port. Do not load
  DefaultRegulation: it also brings CII.
- `green_finance.inc` sets the CostOfCapital of the ammonia and methanol ships to
  their library value minus 0.02 (INVENTED: two percentage points), as an
  expression of the library's Variable and a placeholder Variable.
  TechnologyCostOfCapital stays the library's `cost_of_capital_vessel`, or the
  discount reaches the efficiency technology too.
- Report, side by side: the newbuilds of each design per year and the ships of
  each design in 2035 and 2050; the share of energy by fuel in 2026, 2035 and
  2050; the well-to-wake emissions summed over 2026-2050; the investment freight
  rate of each design in 2030 and 2045. Say plainly what the cheaper finance
  changed, and whether the new ships burn the fuel they were built for.

**Limits.** Navigate prices finance through the cost of capital only: no
guarantees, grants or loan terms.

**Tested:** before 1.1.0 (2026-10-19 and 2026-10-26): cheaper loans added a few
ammonia and methanol ships by 2050 but brought nothing forward; without a policy
they burnt pilot oil. Not yet built on 1.1.0.
<!-- /bank:green-finance -->

### Two fleets, one market: what the owners' efficiency choices are worth
<!-- bank:two-fleets -->

**Variant of "Session 1's copper trade" above.** No specific geography: one route that you choose, sailed by two fleets of the same vessel class in the same market, with the same costs, the same fuels and the same regulation. Fleet A's owners fit no energy-efficiency measure. Fleet B's owners fit the technologies the library offers for that class (hull coatings, propeller devices, rotor sails, air lubrication and so on). Whatever separates the two fleets by 2050 (fuel mix, emissions, freight rate, fuel and compliance bill) comes from that one difference.

**Build it from the full prompt of "Session 1's copper trade", with these differences:**
- Folder `simulations/user/<your folder name>/`, one deck. The route, the vessel
  class, the fuels that compete and the regulation (EU ETS and FuelEU, or none)
  are the user's choice; the fleet size is [N] ships per fleet (INVENTED: each
  stands for many owners, so hundreds of ships).
- Two Fleet nodes of the same class sharing one Route, with the same costs,
  fuels and regulation. Follow `simulations/examples/example_3/`'s pattern of
  one "regular" and one "efficient" fleet, for this one class.
- Fleet A's owners fit nothing at all, as example_3's regular fleet does. Fleet B
  fits the technologies the library offers for the class.
- Report, instead of the template's comparison: what separates the two fleets by
  2050 (fuel mix, emissions, freight rate), how much fuel and compliance cost the
  efficient fleet saved, and what its measures cost (`fleet.technology_expenses`).

**Tested:** before 1.1.0: ran first time as a full prompt; the criteria above were
not checked. Not yet built on 1.1.0.
<!-- /bank:two-fleets -->

### Inland waterways in Germany: what e-fuel price and CO2 price make owners and operators switch
<!-- bank:rhine -->
<!-- tested-prompt: 49a209b85e3a -->
**The study.** Dry-cargo motor vessels on the Rhine between Duisburg and
Mannheim, 2026 to 2050, in one deck with a CO2 price on the fossil fuel they
burn, standing for Germany's national CO2 price; setting the price to 0 gives
the case without policy. The price is a copy of the library's EU ETS regulation
moved to the German ports, so only its price path is invented. Every fuel is
bought at the bunker ports at a set price, like fuel oil; the prices and upstream
emissions of FAME, e-diesel and e-methanol are taken from a source outside
Navigate. The question is what e-fuel price and CO2 price lead fleet owners and
operators to switch fuel: to e-diesel or biodiesel in the ships they have, or to
new engines.

**What comes from the library.** The engines, tanks and fuel options of the
library's general cargo ships, and the fuels and their prices.

**What is INVENTED.** The library has no inland vessel, so the ship is a library
general cargo ship resized for the Rhine: its capacity, power, propulsion curve,
price and lifetime are placeholders. The route, fleet size, handling costs at the
ports and the CO2 price path are invented too. The FAME and e-fuel prices and
upstream emissions are placeholders for your own source; their defaults are what
the library's own plants would cost and emit in this deck (computed before 1.1.0).
Replace the placeholders with sourced data before quoting any result.

**Limits.** Navigate has no river current, locks or low-water periods, and no
battery-electric ship, which is one of the options German inland operators are
actually weighing.

**Tested:** before 1.1.0 (2026-10-16 to 2026-11-04), cold on Sonnet and Haiku:
at 65 to 150 USD/t the owners paid the price rather than switch fuel; e-diesel
took over below about 18 USD/GJ in 2030 and 23 USD/GJ in 2050. 2026-12-03 on
1.1.0, built cold on Haiku: no warning; 607 kt CO2e in 2026 and 629 kt in 2050,
as before; e-diesel still breaks even at about 18 and 23 USD/GJ.

````text
You are helping me build and run a simulation deck for Navigate, the shipping decarbonisation model. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md in it and follow it. This prompt gives the case.

THE DECK
A new folder, simulations/user/rhine_inland/, holding one deck, rhine.nav, with Germany's CO2 price in includes/co2_price.inc. Keep the price path in one Forecast, so that setting it to 0 gives the case without policy.

THE CASE
Inland dry-cargo shipping on the Rhine within Germany, 2026 to 2050, yearly steps.
- Fleet: large Rhine motor cargo vessels, all on fuel oil at the start. The owners can keep their ships, burn a drop-in fuel in them, or order ships with LNG or methanol engines. No ammonia ships, and no conversions.
- Trade: one LINER route with five ports in this order, duisburg, cologne, koblenz, mainz and mannheim, then straight back to duisburg. The ships load at Duisburg, discharge part of the cargo at each call upstream, and return in ballast.
- Fuels: every fuel is bought at the bunker ports at a set price, and none is made in the deck, so it has no region, plant or producer: fuel oil and LNG at their library prices; biodiesel (FAME) and e-diesel, which burn in the oil engines, and e-methanol, at the placeholder prices below. Set LiquidMarket = TRUE on FAME, e-diesel and e-methanol, and give each a set_fuel_price and set_fuel_wtt at the ports. Restate DefaultCalibration's Port and Fleet blocks (the guide says why).
- Policy: EU ETS and FuelEU do not cover inland waterways, so do not load DefaultRegulation. Copy Regulation "eu_ets" to "co2_price_germany", with its Jurisdiction set to the five ports and its RemedialCost set to the CO2 price below; keep the rest of it.

HOW TO BUILD THE SHIPS
Copy Vessel the library's general_cargo_ice_oil, _ice_methane and _ice_methanol, and resize them with the placeholders below: PropulsionLoad becomes a Curve of the power at speed, and each copied vessel names its own copies of its Converters, with the new PowerCapacity. Keep the library's tanks, fuel options and machinery costs, and say in the .nav header that the fuel-system and tank costs are a seagoing ship's. AllowSpeedManagement = FALSE: on a river the waterway sets the speed.

NUMBERS
These are placeholders, INVENTED for this case: mark each one where it appears, list them in the .nav header, and keep them in includes/placeholders.inc as Variables, Curves and Forecasts, so a user can replace them in one place (route distances are plain numbers: list them there as comments).
- Fleet: 300 ships in 2026, aged evenly from 0 to 39 years
- Ship: 3,000 t capacity, 40-year lifetime, 6 M USD newbuild price for the hull, 1.5 MW propulsion power
- Propulsion power at speed, MW: 4 kn 0.25, 6 kn 0.6, 8 kn 1.1, 9 kn 1.45
- Auxiliary power: 0.1 MW at sea and 0.05 MW in port, with 0.2 MW generators
- Route: duisburg to cologne 50 nm, cologne to koblenz 52, koblenz to mainz 51, mainz to mannheim 40, mannheim back to duisburg 193; 7 kn upstream, 8 kn back; one day in port per call
- Load: 1.0, 0.75, 0.5 and 0.25 full on the four legs upstream, 0 on the way back
- Bunkering: fuel oil at every port; LNG, FAME, e-diesel and e-methanol at duisburg and mannheim only
- Handling at the ports, USD per t of fuel: fuel oil, FAME and e-diesel 10, LNG 40, e-methanol 15
- CO2 price: 65 USD per t CO2 in 2026, rising linearly to 150 USD in 2050
- FAME price at the bunker ports, USD per t: 1,669 in 2026, 1,667 in 2030, 1,663 in 2040, 1,659 in 2050; upstream, per t of fuel: -2.086, -2.103, -2.130 and -2.139 t CO2 in the same years, and 0.0016 t methane (with the biogenic credit: not net zero, as its tailpipe CO2 is 2.84 t)
- E-fuel prices at the bunker ports, USD per t: e-diesel 4,390 in 2026, 4,023 in 2030, 3,369 in 2040, 3,019 in 2050; e-methanol 1,680, 1,512, 1,260 and 1,132; upstream CO2, t per t: -3.206 for e-diesel and -1.38 for e-methanol (net zero)

BEFORE YOU TELL ME IT WORKS
Report as the guide says, then give me: the share of energy by fuel in 2026, 2035 and 2050; the fleet's well-to-wake emissions in 2026 and 2050, and summed over 2026-2050; the ships of each kind in 2050, and what the CO2 price cost the owners. Say plainly whether the owners switched fuel. Then answer the case's question from the bunker prices, handling included: roughly what e-fuel price, in USD per GJ, makes them switch at the deck's CO2 price in 2030 and in 2050, and roughly what CO2 price makes them switch at the deck's FAME and e-fuel prices. Remind me which inputs are placeholders.
````
<!-- /bank:rhine -->

### Coastal shipping in Norway: two ship classes under a national CO2 tax
<!-- bank:norway -->

**Variant of "Inland waterways in Germany" above**, with seagoing library
classes instead of a resized vessel, and two classes on one trade. Coastal cargo
ships and ferries between Bergen and Tromsø, 2026 to 2050, owned by many
companies, in one deck with Norway's CO2 tax on domestic shipping; setting the
tax to 0 gives the case without policy. As in the model, every fuel is bought
at the ports at a set price. The question is what biofuel and e-fuel price and
CO2 tax lead fleet owners and operators to switch fuel: to biofuels in the
ships they have, or to new ships.

**Build it from the full prompt of "Inland waterways in Germany", with these differences:**
- Folder `simulations/user/norway_coastal/`, one deck, `norway.nav`, with the
  tax in `includes/co2_tax.inc` and its price path in one Forecast.
- Fleets: the library's `general_cargo` and `ferry` fleets, 100 general cargo
  ships and 50 ferries (INVENTED), each with its library split of designs, age
  profile and TradeGrowth, no orderbook. Leave out the general cargo ammonia
  design. Neither class has `set_conversion_cost` lines, so no ship can be
  converted: say so rather than invent costs. Keep AllowSpeedManagement as the
  library sets it.
- Route: one LINER between bergen and tromso, 650 nm each way (INVENTED), cargo
  both ways, with one Route node per class: ferries at 14 kn, 0.75 full,
  0.5 x 365 / 50 = 3.65 days per call; general cargo at 11.2 kn, 0.5 full,
  0.452 x 365 / 20 = 8.25 days per call (from each operational profile).
- Fuels: every fuel bought at the ports at a set price: fuel oil and LNG at their
  library prices; FAME, bio-methane (it burns in the LNG engines), bio-methanol
  and e-methanol at the placeholder prices below. Both ports sell every fuel.
- Policy: `co2_tax.inc` copies the library's `eu_ets` to `co2_tax_norway`, with
  the two ports as Jurisdiction and the tax as RemedialCost: 100 USD/t CO2 in
  2026, rising linearly to 200 in 2030, then flat (INVENTED).
- Handling at the ports, USD per t of fuel (INVENTED): fuel oil and FAME 10,
  LNG and bio-methane 40, bio-methanol and e-methanol 15.
- Placeholders for the user's own source: what the library's own plants in
  Europe would cost and emit, delivered to the port, USD per t, linear between
  2026, 2030, 2040 and 2050. FAME and e-methanol: the model's prices and upstream
  emissions. Bio-methane: 1,480, 1,455, 1,400 and 1,349; upstream CO2 -2.617,
  -2.725, -2.902 and -3.013 t per t, and methane 0.0095, 0.0022, -0.0038 and
  -0.0069 t per t. Bio-methanol: 890, 870, 811 and 759; upstream CO2 -1.241,
  -1.273, -1.321 and -1.348 t per t.
- Report each fleet and both together; say whether new methanol ships burn
  methanol or their pilot oil.

**Limits.** The ships and their operating patterns are the library's world
averages for the class, not Norwegian coastal vessels. The library has no
battery-electric ships, which much of Norway's ferry fleet is moving to.

**Tested:** before 1.1.0 (2026-11-04, Haiku): at 200 USD/t the owners ordered LNG
and methanol ships and took up no biofuel. Not yet built on 1.1.0.
<!-- /bank:norway -->

### A mainline and its feeders: two ship sizes on connected routes
<!-- bank:mainline-feeders -->
<!-- tested-prompt: a5d2037227c6 -->
**The study.** The deck `simulations/examples/example_1`, rebuilt from a prompt:
5 container ships of 15,000 TEU on a Singapore - Rotterdam mainline, and 50
feeders of 1,500 TEU on a Rotterdam - Hamburg - Aalborg loop, 2026 to 2050,
under CII, EU ETS, FuelEU Maritime and a net-zero framework. Both fleets can
burn fuel oil or bio-methanol, made in Europe; Aalborg sells no bio-methanol. The
question is how two ship sizes on connected routes choose fuels when the ports
supply them unevenly.

**What is GIVEN.** Everything the library does not hold is the example deck's
own: the fleet sizes and ages, the routes, the handling costs,
the plant capacity, the producer's feedstock ceiling, the conversion costs, the
regulations' settings and the net-zero framework's targets and price. The build
uses them as the person's numbers; none is a source.

**Limits.** A few ships per fleet, not a market segment: Navigate decides in
fractions of ships.

**Tested:** 2026-12-03 on Navigate 1.1.0, built cold on Haiku: no warning, and
the same results as example_1 in every series (1.27 Mt CO2e in 2026, 0.92 in
2035, 0.33 in 2050, when bio-methanol is three quarters of the energy). A first
version let the builder follow the guide where example_1 departs from it (fuel
delivery, the plant's cost of capital); the prompt now keeps the example's
choices and lists them.

````text
You are helping me build and run a simulation deck for Navigate, the shipping decarbonisation model. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md in it and follow it. This prompt gives the case.

This case rebuilds simulations/examples/example_1: copy that folder, as the guide's first deck rule says, and take every number in it that does not come from the library as mine, marked GIVEN. Reproduce it exactly: where it departs from the guide (a missing fuel delivery or cost of capital, its own calibration), keep the example's choice and list it in the .nav header. The fleets are a few ships on purpose.

THE DECK
A new folder, simulations/user/mainline_feeders/, with mainline_feeders.nav and its includes/.

THE CASE
A container network, 2026 to 2050, yearly steps: 5 mainline ships of 15,000 TEU from Singapore to Rotterdam, and 50 feeders of 1,500 TEU from Rotterdam to Hamburg and Aalborg. Fuels: fuel oil and bio-methanol, made in Europe; Aalborg sells no bio-methanol. Policy: CII, EU ETS, FuelEU Maritime and a net-zero framework, each written in full as the example does.

BEFORE YOU TELL ME IT WORKS
Report as the guide says, then give, from the results file: the well-to-wake emissions in 2026, 2035 and 2050; the energy by fuel in those three years; whether bio-methanol is bunkered, and by which fleet. Run example_1 too, compare, and list every place where your deck differs from it.
````
<!-- /bank:mainline-feeders -->

### Island trade in the South Pacific: biodiesel sold at two ports only
<!-- bank:south-pacific -->
<!-- tested-prompt: 8104c2b91d57 -->
**The study.** A regional bulk trade between Australia, New Zealand, Fiji, Samoa
and Tonga, 2026 to 2050, yearly steps, in one run. Six Handysize bulk carriers
call at the five ports in no fixed order. They can burn biodiesel (FAME) in their
oil engines, but FAME is made in Europe and sold only in Australia and New
Zealand. The question is whether the trade switches to FAME under a net-zero
framework when only its main ports supply it. The prompt rebuilds
`simulations/examples/example_2`.

**What is GIVEN.** Every number the library does not hold is the deck's own: the
fleet of six ships and its ages, the route, the handling costs, the FAME
feedstock ceiling, and the CII and net-zero framework values.
They are not sourced: compare runs of this deck with each other, not with the
region's real totals.

**Limits.** Six ships are a few ships, not a market segment: Navigate decides in
fractions of ships.

**Tested:** 2026-12-03 on Navigate 1.1.0, built cold on Haiku: the same results
as example_2 (63.4 kt CO2e in 2026, 72.3 in 2035, 118.0 in 2050, fuel oil only).
The builder added a fuel delivery and a plant cost of capital that example_2 does
not have; they change nothing here, as no FAME is made, and the prompt now says
to keep the example's choices. Built cold again with that wording, on Haiku: the
same results as example_2, with its departures listed in the header. 2026-12-09,
through Session 5's start-up prompt from a different case (300 ro-pax ferries
between five Indonesian islands, no policy), Haiku took this entry as its model,
wrote a full prompt, and a fresh Haiku rebuilt the deck from it to the same
numbers (PASS).

````text
You are helping me build and run a simulation deck for Navigate, the shipping decarbonisation model. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md in it and follow it. This prompt gives the case.

This case rebuilds simulations/examples/example_2: copy that folder, as the guide's first deck rule says, and take every number in it that does not come from the library as mine, marked GIVEN. Reproduce it exactly: where it departs from the guide (a missing fuel delivery or cost of capital, its own calibration), keep the example's choice and list it in the .nav header. The fleet is six ships on purpose.

THE DECK
A new folder, simulations/user/south_pacific/, with south_pacific.nav and its includes/.

THE CASE
A regional bulk trade in the South Pacific, 2026 to 2050, yearly steps: six Handysize bulk carriers on a TRAMP route between australia, new_zealand, fiji, samoa and tonga. The ships burn fuel oil or FAME in the same engine; FAME is made in Europe and sold at australia and new_zealand only. Policy: CII (tracked only) and a net-zero framework, as the example writes them.

BEFORE YOU TELL ME IT WORKS
Report as the guide says, then give, from the results file, for 2026, 2035 and 2050: the well-to-wake emissions (kt CO2e) and the energy by fuel (PJ). Say plainly whether any FAME is bunkered. Run example_2 too and compare.
````
<!-- /bank:south-pacific -->

### Two fleets in the Baltic: what the owners' efficiency choices are worth
<!-- bank:baltic-tankers -->
<!-- tested-prompt: 464eb67c7a0c -->
**The study.** Product tankers in the Baltic, 2026 to 2050, owned by two groups
of owners with the same ships on the same trades: mid-range tankers (47,000 DWT)
and coastal tankers (7,500 DWT) between Helsinki, Stockholm, Tallinn and Gdansk.
The ships burn fuel oil or e-ammonia made in Europe, which only Helsinki and
Stockholm sell. One group fits eight efficiency measures, the other none; both are
under CII, a net-zero framework, the EU ETS and FuelEU. The question is how much
the efficiency measures change their fuel and their emissions. This prompt
rebuilds `simulations/examples/example_3`. The "Two fleets, one market" variant
of the copper trade asks the same question on one trade of your choice, with
library numbers.

**What is GIVEN.** Everything the library does not hold is example_3's own: the
fleet sizes and ages, the routes, the ports' fuels and handling costs, the plant
capacity, the CII and net-zero framework targets, and the
decision sensitivities. They exist nowhere in the library: treat any result as
the example's, not the Baltic's.

**Limits.** A few ships per group, so the results come in fractions of ships.

**Tested:** 2026-12-03 on Navigate 1.1.0, built cold on Haiku: no warning, and
the same results as example_3 (143.7 kt CO2e in 2026, 114.8 in 2050, e-ammonia 73 %
of the energy in 2050; the efficient group 43 kt against 72 kt for the regular one).

````text
You are helping me build and run a simulation deck for Navigate, the shipping decarbonisation model. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md in it and follow it. This prompt gives the case.

This case rebuilds simulations/examples/example_3: copy that folder, as the guide's first deck rule says, and take every number in it that does not come from the library as mine, marked GIVEN. Reproduce it exactly: where it departs from the guide (a missing fuel delivery or cost of capital, its own calibration), keep the example's choice and list it in the .nav header. The fleets are a few ships on purpose.

THE DECK
A new folder, simulations/user/baltic_tankers/, with baltic_tankers.nav and its includes/.

THE CASE
Product tankers in the Baltic, 2026 to 2050, yearly steps. Two groups of owners run the same mid-range (47,000 DWT) and coastal (7,500 DWT) tankers on the same trades: one group fits eight efficiency measures, the other none. Fuels: fuel oil, and e-ammonia made in Europe and sold at Helsinki and Stockholm only. Policy: CII, a net-zero framework, EU ETS and FuelEU, as the example writes them.

BEFORE YOU TELL ME IT WORKS
Report as the guide says, then give, from the results file, for each group and both together: the well-to-wake emissions in 2026, 2035 and 2050, and the share of e-ammonia in the energy in 2050. Run example_3 too and compare.
````
<!-- /bank:baltic-tankers -->

### Caribbean shipping under global and EU rules
<!-- bank:caribbean -->
<!-- tested-prompt: 8c78f9c7f3e6 -->
**A region's own ships, and rules that do not reach them yet.** 330 domestic and intra-Caribbean ships (tugs, ferries, general cargo ships and small tankers), nearly all under 5,000 GT, and 40 container feeders on a Miami - Jamaica - Trinidad - Martinique loop, 2026 to 2050. New fuels are made in Trinidad, on the US Gulf Coast or in Chile, and shipped in. One deck, run three ways: no policy; today's rules, a global fuel standard as drafted at the IMO plus the EU ETS and FuelEU with Martinique as the EU port, which cover the feeders only; and the same rules extended to the regional ships. The question is how the region's own ships are affected, today and if the rules reached them.

**Built on public data, with gaps.** The fleet counts come from the IMO CARES report on domestic shipping (2024). The split of the cargo ships, the distances, speeds, delivery costs and the region's share of plant building are INVENTED, and the prompt marks each one. The regional fleet is not calibrated: with the library's world-average ships it burns more fuel than CARES reports, so compare the decks with each other, not with the region's real totals.

**Tested:** before 1.1.0 (2026-11-04, Haiku): the regional ships burnt 418.5 kt in
2026 (CARES: 309 kt), and summed 47.9 Mt without policy against 39.0 Mt extended.
2026-12-03 on 1.1.0, built cold on Haiku: the three runs ran with no warning;
418.5 kt in 2026 again, and 45.1 Mt without policy against 37.8 Mt extended;
today's rules again leave the regional ships where they were.

````text
You are helping me build and run a simulation deck for Navigate, the shipping decarbonisation model. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md in it and follow it. This prompt gives the case.

THE DECK
A new folder, simulations/user/caribbean/, holding one deck, caribbean.nav, with today's rules: a global fuel standard, the EU ETS and FuelEU, covering the international ships only. The case is run three ways, which differ in the deck's policy Include lines only:
- no policy: without the two policy Include lines
- current rules: the deck as it is
- extended: with a third line, Include "includes/extend_to_regional.inc", read after the policy files, which extends the rules to the regional ships. Leave it in the deck commented out, saying what it does.

THE CASE
Caribbean shipping, 2026 to 2050, yearly steps. The question: how are the region's own ships affected by global and EU policy, today and if the rules were extended to them?
- Regional fleet: domestic and intra-Caribbean ships, nearly all under 5,000 GT, so outside all three policies today. 144 tugs and 47 ferries (IMO CARES 2024, "Report on Decarbonization of Domestic Shipping: Insights from Africa and the Caribbean", p.19), plus 85 general cargo ships and 54 small tankers (INVENTED: CARES's other 139 ships, split between the two). Library fleets tug, ferry, general_cargo and tanker_7500_dwt.
- International fleet: 40 container feeders (INVENTED count) of the library's container_1500_teu fleet; the region's feeders are 500-2,500 TEU.
- Name the fleets reg_tug, reg_ferry, reg_cargo, reg_tanker and intl_feeder, with their vessels named after them (reg_tug_oil, ...), so that a policy can cover "intl_*" or "reg_*". Each keeps its library class's age profile, trade growth and conversion costs; every fleet starts on fuel oil (CARES finds no alternative-fuel ship in the region); no orderbooks. No energy-efficiency technologies.
- Ports: jamaica (Kingston), trinidad (Port of Spain and Point Lisas), martinique (Fort-de-France, an EU outermost region, so the EU's one port here) and miami.
- Routes:
  - tugs work inside the three Caribbean ports: a TRAMP with their sea miles split by 2025 container throughput (INVENTED proxy), jamaica 0.78, trinidad 0.17, martinique 0.05, and the library profile's 50 port calls a year split the same way (39, 8.5, 2.5);
  - ferries: a TRAMP, half in trinidad and half in martinique (INVENTED), 25 port calls a year at each;
  - regional cargo ships and tankers: a LINER loop trinidad - martinique - jamaica and back, legs 278, 1,021 and 1,100 nm. Cargo ships at 11.2 kn and half full on every leg, 2.45 days per port call. Tankers at 10.5 kn (INVENTED), full out of trinidad, half full after martinique and empty home (INVENTED), 7.4 days per port call;
  - feeders: a LINER loop miami - jamaica - trinidad - martinique and back to miami, legs 700, 1,100, 278 and 1,393 nm, at 13 kn (INVENTED), 70 % full, 2.5 days per port call.
  The distances are great-circle plus 10 % (INVENTED); miami - jamaica is set at 700 nm because the great circle crosses Cuba (INVENTED). The tugs' and ferries' speed, time at sea and utilisation come from each class's operational profile.
- Speed management as each library class has it.
- Fuels: fuel oil at every port and LNG at jamaica and miami only (INVENTED), both at the library's global prices. Blue ammonia, e-ammonia, e-methanol and bio-methanol can be bunkered at the three Caribbean ports, not at miami.
- Fuel production, three sites shipping to the ports, one producer each:
  - Trinidad, a new region "caribbean": blue ammonia, e-ammonia and e-methanol. Renewable power at the library's electricity_cost_americas_mid (INVENTED proxy); a grid at 62 USD/MWh (GlobalPetrolPrices, June 2025) and 0.682 t CO2e/MWh (Ember via Our World in Data, 2024), both held flat (INVENTED); natural gas at the library's global price.
  - The US Gulf Coast, the library's "americas" region: the same three, plus bio-methanol.
  - Chile, a new region "chile": e-ammonia and e-methanol on the library's electricity_cost_americas_low (INVENTED proxy for Magallanes wind).
  E-fuels by alkaline electrolysis, bio-methanol by gasification. Every plant's cost of capital is the library's americas forecast for its kind (blue, electro or bio).
- Fuel delivery, nm: Trinidad's plants to trinidad 15, martinique 278, jamaica 1,100; the Gulf Coast to jamaica 1,300, martinique 2,000, trinidad 2,100 (INVENTED); Chile to jamaica 4,700, trinidad and martinique 5,250, through the Panama Canal, tolls not counted. 0.02 USD per ton per nm (INVENTED).
- Each producer's share of shipping's plant-building capacity: 0.02, and of shipping's biogenic CO2 and biomass: 0.002 (INVENTED).
- When the new engines can be ordered: the library's DefaultConverterAvailable dates for each class, written out for this deck's fleet names.
- Policy:
  - The global fuel standard, as the IMO Net-Zero Framework was drafted at MEPC 83: two regulations that add up, against a reference of 93.3 gCO2e/MJ. gfs_tier_1 sets the direct compliance target, -17 % in 2028, -21 % in 2030 and -43 % in 2035, and charges 100 USD/t CO2e below it. gfs_tier_2 sets the base target, -4 %, -8 % and -30 %, and charges a further 280 USD/t below it (380 in all). Both start in 2028 and are held flat after their last point (INVENTED). Well-to-wake, on intensity, with surplus units pooled freely; jurisdiction all four ports; it covers the international ships.
  - The EU ETS and FuelEU: the library's own regulations, imported, with martinique as their only port; they cover the international ships.
  - In the extended run, all four also cover the regional ships.

BEFORE YOU TELL ME IT WORKS
Run the deck three ways, one after the other, by changing its policy Include lines as above and putting them back afterwards, and report on each run as the guide says. Then give me side by side, for the regional ships and for the feeders separately: the oil share of their energy in 2050; their well-to-wake emissions in 2050, and summed over 2026-2050; their fuel and policy bill summed over 2026-2050. Say plainly whether today's rules change anything for the regional ships, and what extending the rules to them does; say how much of any cut comes from slower speeds rather than other fuels. Give the regional fleet's fuel burnt in 2026 next to the 309 kt CARES reports. Remind me which inputs are INVENTED.
````
<!-- /bank:caribbean -->

### The world fleet under an IMO proposal
<!-- bank:imo-proposal -->
<!-- tested-prompt: 1a7efbe3ed2f -->
**The base of the global family.** The world fleet, split into international and
domestic ships as the data library describes them, from 2026 to 2050 on Session
2's coarse grid, under the EU ETS, FuelEU and the GHG Fuel Intensity requirement of
the IMO Net-Zero Framework as MEPC 85/3/8 proposes it. The repository runs this
proposal and three others year by year in `simulations/scenarios/`; this deck is
`docs/notebooks/notebook_5/imo_proposal/`, with Session 2's levers in its `.unc`.
Another proposal replaces one file: `includes/imo_proposal.inc` becomes a copy of
its file in `simulations/scenarios/0_includes/` (`iswg_ghg_23_2_6`, Norway, with
credits for zero- and near-zero-emission fuels; `mepc_85_3_17`, Liberia, and
`mepc_85_7_30`, Djibouti et al., both with detention in place of remedial units).
On Colab, `_new_case.py imo-proposal PROPOSAL` does the copy.

**Tested:** the deck in `docs/notebooks/notebook_5/imo_proposal/` ran on Navigate
1.1.0 (2026-12-09) on the coarse grid with only the library's expected warnings,
its `.unc` at every lever 1 and every switch 0 gave the same results to the digit,
and the IMO switch and target lever both move them. 2026-12-09, the prompt built
cold on Haiku: only the library's expected warnings, and the reference deck's
results to the digit (1,193 Mt in 2026, 594 Mt in 2050, 51 % alternative fuels).
2026-12-09, through Session 5's start-up prompt from a different case (Liberia's
proposal against MEPC 85/3/8), Haiku took this entry as its model, wrote a full
prompt for two decks, and a fresh Haiku rebuilt both to the same numbers (PASS).

````text
You are helping me build and run a simulation deck for Navigate, the shipping decarbonisation model. Write the files yourself; do not only describe them.

Find the Navigate repository (in a Colab session, /content/navigate-zcs; on my machine, a folder usually named navigate-zcs), then read docs/notebooks/notebook_5/building-a-deck.md in it and follow it. docs/notebooks/notebook_5/imo_proposal/ holds this case, already built, and simulations/scenarios/mepc_85_3_8/ the same proposal year by year: take their structure. Where this prompt and the guide disagree, this prompt wins.

THE DECK
A new folder, simulations/user/my_simulation/, with my_simulation.nav and its includes/.

THE CASE
The world fleet, 2026 to 2050, as the data library describes it, split into international and domestic ships, under EU ETS, FuelEU Maritime and the IMO Net-Zero Framework's GHG Fuel Intensity requirement as MEPC 85/3/8 proposes it.
1. DEFINE: one Load line for each library module: the model definition, the fleets (DefaultFleetInternational and DefaultFleetDomestic), the ports and the voyages (DefaultPort, DefaultVoyageInternational and DefaultVoyageDomestic), emissions, feedstocks, fuels, producers, plants, regions, sources, transport and regulations (DefaultRegulation: EU ETS and FuelEU); then your includes/imo_proposal.inc; then DefaultCalibration. Do not restate any of their nodes.
2. includes/imo_proposal.inc: a copy of simulations/scenarios/0_includes/mepc_85_3_8.inc, unchanged, with a comment line saying so after its licence header. Its numbers are the proposal's, sourced in its comments: they are neither GIVEN nor INVENTED.
3. EVENTS: Load DefaultConverterAvailable, then includes/time_steps.inc, a coarse grid: Start, a Date on 01-01 of 2027, 2030, 2034, 2038, 2042, 2046 and 2050, and End. No DefaultTimeStepYearly. This is Session 2's grid: add no step for the proposal's own dates.
A run takes a few minutes; if it runs past thirty, stop it and tell me.

BEFORE YOU TELL ME IT WORKS
Report as the guide says, then tell me, from the results file: the well-to-wake emissions of all the fleets in 2026 and in 2050 (Mt CO2e per year); the share of alternative fuels (everything but fuel oil and LNG) in the energy consumed in 2050; the three biggest fuels in 2050. For comparison, the deck in docs/notebooks/notebook_5/imo_proposal/ on the same grid gives about 1,193 Mt in 2026, 594 Mt in 2050 and 51 % alternative fuels in 2050, with fuel oil, blue ammonia and bio-methanol the three biggest fuels. Say how close you are, and if you are far off, what in your deck could explain it.
````
<!-- /bank:imo-proposal -->

### Session 2's global case: the world fleet from the library's modules
<!-- bank:world-fleet -->

**Variant of "The world fleet under an IMO proposal" above.** The global case of
Session 2, rebuilt from scratch: the world fleet as one, under EU ETS, FuelEU and
a moderate global fuel standard of Session 2's own (`gfs`, after the MEPC 83 draft):
Session 2's `basecase_mid_regulation` deck.

**Build it from the full prompt of "The world fleet under an IMO proposal", with these differences:**
- docs/notebooks/notebook_2/global_case/ holds this case, already built: take its
  structure, and the numbers this variant gives.
- Fleets: Load DefaultFleet, the library's world fleet; not the
  DefaultFleetInternational and DefaultFleetDomestic pair, and no voyage module
  (keep DefaultPort).
- Regulation: your includes/regulation.inc in place of includes/imo_proposal.inc,
  the global fuel standard: Regulation "gfs" with Measure = INTENSITY, Scheme =
  FLEXIBLE, Scope = WTW, IncludeSlip = TRUE, every emission and fuel, Jurisdiction =
  Port("port_global") and Port("port_europe"), set_include_vessel("*", TRUE),
  set_vessel_threshold("*", Forecast("gfs_target_reduction")), RemedialCost =
  Forecast("gfs_remedial_unit"). Two Forecasts, Extrapolate = FLAT:
  gfs_target_reduction, a fraction of 93.3 gCO2eq/MJ (Multiplier = 93.3):
  01-01-2025 1.00, 31-12-2027 1.00, 01-01-2028 0.96, 01-01-2029 0.94, 01-01-2030
  0.95, 01-01-2035 0.75, 01-01-2050 0.30;
  gfs_remedial_unit, USD per t of excess emission: 01-01-2025 0, 31-12-2027 0,
  01-01-2028 300, 01-01-2050 300.
- Comparison: Session 2's deck on the same grid gives about 1,187 Mt in 2026,
  657 Mt in 2050 and 48 % alternative fuels in 2050, with fuel oil, blue ammonia
  and bio-methanol the three biggest fuels.

**Tested:** 2026-12-03 on Navigate 1.1.0, as a full prompt, built cold on Haiku:
only the library's expected warnings, and the same results as Session 2's deck on
the coarse grid to the digit. A first version that said "DefaultFleet:
international shipping only" was read as the international and domestic pair: say
"the world fleet". Not yet built as this variant.
<!-- /bank:world-fleet -->

### No or strong global regulation
<!-- bank:other-regulation -->

**Variant of "Session 2's global case" above.** Session 2's other two basecases:
the world fleet under the EU ETS and FuelEU only, or under a strict global fuel
standard as well.

**Build it from the full prompt of "Session 2's global case", with these differences:**
- No regulation beyond the EU's: leave out `includes/regulation.inc`.
- Or a strict standard: in `includes/regulation.inc`, gfs_target_reduction is
  1.00 on 01-01-2025 and 31-12-2027, then 0.96 (2028), 0.94 (2029), 0.92 (2030),
  0.876 (2031), 0.832 (2032), 0.788 (2033), 0.744 (2034), 0.70 (2035), 0.50 (2040)
  and 0.00 (2050), each on 01-01; gfs_remedial_unit is 800 from 01-01-2028.
- Compare with Session 2's `basecase_no_regulation` or `basecase_strong_regulation`
  on the same grid.

**Tested:** not yet built.
<!-- /bank:other-regulation -->

### Business as usual: international and domestic fleets
<!-- bank:business-as-usual -->

**Variant of "The world fleet under an IMO proposal" above.** Session 2's
business-as-usual deck: each ship class split into an international and a domestic
fleet, which sail and are covered differently, under the EU ETS and FuelEU only.

**Build it from the full prompt of "The world fleet under an IMO proposal", with these differences:**
- No IMO measure: leave out `includes/imo_proposal.inc`.
- Compare with Session 2's `business_as_usual` on the same grid.

**Tested:** not yet built.
<!-- /bank:business-as-usual -->

### A global study: the cost of waiting
<!-- bank:cost-of-waiting -->

**Variant of "Session 2's global case" above.** The mid-regulation deck includes a global fuel standard (`gfs`): a well-to-wake intensity limit that every ship is held to worldwide, tightening from 2028 to 2050. What if it started five years late, but kept the same 2050 target? No deck to build from scratch here: Session 2's deck is run twice, as it is and with every date before 2050 moved later, on the coarse grid, so each run takes a few minutes. The answer is one number worth remembering: the extra megatonnes of CO2e a delay costs, and whether the delayed run catches up by 2050. The change goes in a copy of the regulation file, so Session 2's deck itself stays untouched.

**Build it from the full prompt of "Session 2's global case", with these differences:**
- Do not rebuild the world: copy Session 2's
  `docs/notebooks/notebook_2/global_case/basecase_mid_regulation.nav` and the
  files it includes into `simulations/user/my_simulation/` as `reference.nav`,
  and as `delayed.nav`, which includes your own copy of
  `includes/mid_regulation.inc`, `includes/gfs_delayed.inc`. The two decks differ
  in that one line only. Run both with `--set GRID=coarse`.
- In that copy, move the rows of `gfs_target_reduction` and `gfs_remedial_unit`
  from the standard's first change on by [THE DELAY, e.g. five years]; leave the
  2025 starting row and the 2050 rows where they are. Mark each moved row with a
  comment giving its reference date. The delay is the only INVENTED value.
- Keep the coarse grid and add no step for the new start date: a Date added to one
  deck changes the other run too. Say which policy dates fall between steps.
- Report, side by side: the well-to-wake emissions at every time step; their sum
  over 2026-2050, weighting each step by the years it stands for (say how), and the
  extra Mt CO2e the delay costs; the share of energy by fuel in 2030, 2038 and
  2050, and whether the delayed run catches up by 2050. Say that these are
  coarse-grid runs, to compare with each other only.

**Tested:** before 1.1.0 (2026-10-26 and 2026-10-28): a five-year delay added about
1,560 Mt CO2e over 2026-2050 (+6 %). 2026-12-03 on 1.1.0, through Session 5's
start-up prompt on Sonnet: it took this variant, showed the case sheet before
writing any file, added a 2033 step to both decks, and both ran with only the
library's expected warnings. The delay then added about 658 Mt CO2e (+2.6 %), on a
grid with that extra step, which also moves the on-time run (657 to 669 Mt in 2050).
2026-12-04, through the start-up prompt on Haiku, on Session 2's coarse grid kept as
it is: the on-time run gives Session 2's deck exactly (1,187 Mt in 2026, 657 Mt in
2050); a five-year delay adds about 600 Mt CO2e (+2.4 %) over 2026-2050, and the
delayed run is below the on-time one from 2046.
<!-- /bank:cost-of-waiting -->

### The world fleet, simplified: the global picture at a size you can iterate on
<!-- bank:world-simplified -->

**Variant of "Session 2's global case" above.** No geography here: the library models twenty-three vessel classes on its own global operating profiles, and the only "places" are two abstract ports that exist so the EU measures know what they cover. This prompt keeps two or three classes of your choice, imported whole from the library with their own fleets, orderbooks and technologies, against the library's full fuel-supply chain in five regions and under EU ETS and FuelEU. Expect several minutes per run.

**Build it from the full prompt of "Session 2's global case", with these differences:**
- Fleets: two or three classes of the user's choice (for example
  `tanker_127k_dwt` and `bulk_carrier_80k_dwt`), each imported whole with
  `Import Fleet "..."`, so it brings its own vessels, age distribution,
  orderbook, technologies and conversion costs. Not `Load DefaultFleet`.
- Regulation: the EU ETS and FuelEU at their library settings
  (DefaultRegulation). No global fuel standard: leave out
  `includes/regulation.inc`.
- EVENTS: with fewer than the library's twenty-three fleets, do not load
  DefaultConverterAvailable, and say in the header that every vessel type is
  orderable from year one. Use DefaultTimeStepYearly rather than the coarse grid.
- Every number comes from the library: if you find yourself writing one, stop and
  say why the library has none.
- Report, instead of the template's comparison: the fuel mix at both ends of the
  horizon.

**Limits.** Fewer fleets than the library's twenty-three, and EU ETS and FuelEU
only: no global fuel standard.

**Tested:** before 1.1.0: ran first time, not checked against the criteria above.
Not yet built on 1.1.0.
<!-- /bank:world-simplified -->
