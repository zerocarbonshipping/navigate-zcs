<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Prompt bank

Tested prompts, one entry per kind of study. Read the index, then only the entry
you take: `python docs/notebooks/notebook_5/_section.py --bank <entry>` (for a
variant, its model's entry too). Test records and notes for readers:
`test-log.md` (not needed to build).

- Family = the deck's shape, not its policy: specific trade (one route, named
  ports called in a fixed order), regional network (several routes, or a region's
  ports in no fixed order), global case (the world fleet or a worldwide policy,
  from the library's modules). Prefer an entry of the case's family.
- A variant has no full prompt of its own: take its model's full prompt and apply
  the variant's differences; everything else comes from the model. A variant of a
  variant applies its model's differences first.
- Every entry models a market segment of many owners, except the example
  rebuilds (`mainline-feeders`, `south-pacific`, `baltic-tankers`): their few
  ships and their numbers are the person's, GIVEN.
- The first build is one deck, the base case: an entry gives its deck and its
  structure. Its comparisons, levers and second decks come later, when the
  person asks.
- Policy: as `building-a-deck.md`, Deck rules, *Policy*. `rhine`, `norway`,
  `caribbean` and the example rebuilds spell theirs out in full. Any other
  policy is a second step: `building-a-regulation.md`, `regulation-bank.md`.

## Index

| Entry | Family | Variant of | Question | Ships, scale | Policy |
|---|---|---|---|---|---|
| `copper` | Specific trade | - | Which fuels do owners choose on one long trade under EU policy? | 300 Panamax bulk carriers, Chile to Rotterdam | EU ETS and FuelEU on half the voyage |
| `gulf-china` | Specific trade | `copper` | What does the model do on one trade when nothing pushes it? | 200 Suezmax tankers, Saudi Arabia to China | none |
| `qatar-lng` | Specific trade | `copper` | Which fuel wins on cost alone on a gas-carrier trade? | 100 gas carriers, Ras Laffan to Futtsu | none |
| `eu-feeders` | Specific trade | `copper` | How do owners comply with EU ETS and FuelEU, and at what cost? | 1,500 TEU feeders, Rotterdam to Gothenburg | EU ETS and FuelEU on the whole voyage, with and without |
| `green-finance` | Specific trade | `copper` | Do cheaper loans bring zero-emission ships forward? | Panamax ore carriers, Tubarão to Rotterdam | EU ETS and FuelEU on half the voyage |
| `two-fleets` | Specific trade | `copper` | How much do the owners' efficiency choices matter on one trade? | two fleets of one class, a trade of the person's choice | the person's choice |
| `rhine` | Specific trade | - | What e-fuel price and CO2 price make owners and operators switch? | 300 Rhine cargo vessels, five ports, Duisburg to Mannheim | national CO2 price (a copied EU ETS) |
| `norway` | Specific trade | `rhine` | What biofuel and e-fuel price and CO2 tax make owners and operators switch? | 100 general cargo ships and 50 ferries, Bergen to Tromsø | national CO2 tax (a copied EU ETS) |
| `mainline-feeders` | Regional network | - | How do two ship sizes on connected routes choose fuels when ports supply them unevenly? | 5 ships of 15,000 TEU and 50 feeders (GIVEN), Singapore - Rotterdam - Hamburg - Aalborg | CII, EU ETS, FuelEU, a net-zero framework (the deck's own) |
| `south-pacific` | Regional network | - | Can a regional bulk trade switch to biodiesel when only its main ports supply it? | 6 Handysize bulk carriers (GIVEN), five South Pacific ports, no fixed order | CII (tracked only), a net-zero framework (the deck's own) |
| `baltic-tankers` | Regional network | - | How much do the owners' efficiency choices matter on the same trades? | two groups of 2 + 3 tankers (GIVEN), four Baltic ports, two TRAMP routes | CII, net-zero framework, EU ETS, FuelEU (the deck's own) |
| `caribbean` | Regional network | - | How are a region's own ships affected by global and EU rules, today and if extended to them? | 330 regional ships and 40 feeders, the Caribbean | global fuel standard (two tiers), EU ETS, FuelEU |
| `imo-proposal` | Global case | - | What does the world fleet burn to 2050 under an IMO proposal (MEPC 85/3/8 or another)? | the library's fleets, international and domestic | EU ETS, FuelEU, the IMO Net-Zero Framework as proposed |
| `world-fleet` | Global case | `imo-proposal` | What does the world fleet burn to 2050 under a global fuel standard (Session 2)? | the library's whole fleet | EU ETS, FuelEU, Session 2's global fuel standard |
| `other-regulation` | Global case | `world-fleet` | What does the world fleet burn under EU rules only, or a strict global standard? | the library's whole fleet | EU ETS and FuelEU, with or without a strict global standard |
| `business-as-usual` | Global case | `imo-proposal` | What do international and domestic ships burn under today's rules? | the library's fleets, international and domestic | EU ETS and FuelEU |
| `cost-of-waiting` | Global case | `world-fleet` | What does starting a global fuel standard late cost? | the library's whole fleet | global fuel standard on time vs delayed, EU ETS, FuelEU |
| `world-simplified` | Global case | `world-fleet` | What does a cut-down world fleet do under EU policy? | two or three library classes | EU ETS and FuelEU |

## What the library does not cover

A case outside these limits can be built, with its numbers INVENTED; say so in
the case sheet.

- Vessels: seagoing classes only; no inland vessel, no battery-electric or
  hydrogen fuel-cell ship.
- Fuels: no HVO (FAME and e-diesel stand in for drop-in fuels); FAME is made in
  Europe only.
- Policy: EU ETS, FuelEU Maritime and CII only; a national carbon price is a copy
  of the library's `eu_ets`, its values INVENTED.
- Geography: no distances, port handling costs or fuel transport costs.

## Levers and Horizon studies

Only for a Horizon study the person asked for (on Colab: `horizon-rules.md`).
Copy the lever set of the deck yours was copied from; keep the levers whose
nodes your deck has, drop the others, rename a regional lever to your region. A
literal in an `.inc` file becomes a lever only as a Variable.

| Lever set | Levers (multipliers, 1.0 = the deck) | Switches (0 or 1) |
|---|---|---|
| Session 1, `docs/notebooks/notebook_1/copper_trade/` (`copper_trade.unc`, `includes/levers.inc`) | OIL_PRICE, LNG_PRICE, EU_ETS_PRICE, FUELEU_TARGET, FUELEU_PENALTY, CHILE_ELECTRICITY_PRICE, EUROPE_ELECTRICITY_PRICE, BIOMASS_AVAILABILITY, BIOGENIC_CO2_AVAILABILITY, TRADE_GROWTH | EU_RULES_WHOLE_VOYAGE, FREEZE_EFFICIENCY, NO_FUELEU, NO_EU_ETS |
| Session 2, `docs/notebooks/notebook_2/global_case/` (`basecase_*.unc`, `includes/*levers.inc`) | OIL_PRICE, LNG_PRICE, EU_ETS_PRICE, FUELEU_TARGET, FUELEU_PENALTY, GLOBAL_STANDARD_TARGET, GLOBAL_STANDARD_PENALTY, EFUEL_ELECTRICITY_PRICE, BIOMASS_SHARE_FOR_SHIPPING, BIOGENIC_CO2_AVAILABILITY, PLANT_BUILD_LIMIT, TRADE_GROWTH | NO_EU_ETS, NO_FUELEU, NO_GLOBAL_STANDARD, EU_RULES_WORLDWIDE, FREEZE_EFFICIENCY; GRID (`coarse` or `yearly`) |
| IMO proposal, `docs/notebooks/notebook_5/imo_proposal/` (`imo_proposal.unc`, `includes/*levers.inc`) | Session 2's; GLOBAL_STANDARD_TARGET and GLOBAL_STANDARD_PENALTY scale the proposal's `imo_nzf_threshold` and `imo_nzf_remedial_cost`, which every proposal in `simulations/scenarios/0_includes/` names alike | Session 2's; NO_GLOBAL_STANDARD takes every ship out of `imo_nzf` |

One Navigate run per sample: about half a minute for a specific trade, two
minutes for the world fleet on the coarse grid. On Colab, the world fleet's
study takes 5 samples.

## Entries

### Session 1's copper trade: one long trade under EU rules
<!-- bank:copper -->
<!-- tested-prompt: 2d74967205d5 -->
Case: 300 Panamax bulk carriers (about 80,000 DWT), San Antonio (Chile) to Rotterdam via the Panama Canal, 2026-2050; LNG, methanol or ammonia ships and efficiency measures; e-fuels made in Chile or Europe; EU ETS and FuelEU on half the voyage.
Deck: `docs/notebooks/notebook_1/copper_trade/` (Session 1), the template of the specific-trade family.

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
Case: 200 Suezmax crude tankers (about 127,000 DWT), Ras Tanura (Saudi Arabia) to Ningbo (China), laden out, ballast home; e-ammonia and e-methanol made in the Middle East; no regulation: the fuel choice on cost alone.

Variant of `copper`: take its full prompt and apply these differences:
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
<!-- /bank:gulf-china -->

### LNG carriers from Qatar to Japan: which fuel wins on cost alone
<!-- bank:qatar-lng -->
Case: LNG carriers, Ras Laffan to Futtsu (Tokyo Bay), 2026-2050, already burning LNG; fuels made in the Middle East; no regulation: which fuel wins by 2050 on cost alone.
Limits: the library's gas carrier is a 100,000 m3 ship, not a 174,000 m3 LNG carrier; no boil-off gas (the ships buy LNG at the port).

Variant of `copper`: take its full prompt and apply these differences:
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
<!-- /bank:qatar-lng -->

### EU short-sea feeders: what EU ETS and FuelEU make the owners do
<!-- bank:eu-feeders -->
Case: container feeders, Rotterdam to Gothenburg, 2026-2050, run without policy and under EU ETS and FuelEU at library settings (both ports in the EU: the whole voyage covered): how owners comply and what it costs.
Limits: no FuelEU pooling between companies, no ETS free allowances.

Variant of `copper`: take its full prompt and apply these differences:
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
<!-- /bank:eu-feeders -->

### Green finance: do cheaper loans bring zero-emission ships forward?
<!-- bank:green-finance -->
Case: Panamax ore carriers, Tubarão (Brazil) to Rotterdam, 2026-2050, EU ETS and FuelEU on half the voyage; two runs: library cost of capital, and ammonia and methanol ships two points cheaper: does cheaper finance alone change when and how many are ordered.
Limits: finance enters only through the cost of capital (no guarantees, grants or loan terms).

Variant of `copper`: take its full prompt and apply these differences:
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
<!-- /bank:green-finance -->

### Two fleets, one market: what the owners' efficiency choices are worth
<!-- bank:two-fleets -->
Case: one route of the person's choice, two fleets of one class with the same costs, fuels and regulation; fleet A fits no efficiency measure, fleet B fits the library's: what that one difference is worth by 2050.

Variant of `copper`: take its full prompt and apply these differences:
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
<!-- /bank:two-fleets -->

### Inland waterways in Germany: what e-fuel price and CO2 price make owners and operators switch
<!-- bank:rhine -->
<!-- tested-prompt: 49a209b85e3a -->
Case: dry-cargo motor vessels on the Rhine, Duisburg to Mannheim, 2026-2050, one deck; Germany's national CO2 price as a copy of the library's `eu_ets` moved to the German ports (price 0 = no policy); every fuel bought at the ports at a set price; FAME, e-diesel and e-methanol prices and upstream emissions are placeholders for the person's source: what e-fuel price and CO2 price make owners and operators switch.
Limits: no inland vessel in the library (a resized general cargo ship, INVENTED); no river current, locks or low water; no battery-electric ship. Say that results need sourced prices before they are quoted.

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
Case: coastal general cargo ships and ferries, Bergen to Tromsø, 2026-2050, one deck, Norway's CO2 tax on domestic shipping (tax 0 = no policy); every fuel bought at the ports at a set price: what biofuel and e-fuel price and CO2 tax make owners and operators switch.
Limits: the library's world-average ships and patterns, not Norwegian coastal vessels; no battery-electric ship.

Variant of `rhine`: take its full prompt and apply these differences:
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
<!-- /bank:norway -->

### A mainline and its feeders: two ship sizes on connected routes
<!-- bank:mainline-feeders -->
<!-- tested-prompt: a5d2037227c6 -->
Case: rebuilds `simulations/examples/example_1`: 5 container ships of 15,000 TEU, Singapore to Rotterdam, and 50 feeders of 1,500 TEU on Rotterdam - Hamburg - Aalborg, 2026-2050, under CII, EU ETS, FuelEU and a net-zero framework; fuel oil or bio-methanol made in Europe; Aalborg sells no bio-methanol.
GIVEN: every number the library lacks is example_1's own. Limits: a few ships per fleet, results in fractions of ships.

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
Case: rebuilds `simulations/examples/example_2`: six Handysize bulk carriers on a TRAMP route between Australia, New Zealand, Fiji, Samoa and Tonga, 2026-2050; FAME made in Europe, sold in Australia and New Zealand only; CII (tracked only) and a net-zero framework.
GIVEN: every number the library lacks is example_2's own; compare runs with each other, not with the region's totals. Limits: six ships, results in fractions of ships.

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
Case: rebuilds `simulations/examples/example_3`: two groups of owners, each with mid-range (47,000 DWT) and coastal (7,500 DWT) product tankers between Helsinki, Stockholm, Tallinn and Gdansk, 2026-2050; fuel oil or e-ammonia (sold at Helsinki and Stockholm only); one group fits eight efficiency measures; CII, net-zero framework, EU ETS, FuelEU. Same question on library numbers: variant `two-fleets`.
GIVEN: every number the library lacks is example_3's own. Limits: a few ships per group, results in fractions of ships.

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
Case: 330 domestic and intra-Caribbean ships (tugs, ferries, general cargo, small tankers) and 40 container feeders on Miami - Jamaica - Trinidad - Martinique, 2026-2050; fuels made in Trinidad, the US Gulf Coast or Chile; one deck run three ways: no policy, today's rules (an IMO draft global fuel standard plus EU ETS and FuelEU at Martinique, feeders only), the same rules extended to the regional ships.
Limits: fleet counts from the IMO CARES report (2024); the rest is INVENTED; the regional fleet is not calibrated (it burns more than CARES reports): compare the decks with each other only.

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
Case: the world fleet, international and domestic, 2026-2050 on Session 2's coarse grid, under EU ETS, FuelEU and the IMO Net-Zero Framework's GHG Fuel Intensity requirement as MEPC 85/3/8 proposes it. The base of the global family.
Deck: `docs/notebooks/notebook_5/imo_proposal/`, with Session 2's levers in its `.unc`. Another proposal replaces one file: `includes/imo_proposal.inc` becomes a copy of its file in `simulations/scenarios/0_includes/` (`iswg_ghg_23_2_6`, Norway, credits for zero- and near-zero-emission fuels; `mepc_85_3_17`, Liberia, and `mepc_85_7_30`, Djibouti et al., detention in place of remedial units). On Colab: `_new_case.py imo-proposal PROPOSAL`.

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
Case: Session 2's global case (`basecase_mid_regulation`): the world fleet as one, under EU ETS, FuelEU and Session 2's moderate global fuel standard (`gfs`, after the MEPC 83 draft).

Variant of `imo-proposal`: take its full prompt and apply these differences:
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
<!-- /bank:world-fleet -->

### No or strong global regulation
<!-- bank:other-regulation -->
Case: Session 2's other two basecases: the world fleet under EU ETS and FuelEU only, or with a strict global fuel standard as well.

Variant of `world-fleet`: take its full prompt and apply these differences:
- No regulation beyond the EU's: leave out `includes/regulation.inc`.
- Or a strict standard: in `includes/regulation.inc`, gfs_target_reduction is
  1.00 on 01-01-2025 and 31-12-2027, then 0.96 (2028), 0.94 (2029), 0.92 (2030),
  0.876 (2031), 0.832 (2032), 0.788 (2033), 0.744 (2034), 0.70 (2035), 0.50 (2040)
  and 0.00 (2050), each on 01-01; gfs_remedial_unit is 800 from 01-01-2028.
- Compare with Session 2's `basecase_no_regulation` or `basecase_strong_regulation`
  on the same grid.
<!-- /bank:other-regulation -->

### Business as usual: international and domestic fleets
<!-- bank:business-as-usual -->
Case: Session 2's business-as-usual deck: each class split into an international and a domestic fleet, under EU ETS and FuelEU only.

Variant of `imo-proposal`: take its full prompt and apply these differences:
- No IMO measure: leave out `includes/imo_proposal.inc`.
- Compare with Session 2's `business_as_usual` on the same grid.
<!-- /bank:business-as-usual -->

### A global study: the cost of waiting
<!-- bank:cost-of-waiting -->
Case: Session 2's deck run twice on the coarse grid: as it is, and with the global fuel standard starting [THE DELAY] later but the same 2050 target: the extra Mt CO2e a delay costs, and whether the delayed run catches up by 2050.

Variant of `world-fleet`: take its full prompt and apply these differences:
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
<!-- /bank:cost-of-waiting -->

### The world fleet, simplified: the global picture at a size you can iterate on
<!-- bank:world-simplified -->
Case: two or three library classes of the person's choice, imported whole, against the library's full fuel supply in five regions, under EU ETS and FuelEU; no geography (the two abstract ports only). Several minutes per run.
Limits: fewer fleets than the library's twenty-three; no global fuel standard.

Variant of `world-fleet`: take its full prompt and apply these differences:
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
<!-- /bank:world-simplified -->
