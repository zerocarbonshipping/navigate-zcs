<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Prompt bank: test records and notes

For the maintainers of Session 5 and for readers of the prompt bank: what each
entry's tests showed, and what its results mean. The assistant that builds a deck
does not read this file. Record a test here, under its entry, as `AGENTS.md`
("How much to test") says.

## Status on Navigate 1.1.0

| Entry | Tested on 1.1.0 |
|---|---|
| `copper` | 2026-12-04, Haiku; chain on Haiku and Sonnet, 2026-12-09 |
| `gulf-china` | 2026-12-04, Haiku and Sonnet, through the start-up prompt |
| `qatar-lng` | not yet |
| `eu-feeders` | 2026-12-03, Haiku, through the start-up prompt |
| `green-finance` | not yet |
| `two-fleets` | not yet |
| `rhine` | 2026-12-04, Haiku |
| `norway` | not yet |
| `mainline-feeders` | 2026-12-04, Haiku |
| `south-pacific` | 2026-12-04, Haiku; chain on Haiku, 2026-12-09 |
| `baltic-tankers` | 2026-12-04, Haiku |
| `caribbean` | 2026-12-04, Haiku |
| `imo-proposal` | 2026-12-09, Haiku; chain on Haiku |
| `world-fleet` | 2026-12-04, Haiku, as a full prompt |
| `other-regulation` | not yet |
| `business-as-usual` | not yet |
| `cost-of-waiting` | 2026-12-04, Haiku, through the start-up prompt and rebuilt from its entry |
| `world-simplified` | not yet |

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
- **The question is one Navigate can answer**: see the bank's *What the library
  does not cover* and the entry's Limits.

Entries tested before Navigate 1.1.0 (December 2026) were rewritten for its
deck language; "not yet" above means the rewritten entry has not been built
again.

## Adding a case

The bank grows from the cases people build and test. Anyone can propose a case or
a lesson with a pull request into `dev`, tested as Session 5's *Improve the guide
and the prompt bank* says: a new conversation, the prompt alone, a clean deck at
the first attempt, and the assistant, model and Navigate version in the entry's
record in this file. When a deck
runs, the assistant ends its report with a **prompt bank entry** (building-a-deck.md
says what goes in it): the index line, the model it took, the case sheet written
as the differences from that model, the test result, and its notes for
building-a-deck.md.

The maintainers then:

- add it as a variant of its model, or as a full entry when it needs a structure
  or a fix that no entry has;
- fold its notes into building-a-deck.md, and test the chain again;
- promote a variant that several people build to a full entry.

## Lever sets

Tested on 1.1.0 (2026-12-04, Haiku, local install) on the crude oil case of
Session 5 (no policy, plants in the library's `middle_east`), copied from
Session 1: it kept OIL_PRICE, LNG_PRICE, an ELECTRICITY_PRICE for `middle_east`,
BIOGENIC_CO2_AVAILABILITY and TRADE_GROWTH, and FREEZE_EFFICIENCY; it dropped the
EU levers and switches and Session 1's two regional ones. The `.unc` with every
lever at 1.0 gave the deck's results exactly, and a 3-sample Horizon study ran.

## Entries

### copper

Tested: 2026-12-03 on Navigate 1.1.0, built cold on Haiku: no warning, and the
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
the second step, building the deck without it and adding no policy. Again on
2026-12-09, after the guide and the bank were cut to rules for the assistant, the
same two cases passed (PASS, the Capesize rebuild on Haiku); the rebuild from the
full prompt did not offer the levy step, which the guide now ties to the prompt
as well as the case sheet.
2026-12-11, with the policy in a `Policy:` line of its own (STEP 2's second box),
the same two cases' first stage passed: Haiku built the library's EU ETS and
FuelEU into the tanker deck (6,248 kt CO2e in 2026, 3,948 in 2050; it read the
whole bank, not only the index and one entry), and Sonnet left the levy for the
second step and offered it (4,048 and 5,592 kt, chain D's numbers).
2026-12-14, the copper case with STEP 2's ready-made policy "EU rules and the IMO
Net-Zero Framework" (MEPC 85/3/8 on a trade deck), first stage on Haiku: clean,
the IMO measure acting from 2029 (5,934 kt CO2e in 2026, 1,162 in 2050, 79.6 %
alternative fuels). The IMO file covers only vessels named `*_international`;
the builder rebuilt the fleet on those copies. Setting the file's
`set_include_vessel` to `"*"` instead gives the same results (1,163 kt in
2050), which the guide now says. The builder did not state on the case sheet
that trade growth takes the fleet past 300 ships.
2026-12-14, the case sheet's Policy section (the regulation sheet merged into
it; each policy's numbers marked DEFAULT, GIVEN or INVENTED) and questions on
GIVEN numbers, case sheet only, nothing built. Sonnet, copper with EU rules and
MEPC 85/3/8: one block per policy, every number DEFAULT with its file; the EU
series named without their 2030 and 2050 values. Haiku, iron ore Tubarão to
Qingdao, "45 EUR (2022) per tonne of fuel oil bunkered at Tubarão from 2030":
three runs. The first asked nothing (point 4 of the start-up prompt allowed
only "change?" and "approve?"); the second asked on the exchange rate, price
index and per-tonne-of-CO2 reading but took the 200k class for 180,000 DWT
itself (the nearest-class rule said "take"); the third asked on all four, each
with a suggestion. Conversion right each time, by `python -c`: 45 × 1.0530 ×
313.689 / 292.655 = 50.79 USD (2024) per t fuel oil, / 3.114 = 16.31 USD per t
CO2.

**The study.** 300 Panamax bulk carriers (about 80,000 DWT) carry copper
concentrate from San Antonio, Chile, to Rotterdam via the Panama Canal, 2026 to
2050. They can switch to LNG, methanol or ammonia ships, and fit efficiency
measures; e-fuels are made in Chile or in Europe; EU ETS and FuelEU Maritime cover
half of the voyage. It is the case of Session 1, which Session 5 works through
step by step, and the template of the specific-trade family.

### gulf-china

Tested: before 1.1.0, through Session 5's start-up prompt (2026-10-26). Not
yet built on 1.1.0.

**Variant of "Session 1's copper trade" above.** 200 Suezmax crude tankers (about 127,000
DWT), about a tenth of the world fleet of that class and owned by many
companies, on one named route, from Ras Tanura in Saudi Arabia to Ningbo in
China, sailing laden out and in ballast home. They start on fuel oil. LNG and
fuel oil are bought on the world market, while e-ammonia and e-methanol can be
made in the Middle East on dedicated solar and wind power. No regulation applies
at all, so every fuel choice is made on cost alone: the case shows what the
model does when nothing pushes it.

### qatar-lng

Tested: before 1.1.0 (2026-10-26): nothing switched; the cheapest
alternative, blue ammonia, cost about 2.6 times LNG in 2050. Not yet built on
1.1.0.

**Variant of "Session 1's copper trade" above**, the gas-carrier counterpart of
"One trade, two ports": its fleet already burns LNG at the start. LNG carriers from Ras Laffan to Futtsu (Tokyo
Bay), 2026 to 2050, owned by many companies, with no regulation: every fuel
choice is made on cost alone, with fuels made in the Middle East. The question
is which fuel wins by 2050.

**Limits.** The library's gas carrier is a 100,000 m3 ship, not a 174,000 m3 LNG
carrier, and Navigate has no boil-off gas: the ships buy LNG at the port like any
fuel.

### eu-feeders

Tested: before 1.1.0 (2026-10-19): the owners mostly paid until the
mid-2030s, then complied through new methanol and ammonia ships. Not yet built
on 1.1.0.

**Variant of "Session 1's copper trade" above.** Container feeder ships between Rotterdam
and Gothenburg, 2026 to 2050, run twice: without policy, and under EU ETS and
FuelEU Maritime at their library settings. Both ports are in the EU, so both
instruments cover the whole voyage. The question is how the owners comply (which
fuels, which ships) and what compliance costs them.

**Limits.** FuelEU pooling between companies and the ETS's free allowances are
not in Navigate.

### green-finance

Tested: before 1.1.0 (2026-10-19 and 2026-10-26): cheaper loans added a few
ammonia and methanol ships by 2050 but brought nothing forward; without a policy
they burnt pilot oil. Not yet built on 1.1.0.

**Variant of "Session 1's copper trade" above.** Panamax bulk carriers carrying iron ore from Tubarão (Brazil) to
Rotterdam, 2026 to 2050, under EU ETS and FuelEU Maritime as the library sets
them. The voyage leaves the EU, so both cover half of it. Two runs: the library's
cost of capital, and a green-finance case where ammonia and methanol ships borrow
two percentage points cheaper. The question is whether cheaper finance alone
changes when, and how many, such ships are ordered.

**Limits.** Navigate prices finance through the cost of capital only: no
guarantees, grants or loan terms.

### two-fleets

Tested: before 1.1.0: ran first time as a full prompt; the criteria above were
not checked. Not yet built on 1.1.0.

**Variant of "Session 1's copper trade" above.** No specific geography: one route that you choose, sailed by two fleets of the same vessel class in the same market, with the same costs, the same fuels and the same regulation. Fleet A's owners fit no energy-efficiency measure. Fleet B's owners fit the technologies the library offers for that class (hull coatings, propeller devices, rotor sails, air lubrication and so on). Whatever separates the two fleets by 2050 (fuel mix, emissions, freight rate, fuel and compliance bill) comes from that one difference.

### rhine

Tested: before 1.1.0 (2026-10-16 to 2026-11-04), cold on Sonnet and Haiku:
at 65 to 150 USD/t the owners paid the price rather than switch fuel; e-diesel
took over below about 18 USD/GJ in 2030 and 23 USD/GJ in 2050. 2026-12-03 on
1.1.0, built cold on Haiku: no warning; 607 kt CO2e in 2026 and 629 kt in 2050,
as before; e-diesel still breaks even at about 18 and 23 USD/GJ.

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

### norway

Tested: before 1.1.0 (2026-11-04, Haiku): at 200 USD/t the owners ordered LNG
and methanol ships and took up no biofuel. Not yet built on 1.1.0.

**Variant of "Inland waterways in Germany" above**, with seagoing library
classes instead of a resized vessel, and two classes on one trade. Coastal cargo
ships and ferries between Bergen and Tromsø, 2026 to 2050, owned by many
companies, in one deck with Norway's CO2 tax on domestic shipping; setting the
tax to 0 gives the case without policy. As in the model, every fuel is bought
at the ports at a set price. The question is what biofuel and e-fuel price and
CO2 tax lead fleet owners and operators to switch fuel: to biofuels in the
ships they have, or to new ships.

**Limits.** The ships and their operating patterns are the library's world
averages for the class, not Norwegian coastal vessels. The library has no
battery-electric ships, which much of Norway's ferry fleet is moving to.

### mainline-feeders

Tested: 2026-12-03 on Navigate 1.1.0, built cold on Haiku: no warning, and
the same results as example_1 in every series (1.27 Mt CO2e in 2026, 0.92 in
2035, 0.33 in 2050, when bio-methanol is three quarters of the energy). A first
version let the builder follow the guide where example_1 departs from it (fuel
delivery, the plant's cost of capital); the prompt now keeps the example's
choices and lists them.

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

### south-pacific

Tested: 2026-12-03 on Navigate 1.1.0, built cold on Haiku: the same results
as example_2 (63.4 kt CO2e in 2026, 72.3 in 2035, 118.0 in 2050, fuel oil only).
The builder added a fuel delivery and a plant cost of capital that example_2 does
not have; they change nothing here, as no FAME is made, and the prompt now says
to keep the example's choices. Built cold again with that wording, on Haiku: the
same results as example_2, with its departures listed in the header. 2026-12-09,
through Session 5's start-up prompt from a different case (300 ro-pax ferries
between five Indonesian islands, no policy), Haiku took this entry as its model,
wrote a full prompt, and a fresh Haiku rebuilt the deck from it to the same
numbers (PASS). Again on 2026-12-09, after the guide and the bank were cut to
rules for the assistant: PASS.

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

### baltic-tankers

Tested: 2026-12-03 on Navigate 1.1.0, built cold on Haiku: no warning, and
the same results as example_3 (143.7 kt CO2e in 2026, 114.8 in 2050, e-ammonia 73 %
of the energy in 2050; the efficient group 43 kt against 72 kt for the regular one).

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

### caribbean

Tested: before 1.1.0 (2026-11-04, Haiku): the regional ships burnt 418.5 kt in
2026 (CARES: 309 kt), and summed 47.9 Mt without policy against 39.0 Mt extended.
2026-12-03 on 1.1.0, built cold on Haiku: the three runs ran with no warning;
418.5 kt in 2026 again, and 45.1 Mt without policy against 37.8 Mt extended;
today's rules again leave the regional ships where they were.

**A region's own ships, and rules that do not reach them yet.** 330 domestic and intra-Caribbean ships (tugs, ferries, general cargo ships and small tankers), nearly all under 5,000 GT, and 40 container feeders on a Miami - Jamaica - Trinidad - Martinique loop, 2026 to 2050. New fuels are made in Trinidad, on the US Gulf Coast or in Chile, and shipped in. One deck, run three ways: no policy; today's rules, a global fuel standard as drafted at the IMO plus the EU ETS and FuelEU with Martinique as the EU port, which cover the feeders only; and the same rules extended to the regional ships. The question is how the region's own ships are affected, today and if the rules reached them.

**Built on public data, with gaps.** The fleet counts come from the IMO CARES report on domestic shipping (2024). The split of the cargo ships, the distances, speeds, delivery costs and the region's share of plant building are INVENTED, and the prompt marks each one. The regional fleet is not calibrated: with the library's world-average ships it burns more fuel than CARES reports, so compare the decks with each other, not with the region's real totals.

### imo-proposal

Tested: the deck in `docs/notebooks/notebook_5/imo_proposal/` ran on Navigate
1.1.0 (2026-12-09) on the coarse grid with only the library's expected warnings,
its `.unc` at every lever 1 and every switch 0 gave the same results to the digit,
and the IMO switch and target lever both move them. 2026-12-09, the prompt built
cold on Haiku: only the library's expected warnings, and the reference deck's
results to the digit (1,193 Mt in 2026, 594 Mt in 2050, 51 % alternative fuels).
2026-12-09, through Session 5's start-up prompt from a different case (Liberia's
proposal against MEPC 85/3/8), Haiku took this entry as its model, wrote a full
prompt for two decks, and a fresh Haiku rebuilt both to the same numbers (PASS).
Again on 2026-12-09, after the guide and the bank were cut to rules for the
assistant: PASS on both decks. The builder took the yearly grid to report 2040
(about fifteen minutes a deck); the guide now keeps the coarse grid and reports
the steps either side unless the person asks for yearly steps.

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

### world-fleet

Tested: 2026-12-03 on Navigate 1.1.0, as a full prompt, built cold on Haiku:
only the library's expected warnings, and the same results as Session 2's deck on
the coarse grid to the digit. A first version that said "DefaultFleet:
international shipping only" was read as the international and domestic pair: say
"the world fleet". Not yet built as this variant.

**Variant of "The world fleet under an IMO proposal" above.** The global case of
Session 2, rebuilt from scratch: the world fleet as one, under EU ETS, FuelEU and
a moderate global fuel standard of Session 2's own (`gfs`, after the MEPC 83 draft):
Session 2's `basecase_mid_regulation` deck.

### other-regulation

Tested: not yet built.

**Variant of "Session 2's global case" above.** Session 2's other two basecases:
the world fleet under the EU ETS and FuelEU only, or under a strict global fuel
standard as well.

### business-as-usual

Tested: not yet built.

**Variant of "The world fleet under an IMO proposal" above.** Session 2's
business-as-usual deck: each ship class split into an international and a domestic
fleet, which sail and are covered differently, under the EU ETS and FuelEU only.

### cost-of-waiting

Tested: before 1.1.0 (2026-10-26 and 2026-10-28): a five-year delay added about
1,560 Mt CO2e over 2026-2050 (+6 %). 2026-12-03 on 1.1.0, through Session 5's
start-up prompt on Sonnet: it took this variant, showed the case sheet before
writing any file, added a 2033 step to both decks, and both ran with only the
library's expected warnings. The delay then added about 658 Mt CO2e (+2.6 %), on a
grid with that extra step, which also moves the on-time run (657 to 669 Mt in 2050).
2026-12-04, through the start-up prompt on Haiku, on Session 2's coarse grid kept as
it is: the on-time run gives Session 2's deck exactly (1,187 Mt in 2026, 657 Mt in
2050); a five-year delay adds about 600 Mt CO2e (+2.4 %) over 2026-2050, and the
delayed run is below the on-time one from 2046.

**Variant of "Session 2's global case" above.** The mid-regulation deck includes a global fuel standard (`gfs`): a well-to-wake intensity limit that every ship is held to worldwide, tightening from 2028 to 2050. What if it started five years late, but kept the same 2050 target? No deck to build from scratch here: Session 2's deck is run twice, as it is and with every date before 2050 moved later, on the coarse grid, so each run takes a few minutes. The answer is one number worth remembering: the extra megatonnes of CO2e a delay costs, and whether the delayed run catches up by 2050. The change goes in a copy of the regulation file, so Session 2's deck itself stays untouched.

### world-simplified

Tested: before 1.1.0: ran first time, not checked against the criteria above.
Not yet built on 1.1.0.

**Variant of "Session 2's global case" above.** No geography here: the library models twenty-three vessel classes on its own global operating profiles, and the only "places" are two abstract ports that exist so the EU measures know what they cover. This prompt keeps two or three classes of your choice, imported whole from the library with their own fleets, orderbooks and technologies, against the library's full fuel-supply chain in five regions and under EU ETS and FuelEU. Expect several minutes per run.

**Limits.** Fewer fleets than the library's twenty-three, and EU ETS and FuelEU
only: no global fuel standard.

## Regulation bank

### reg-eu-ets

Tested: 2026-12-14 on Navigate 1.1.0, cold on Haiku: the copper deck's EU ETS
deleted unread and written from the prompt's words gives Session 1's results to
two decimals (5,933 / 3,444 / 125,664 kt CO2e, 37.54 % alternative fuels in
2050; `_compare_runs.py` PASS against a fresh run of `copper_trade.nav`). First
run failed on a bare `*` between nodes; the guide now gives the angle-bracket
rule. Retested 2026-12-14 after the Policy-section wording: identical again. Chosen over example 3, where removing the EU ETS moves summed emissions
by only 1.6 %, too little to catch a wrong rebuild; copper also checks the
half-counted legs.

### reg-fuel-eu

Tested: 2026-12-14 on Navigate 1.1.0, cold on Haiku: the copper deck's FuelEU
deleted unread and written from the prompt's words gives Session 1's results to
two decimals (5,933 / 3,444 / 125,664 kt CO2e, 37.54 % alternative fuels in
2050; `_compare_runs.py` PASS against a fresh run of `copper_trade.nav`), clean
at the first run. FuelEU is the trade's strong lever: without it, 6,621 kt in
2050, 153,012 kt summed and no alternative fuel. The builder had to work out
that WTT zeroing is per fuel, so the e-fuels keep Navigate's upstream; the
guide now says so.

### reg-cii

Tested: 2026-12-14 on Navigate 1.1.0, cold on Haiku: example 1's CII deleted
unread and written from the prompt's words gives every ship design's required and
achieved CII in 2026, 2030 and 2050 to the digit (`_compare_runs.py --regulation
cii` PASS against a fresh run of `example_1.nav`, itself identical to the stored
results). The CII has no penalty, so emissions cannot check it; the option was
added for this. The builder wrote the capacities in tonnes although the manual
gives `set_vessel_capacity` the vessel's capacity unit (TEU here): the guide now
says the reference line's unit. Example 1 rates bio-methanol at 0.3 t CO2 per t
for the CII where the library's `cii.inc` has 0.033 under the same reasoning;
the entry keeps example 1's value, raised with the user.

### reg-mepc-85-3-8

Tested: 2026-12-09 on Navigate 1.1.0, built cold on Haiku from Session 2's
business-as-usual deck: only the library's expected warnings, and the reference
deck's results to the digit (1,193 Mt in 2026, 594 Mt in 2050, 51 % alternative
fuels). Retested 2026-12-14 after the Policy-section wording: 1,192,711 /
593,662 kt, 51.4 %, the reference deck's own numbers; 224 warnings, 0 errors.

### The second step, end to end

2026-12-14 on Navigate 1.1.0: the local start-up prompt with a policy of the
person's own, the tester playing the person (accepting every suggestion, yes to
the second step), through the case sheet, the deck without the policy, the offer,
the policy and the comparison.

- Sonnet, copper with the EU rules plus "a Chilean carbon price of 25 USD per
  tonne of CO2 on the voyages from and to San Antonio, from 2028": four
  questions on the person's numbers (money year, CO2 or CO2e, which legs and
  stays, start date); step 1 Session 1's numbers exactly; one question after it
  (the offer); step 2 built from the approved section without asking again, a
  copied-EU-ETS Regulation at San Antonio, GIVEN and DEFAULT labels carried
  over; clean; 2050 emissions -6.9 %, summed -4.6 %, alternative fuels 37.5 to
  42.0 %. `_compare_runs.py --regulation` crashed on a null value and printed
  FAIL for a policy comparison: fixed, and `--policy` added.
- Haiku, iron ore Tubarão to Qingdao with "45 EUR (2022) per tonne of fuel oil
  bunkered at Tubarão, from 2030": three questions (the 200k class, the
  conversion to 50.79 USD of 2024, the fleet held at 150); both runs clean (96
  warnings, the library's convex-load ones); step 2 asked once more, because
  the case sheet kept the rate per tonne of fuel while a Levy takes it per
  tonne of CO2 (16.31): the guide now has the case sheet show a policy's numbers
  in the unit of their setting. A Levy at Tubarão, switched on in 2030 by an
  EVENTS date: 2050 emissions -8.6 %, summed -5.3 %, no alternative fuel either
  way. `_new_case.py` left the copied `plots.yaml` naming the source deck: it
  now names the run my_simulation.

### Colab dry runs

2026-12-14 on Navigate 1.1.0, Haiku standing in for Gemini: the Colab start-up
prompt as STEP 3's cell builds it, `colab-rules.md` followed in a worktree laid
out as `/content/navigate-zcs`, the tester playing the person.

- Copper with 250 ships (GIVEN), EU rules and MEPC 85/3/8: `_section.py` only,
  never a guide whole; Policy section with the EU rules and the copied IMO file
  DEFAULT, with values; four questions (the class, trade growth past 250, the
  file's "as approved", the whole voyage); `_new_case.py copper`, three
  `%%writefile` cells, one check-run-read cell; clean, 4,944 kt CO2e in 2026
  (250/300 of Session 1's), 953 in 2050, 80.0 % alternative fuels; the STEP 4
  line. It also read the deck files and the IMO file before the case sheet.
- Copper with a Chilean carbon price of the person's own: the price "second
  step, not on Colab yet", GIVEN, no design rows; two questions (money year,
  class); the deck unchanged, Session 1's numbers; the one line on the second
  step, then the STEP 4 line.

Both read step 8's "the cells Where you work keeps" two ways: step 8 now names
them. The deck guide's Policy rule now says Colab shows no design rows.

A second case on Colab, copper with Policy none, run on Gemini: Gemini set the
`.unc`'s switches with Python, which a run never reads, and the results stayed
the first case's. Since then the Policy rule says how "none" is done, the Colab
rules forbid edits but `%%writefile` and send every change to the `.nav`,
`_check_deck.py` prints the policies the `.nav` runs, and the notebook's *Run
another case* starts each case from a fresh notebook. Haiku, the same case:
"Policies my_simulation.nav runs: none", no regulation line, clean, 0 %
alternative fuels in 2050; it also held trade at its 2026 volume, as its
question on the 300 ships suggested. Session 1's deck without its two EU
includes: 7,924 kt CO2e in 2050, 0 % alternative fuels (3,444 kt and 37.5 % with
them).

Gemini then removed the two includes itself, but only after a first run with
them: `_new_case.py --policy none` now takes every policy out of the copy (the
`.nav`, the `.unc`, `levers.inc`), and a template unchanged but for Policy none
gets the ready prompt with that flag. Every entry with a deck to copy, run
without its policies: copper, mainline-feeders, south-pacific, world-fleet,
imo-proposal and business-as-usual, all clean; the examples warn once that the
policy's forecasts are not used, as the script says. Haiku, the ready prompt:
one cell, copper 7,924 kt CO2e in 2050, 168,969 summed, 0 % alternative fuels,
Session 1's deck without its EU includes exactly. Haiku, copper with 250 ships
and Policy none: `--policy none` in its start cell, "Policies my_simulation.nav
runs: none", clean, 4,945 kt in 2026, 0 % alternative fuels; it printed several
files in one cell.

### The base case first, then its policy

The assistant now builds one deck, the base case without policy, and adds the
case's policy once it runs: `_add_policy.py` for a ready-made one (EU ETS and
FuelEU, an IMO proposal, Session 2's standard), a second step, not on Colab yet,
for the person's own. The notebook keeps its steps; the start-up prompt gives the
commands. `--policy none` now also deletes the files nothing includes any more,
and drops the includes holding only policy data, so the examples run without the
unused-forecast warning.

`_add_policy.py`, each policy on a base case that runs, against a validated deck:

- copper, `eu-rules --ports rotterdam`: 3,444 kt CO2e in 2050, 125,664 summed,
  37.5 % alternative fuels, Session 1's deck exactly; without `--ports` it stops
  and lists san_antonio and rotterdam. `mepc_85_3_8` on top: clean, 1,163 kt,
  79.6 %; a second IMO proposal is refused ("holds imo_nzf already");
- world-fleet without policy, then `eu-rules`, then `gfs-mid`: PASS against
  Session 2's deck, 657,118 kt in 2050, 48.14 %, exactly;
- imo-proposal without policy, then `eu-rules`, then `mepc_85_3_8`: PASS against
  the template's deck, 593,662 kt in 2050, 51.38 %, exactly; the library's
  convexity warnings only, as the template;
- mainline-feeders, `eu-rules --ports rotterdam,hamburg,aalborg`: clean, 417 kt
  in 2050 (1,310 without), 68 %.

Haiku on the Colab path (`colab-gemini-sim`: Bash only, one command a cell), four
cases, one deck each, every run clean:

- feeders, own case: base case 0 % alternative fuels, then the prompt's
  `eu-rules --ports rotterdam,gothenburg`: 1,073 kt in 2050, 51.2 %;
- coal, blank template: base case 3,036 kt in 2050, 0 %; `mepc_85_3_8` when asked:
  360 kt, 82.4 %;
- crude, no EU port: base case clean; asked for EU rules, it listed the
  policies, `eu-rules` stopped on the ports, and it said no voyage is covered;
- soybeans with `gfs-mid`: base case 2,556 kt in 2050, then 1,907 kt, 0 %
  alternative fuels (the drop is in energy). It wrote `fleet.inc` before the case
  sheet was approved, and read the policy commands, then in point 3, as coming
  before the sheet: they moved to point 5, after "start, build, check and run".

A first round with the rules in the brief: every tester started the case before
approval, one skipped the sheet. Since then colab-rules.md starts the case, shows
the sheet and waits. Testers also called 0 % alternative fuels on
alternative-design ships a fault: building-a-deck.md now says it is expected with
no policy.

### A policy of the person's own on Colab

A policy text the person writes or edits gets the second step on Colab too: its
design rows in the case sheet, then, once the base case runs, its file written
with `%%writefile` and added by `_add_policy.py --file includes/<policy>.inc`,
which keeps the run before, adds the file's line, runs the deck, and prints the
difference and the policy's own numbers (threshold, what the ships achieve,
remedial units and cost; a Levy: what it collects). Session 1's own `eu_ets.inc`
then `fuel_eu.inc`, added so to the copper base case without policy: 3,444 kt
CO2e in 2050, 125,664 summed, 37.5 % alternative fuels, exactly; run again after
a fix, the line is not added twice.

Haiku on the Colab path (`colab-gemini-sim`), three policies written by hand,
each added clean at the first `--file` run:

- feeders, a CO2 levy of 100 USD/t on fuel bunkered at Rotterdam and
  Gothenburg from 2030: a Levy, TTW CO2; 2,313 kt in 2050 against 2,599
  without, about 190 M USD collected a year;
- copper, a Chilean carbon price of 50 rising to 150 USD/t CO2e from 2028, no
  EU rules: a Regulation as the EU ETS on San Antonio, every voyage in full;
  4,296 kt in 2050 against 5,455, 0 % alternative fuels in both;
- soybeans, a fuel standard of 89, 65 and 10 gCO2e/MJ in 2030, 2040 and 2050,
  each ship on its own, 400 USD/t: 1,444 kt in 2050 against 2,582, 17.1 %
  alternative fuels; the ships miss the 2050 target (18.4 against 10).

Fixed from their reports: "all on fuel oil" in an `InitialSplit` named no
position, and one tester put all 300 ships on ammonia (the library lists the
designs alphabetically: `[0, 0, 0, 1]`); "remedial units still large" read as a
fault for a carbon price, where they are the emissions charged; a global policy
on a trade read as needing the IMO deck; the prompt's point 4 read as showing the
Policy section after the base case; a regulation entry was named with `--bank`.
One tester, answering the sheet's questions itself, built before showing the
sheet.

### A file Navigate cannot read

Gemini on Colab, soybeans from Santos to Qingdao: it wrote `fleet.inc` and
`route.inc` in the copied files' form, but `ports.inc` in a syntax of its own
(`(Fuel("fossil_fuel_oil"), 8.0)` pairs); Navigate stopped on it, and Gemini
read the error as missing ports and ran the same deck three more times.
`_check_deck.py` now reads the deck with Navigate's parser (its first phases:
2 s on copper, 4 s on the world fleet) and, on a line it cannot read, names the
same file in the deck the case started from (`started_from.txt`, written by
`_new_case.py`) and says to change the file before running again. That broken
`ports.inc` in a copper copy: stopped, pointing to Session 1's `ports.inc`.
Copper unchanged, and with `eu-rules --ports rotterdam` added: 0 problems,
3,444 kt in 2050, as before. colab-rules.md: keep a copied file's form, write
no syntax of your own.

Gemini on Colab, soybeans again (2026-12-15): with the bio-methanol plant gone,
no plant used the grid, so Navigate dropped `Source "grid"` and stopped on the
library's americas region (`Import Region "americas"`, whose lines name it).
Gemini then imported `grid` in `fuel_production.inc`, which `Load DefaultSource`
already makes, and went back and forth between the two errors. The guide's rule
(*Removing a plant or region*) was right: copper without bio, built its way,
runs clean; with every Load line kept and the library region, it stops as on
Colab. `_check_deck.py` now flags before the run a region line, or an imported
library region, naming a Source no plant of the case uses, and points to that
rule; and a Load line moved among the Include lines. Its messages on a line of
the library now say so, without the full path. The five bank decks with a deck
(copper, world-fleet, imo-proposal, gulf-china, eu-feeders): 0 problems.

Then, on Colab, the same case found the next leftover at each run (bio-methanol
process lines in `regions.inc`), claimed four times to have changed the file and
ran the same deck again; and cut the LNG ship from `Orderbooks` only, which stops
on `Vessels (4) and Orderbooks (3)` (the library's Fleet block also names the
design, in a conversion-cost line a case cannot delete). Two tools since:

- `_drop.py NAME ...` takes out a fuel's plants, a region's plants or a ship
  design, and what only they used, in every file, reading the library's plant
  and process files; a fleet that loses a design is written out from the
  library's Fleet file, its per-vessel lists cut to match. On copper: bio-methanol
  out, the same numbers as built by hand; Europe out, e-ammonia out, Americas
  and bio-methanol out, the LNG ship out, and the soybean shape (52k fleet, no
  LNG, no Europe, no bio): each runs clean.
- `_check_deck.py` refuses files unchanged since a check, or a run, that failed
  (`.last_check` in the case folder): tested after a failed check, after a passed
  check and a failed run, after a fix and after a good run.

The soybean chain, Colab simulated on Haiku, gfs-mid from the list: `_drop.py
methane europe methanol_bio` in one cell, then the route, ports and fleet;
one failed check (the one `_drop.py` runs, on the route still naming the 80k
ships), then clean: 72 warnings (the 52k class's speed curves), 0 errors,
2,838 kt in 2026, 2,573 in 2050, 150 ships on fuel oil; `gfs-mid` added clean.
`_drop.py` now says a problem in a file still to change is for that change.

### The local start-up prompt

The prompt of *Running this session locally*, base case first, on Haiku with its
file tools:

- copper, a Chilean carbon price of its own: `--policy none`, then the file
  added with `--file`, clean at the first run; 4,296 kt in 2050, as the Colab
  test of the same policy;
- copper as the notebook gives it: Session 1's numbers exactly, but the EU rules
  written as a file of its own, since point 3 read "a policy of my own" as
  covering them. Point 3 now names both routes (`_add_policy.py <policy>` for a
  ready-made one, `--file` for any other) and comes after the case sheet. Again:
  `_add_policy.py eu-rules --ports rotterdam`, clean; this time the person,
  accepting every suggestion, held the fleet at 300 ships, so 2,131 kt in 2050
  (3,444 with Session 1's trade growth).

building-a-deck.md's one-deck rule now says the same as both start-up prompts:
the base case without policy first, then the Policy line.

### Testing the regulation guide

The four IMO files carry their own reference: hand a fresh assistant the *What the
proposal sets, as entered* lines of one file as the policy text, with the IMO deck
as the base, and compare its run with the shipped file's
(`python docs/notebooks/notebook_5/_compare_runs.py BUILT.parquet REFERENCE.parquet`,
PASS within 0.2 %).
