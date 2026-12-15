<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: Apache-2.0
-->

# Quick decks

Small decks, each a few seconds, that each isolate one feature of the model.
Where a feature can be switched off, it comes as a pair, `<feature>_on` and
`<feature>_off`, that differ only in the deck's `switch.inc`; everything else,
including what the feature needs to act (a regulation, a green fuel, a second
design), is shared. When the model changes, the `_off` deck of a feature the
change did not touch should not move, and the `_on` deck shows the feature's
effect alone. A deck that moves when its feature was not touched is a finding,
unless only a tie moved: where the bunkering has several solutions of the same
cost, such as a fuel of one price split between the two ports, the one
returned can change with any change to the model
([Equally cheap solutions](../../../docs/reference_manual/bunker_options.md#equally-cheap-solutions)).
A claim below that rests on a tie names it as one.

The end of the look-ahead comes as a family of four, `horizon_00`,
`horizon_05`, `horizon_10` and `horizon_25`, that differ only in their
`dates.inc`, the years their grid runs past the `EndDate` they share. The
report contrasts `_on` and `_off` pairs alone: it compares each member with
its own run on the other side, never with the other members, which their
headers and row below compare instead.

- `<deck>/<deck>.nav` is a deck; its header says what it isolates, what its
  partner differs in and which result shows the feature working.
- `0_includes/` is not a deck. `base.inc` is the base every deck shares: the
  library's 15,000 TEU oil container vessel, 100 of them, on one liner route
  between `port_global` and `port_europe`, fossil oil at the library's
  forecast price, no regulation, no technology, no speed management, and
  `AllowTechnologyApproximation = FALSE`. The other includes are the feature
  layers the decks share.
- Every deck runs yearly from 2026 to 2050 (`DefaultTimeStepYearly`), long
  enough for a regulation to tighten, plants to be built and vessels to reach
  retrofit windows and scrapping age. The `horizon` decks report to 2050 too,
  and add yearly `Date`s after it to look ahead over.
- Every deck reads the fossil oil price through `%OIL_PRICE_FACTOR%`, a
  multiplier on `fossil_fuel_oil_price_global`, so a run must set it:

  ```
  .venv/bin/navigate tests/simulation_suite/quick/plain/plain.nav -d ./assumptions --set OIL_PRICE_FACTOR=1
  ```

The indicators read the results file (`kind.attribute`), with today's values
on HiGHS.

| Deck or pair | Isolates (on / off) | Feature | Indicator |
|---|---|---|---|
| `plain` | the base alone | everything every deck shares | runs; moves only with a change to what all decks share |
| `scarcity` | e-diesel plants of 2,000 / 100,000 t/day, none built, shared by two fleets under a tightening intensity standard | a fuel market rationing a finite supply | e-diesel `consumed_energy` capped at the supply from 2033, not split in proportion but the 8,000 TEU fleet's first, all of it from 2037, and `regulation.remedial_units` > 0 on; none off |
| `merit_order` | e-diesel from a cheap and a dear plant type, 1,500 and 2,100 t/day, none built, under a tightening intensity standard; no partner | a fuel's price set by the plants in use and by scarcity | e-diesel `port.bunker_price` a tie up to 2,041 USD/t to 2029, while no vessel buys it; 2,041 in 2030-2033, 3,181 from 2034, 4,435 from 2040; `global.bunker_mass` held at both types' production from 2040 |
| `port_limit` | `set_bunkering_limit` 500,000 t/year / `INF` on e-diesel at `port_europe`, ample e-diesel, 200 USD/t handling at `port_global` | a port's bunkering limit | on, from 2034: `port_europe` e-diesel `bunker_mass` at the limit, the rest at `port_global`, and its `bunker_price` 2,241 USD/t, 200 above off's 2,041 |
| `substitutes` | FAME, cheaper per GJ, its producer's EPC sector held at one plant's capital a year, beside e-diesel free to grow, under a tightening intensity standard; no partner | producers' mix on two substitute fuels | `producer.development` of `epc_fame` 1 a year from 2027, ahead of the need from 2030, `epc_diesel` 1 a year from 2036; all of both bunkered, so each `bunker_price` a tie, today e-diesel's 2,041 USD/t and FAME's 1,594 to 2035, then e-diesel's per GJ, 1,773 |
| `development_limit` | the producer's EPC sector held at one plant's capital a year (margin 0, no growth or decay) / no sector, under a tightening intensity standard | plant development | `producer.development` 1 a year on, about 3.6 off; e-diesel `bunker_mass` grows slower and `remedial_units` appear on |
| `order_ahead` | intensity standard stepping to 70 kg/GJ in 2035 active from the start / activated by an event in 2035, e-diesel plants of round costs taking three years to deliver | producers ordering ahead of a foreseen need | `producer.development` 23.4 plants in 2032 on, delivered as the standard steps; 25.6 in 2035 off, with `regulation.remedial_units` in 2035-2037 |
| `order_cheaper_later` | the plant's CAPEX halving from 2030 to 2040 / flat, under a tightening intensity standard | the timing of orders as plants get cheaper | `producer.development` 3.25 a year from 2028 on and off; `plant.investment_cost` from 700 USD/t to 550 by 2040 on, 700 off |
| `feed_limit_rise` | biogenic CO2 for the plants limited to 0, 1, 2 and 3 Mt a year from 2026, 2030, 2035 and 2040 / unlimited, under a tightening intensity standard | a feed limit on the plants ordered | on, e-diesel `global.bunker_mass` held at 312.5, 625 and 937.5 kt a year from 2033, 2035 and 2040, `producer.development` 8.56 in 2032 and 2037, `remedial_units` and `bunker_price` 4,435 USD/t where short; off, 3.25 plants a year |
| `site_tiers` | sites for ten plants at the plant's own CAPEX and ten at 1.2 times it, then any number at 1.5 times it, on one e-diesel type / unlimited sites at its own CAPEX, beside a type 25% dearer in capital, under a tightening intensity standard | a plant type's cost staircase and the move to another type | `plant.site_capex_factor` of `plant_ediesel` 1 to 2029, 1.2 in 2030-2032 and 1.5 from 2033, when `plant_ediesel_dear` takes the orders; its `instantaneous_cost` 730 USD/t in 2036-2049, 700 off; `producer.development` and the tie of `port.bunker_price` as off |
| `order_slots` | one plant's capital a year of EPC capacity, held constant, for three types alike but for a lead time of 3, 3 and 1 years, under a tightening intensity standard; no partner | which plant type takes the producer's limited orders | `producer.development` 1 a year; e-diesel `global.bunker_mass` 73 kt in 2030, the 2027 slot's three-year plant and the 2029 slot's one-year plant, then 36.5 kt more a year; `bunker_price` 4,435 USD/t from 2031 |
| `epc_sector` | an EPC sector at the testing rates from 800 MUSD a year / none, for e-diesel plants of round costs, under a tightening intensity standard | the EPC sector's capacity, investment and slot price | on: `producer.epc_utilization` 0.46 in 2027, 0.8 from 2028 to 2045; `producer.epc_slot_price` 0.009 in 2027, then 0.046 or 0.054 to 2044, the two ends of the range around 0.05 that use on a tier's edge leaves the dual; `producer.epc_capacity` 889.7 MUSD a year from 2028 to 2044, the sector investing 175 MUSD in 2027 and 62 MUSD a year after; `producer.development` as off to 2044, then 3.50, 4.07 and 3.87 in 2045-2047 against off's 3.25, 3.25 and 4.94, the same plants brought forward from the last year that orders. Off equals `order_cheaper_later_off` |
| `epc_slump` | the standard paused at 70 kg/GJ from 2034 to 2042, an EPC sector at the testing rates from 800 MUSD a year; no partner | an idle EPC sector: capacity lost, a slot price below zero | `producer.development` 0 in 2032-2036; `producer.epc_capacity` lost at 20% a year while idle, 836 MUSD a year in 2032 to 430 in 2035; `producer.epc_slot_price` below 0 in 2032-2038, least -0.038 in 2036; the sector invests from 2034, ahead of the orders, which come forward into the slump from 2037, 0.47 plants, to 3.54 in 2040 |
| `epc_uneven_steps` | `epc_sector_on` on Dates one, two and four years apart; no partner | the EPC sector on steps longer than a year | `producer.development` 3.25 a year from 2034 to 2044, as on a yearly grid; `producer.epc_capacity` 889.7 MUSD a year from 2036 to 2044, the sector investing 58.9 MUSD a year over each two-year step against 62.3 on a yearly grid, as two years' decay at use 0.8 takes 13.25% of capacity; `producer.epc_utilization` 0.46 in 2027, 0.73 in 2029, 0.9 in 2030, 0.7 in 2034, then 0.8 |
| `horizon_00`, `_05`, `_10`, `_25` | the `Date` grid running 0 / 5 / 10 / 25 years past `EndDate` 2050, with e-diesel plants of round costs taking three years to deliver, one ship design living 25 years and 3% trade growth, under an intensity standard that tightens on past 2050 to 0 in 2065 | the end of the look-ahead, which has no tail | `producer.development` 9.87 plants in 2046 and 12.26 in 2047 in all; in 2048-2050 9.02, 9.44 and 9.87 from `horizon_05` on, 0 in `horizon_00`, whose plants ordered then would be delivered after its last `Date` and have no column; `vessel.investment_freight_rate` below `horizon_25`'s from the first newbuild whose 25 years reach past the grid, whose valuation holds the last `Date`'s expenses for those years: `horizon_00` from 2027, 10.6-10.8% in 2048-2050, where it holds the near years' tie-priced e-diesel for a ship's whole life, so the size rests on the tie; `horizon_05` from 2032, at most 0.37%; `horizon_10` from 2037, at most 0.13%, in 2050; e-diesel `port.bunker_price` a tie, today 503 USD/t, in all; every other result equal to the bit in all four |
| `speed` | `AllowSpeedManagement` TRUE / FALSE, under a tightening intensity standard with e-diesel in unlimited supply | speed management | `fleet.actual_speed` on: 16 knots in 2027, a tie between 16 and the load table's 15.5 in 2028-2029, as the route's speed leaves the calibrated cost of a ship-year no slack, and 15.5 in 2030-2031, before the standard binds; from 2032, as the standard makes the fuel dearer, down to about 13.3 by 2038; absent off |
| `speed_supply_step` | `AllowSpeedManagement` TRUE / FALSE on the base fleet, with the scarce e-diesel of `scarcity_on` shared by two fleets under a tightening intensity standard | speed management where a fuel's supply binds | `fleet.actual_speed` of the base fleet on: 16 knots in 2027, a tie between 16 and 15.5 in 2028-2029 as in `speed`, 15.5 in 2030-2031, then half a knot a year down to about 13.3 from 2036, never rising; e-diesel `port.bunker_price` a tie up to 2,041 USD/t to 2029, while no vessel buys it, 2,041 in 2030-2032, 4,435 from 2033, on and off |
| `speed_orders` | `AllowSpeedManagement` TRUE / FALSE, with e-diesel from plants of round costs taking three years to deliver, under a tightening intensity standard | the speed producers foresee when they order | `fleet.actual_speed` on: 15.5 knots in 2030-2043, 15 in 2044, 14.5 from 2045; `producer.development` 3.1 plants a year in 2029-2040, then 1.27 in 2041 and 1.02 in 2042, with `regulation.remedial_units` of 8,800 tCO2e and e-diesel `port.bunker_price` 4,435 USD/t in 2044 alone: the limit the manual states under `AllowSpeedManagement`, a foreseen year held to the year before by its speed over its work, not over its time, so a change that removes those remedial units without holding a foreseen year's speed over its time is a finding; off, `producer.development` 3.25 plants a year from 2028 and no `remedial_units` |
| `speed_uncalibrated` | `speed_on` with `RouteSpeedOptimal` FALSE and `MaximumSpeedChange` `INF`; no partner | speed management toward its cost optimum | `fleet.actual_speed` 15.66 knots in 2027, the speed offered next to the load table's 15.5, to 2029; then down to 13.55 by 2033 and about 13.3 from 2037 |
| `speed_transport_measure` | the base vessel on a tramp route whose sailing conditions differ in utilization, with speed management as in `speed_uncalibrated`, under a standard per nominal cargo-mile at `port_europe` that e-diesel is blended in to meet; no partner | speed management where the allowance of the same work differs between speeds | `fleet.actual_speed` 14.42 knots from 2027 to 2046, then 14.27 in 2047 and 14.16 from 2048; `regulation.vessel_compliance` at the threshold every year; e-diesel `global.bunker_mass` from about 18,000 t in 2027 to 606,000 t in 2050 |
| `technology_speed` | `AllowSpeedManagement` TRUE / FALSE on the base fleet with the nine technologies of the library's 15,000 TEU fleet, under a tightening intensity standard with e-diesel in unlimited supply | the energy a fleet whose technology mix changes books at the last expected bunkering's mixes and speeds | `fleet.actual_speed` on: 16 knots in 2027, 16.5 in 2028-2030, 13.26 from 2039; `vessel.booking_error` 0 off, and on in every year but 2029-2030, at most 409 GJ/year, under 0.1% of the vessel's energy; `vessel.booking_window` from 2027 in both, at most 30,600 GJ/year on; `vessel.overburned_energy` 0 in both |
| `technology_approximation` | `AllowTechnologyApproximation` TRUE / FALSE on a speed-managed 8,000 TEU fleet without technologies beside the base fleet with the nine | a fleet's energy at the technology ratio of the fleets that retrofit, with speed bins | the 8,000 TEU fleet's `energy_sea` / `operational_energy_sea` the base fleet's on (propulsion 0.961 in 2026 to 0.725 by 2050), 1 off; its booking series 0 in both, the base fleet's as in `technology_speed_on` |
| `power_transfer` | an invented shaft generator on half the speed-managed base fleet transferring 9 MW at full propulsion load / nothing | a power transfer between energy demand types | `vessel.energy_sea` ELECTRICAL 35,236.2 GJ/year in 2026 on, 67,845.6 off; `vessel.booking_window` ELECTRICAL from 2029 on, at most 4,542 GJ/year, none off; `vessel.booking_error` 0 in both |
| `retrofit_cap` | `set_retrofit_technology_limit` 0.01 / 1 on a technology that pays back | technology retrofit | `fleet.retrofit_technology_uptake` 0.01 a year on, 0.16 to 0.25 off; `fleet_technology_uptake` 1 by 2031 off, 0.94 by 2050 on |
| `design_choice` | LNG design may / may not be built, oil and LNG designs, 3% trade growth | newbuild design choice | `fleet.newbuilds` about 47% LNG on; oil only off |
| `conversion` | oil-to-LNG conversion lane at 10 MUSD / none; the LNG design cannot be built | fuel conversion | `fleet.fuel_conversions` 13 to 19 vessels a year in 2027-2031 on; none off |
| `announcement` | intensity standard stepping to 70 kg/GJ in 2035 active from the start / activated by an event in 2035; oil and LNG designs, 3% trade growth | expectations of future regulation | LNG share of `fleet.newbuilds` before 2035: about two thirds on, just under half off; equal from 2035 |
| `pooling` | intensity standard `Scheme` FLEXIBLE / INDIVIDUAL, half the fleet on LNG, e-diesel in unlimited supply | pooled compliance | e-diesel `bunker_mass` from 2032 on, from 2030 off, and lower to 2050; `regulation.flexibility_cost` about 381 USD/t on |
| `ties` | a twin of fossil oil at the same price at both ports; no partner | the choice between equally cheap options | how the oil splits between the two fuels and the two ports is a tie, today all `fossil_fuel_oil` at `port_global`; the two fuels' `global.bunker_mass` together and `total_fuel_expenses` do not depend on it |
