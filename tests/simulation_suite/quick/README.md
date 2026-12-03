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
effect alone. A deck that moves when its feature was not touched is a finding.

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
  retrofit windows and scrapping age.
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
| `inertia` | `set_bunkering_inertia("*", 0.6)` / `0` at both ports, under an intensity standard that steps down in 2030, with e-diesel in unlimited supply | port bunkering inertia | `port.bunker_mass` of fossil oil: 60% then 36% of the 2029 amount in 2030 and 2031 on; 22% from 2030 off |
| `scarcity` | e-diesel plants of 2,000 / 100,000 t/day, none built, shared by two fleets under a tightening intensity standard | fair-share rationing of a finite fuel supply | e-diesel `consumed_energy` capped at the supply from 2033 and split between the fleets, `regulation.remedial_units` > 0 on; none off |
| `development_limit` | producer `MaximumDevelopment` 1 / 1e6 plants a year, under a tightening intensity standard | plant development | `producer.development` 1 a year on, about 3.6 off; e-diesel `bunker_mass` grows slower and `remedial_units` appear on |
| `speed` | `AllowSpeedManagement` TRUE / FALSE, under a tightening intensity standard with e-diesel in unlimited supply | speed management | `fleet.actual_speed` falls from 16 knots in 2029 to about 13.8 by 2036 on; absent off |
| `retrofit_cap` | `set_retrofit_technology_limit` 0.01 / 1 on a technology that pays back | technology retrofit | `fleet.retrofit_technology_uptake` 0.01 a year on, 0.16 to 0.25 off; `fleet_technology_uptake` 1 by 2031 off, 0.94 by 2050 on |
| `design_choice` | LNG design may / may not be built, oil and LNG designs, 3% trade growth | newbuild design choice | `fleet.newbuilds` about 47% LNG on; oil only off |
| `conversion` | oil-to-LNG conversion lane at 10 MUSD / none; the LNG design cannot be built | fuel conversion | `fleet.fuel_conversions` 13 to 19 vessels a year in 2027-2031 on; none off |
| `announcement` | intensity standard stepping to 70 kg/GJ in 2035 active from the start / activated by an event in 2035; oil and LNG designs, 3% trade growth | expectations of future regulation | LNG share of `fleet.newbuilds` before 2035: about two thirds on, just under half off; equal from 2035 |
| `pooling` | intensity standard `Scheme` FLEXIBLE / INDIVIDUAL, half the fleet on LNG, e-diesel in unlimited supply | pooled compliance | e-diesel `bunker_mass` from 2032 on, from 2030 off, and lower to 2050; `regulation.flexibility_cost` about 381 USD/t on |
| `ties` | a twin of fossil oil at the same price at both ports; no partner | the choice between equally cheap options | all oil bunkered as `fossil_fuel_oil`; declared in swapped order, all as the twin, at the same `total_fuel_expenses` |
