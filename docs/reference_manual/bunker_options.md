<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# BunkerOptions

The `BunkerOptions` general node provides configurations for the bunkering model.
It sets the solver and the tolerance that guide how the model operates, and the dates the expected bunkering looks ahead over.

Example:

```python
BunkerOptions {
    Solver = HIGHS
    SolutionTolerance = 1e-6
    AnnualAnticipation = 5
    AnticipationPeriod = 5
}
```

## Equally cheap solutions

A bunkering problem often has several solutions of the same cost, such as a fuel that costs the same at both ports of a route. Navigate returns the one the solver ends at. The total cost is the same in each of them, and so is every result a tie does not touch. A tie touches these results, and the decisions of later time steps that read them:

- How a vessel splits a fuel among the ports of its route that sell it at the same price: it may bunker 100 t at one port and none at the other, or 50 t at each. The total it bunkers is the same either way. What a port's [bunkering limit](port.md#set_bunkering_limit) leaves spare follows the split, and a fleet converts vessels to a fuel only as far as the ports it calls at have the fuel spare ([set\_conversion\_limit](fleet.md#set_conversion_limit)), so the split can change how many of its ships convert.
- The price of a fuel from producers that no vessel buys, or that the vessels buy exactly all of, which can lie anywhere between two values ([Port](port.md#fuels-on-sale-and-their-prices)): a fuel no vessel buys, for example, anywhere from what a first ton would save a vessel up to the operating cost of the cheapest plants. The premium of a bunkering limit the vessels reach exactly can lie between two values in the same way, and where two limits bind only together, either can carry the price. The price of a [Regulation](regulation.md) threshold the vessels meet exactly can likewise lie between two values. The fleets read these prices: in the fuel expenses their choice of newbuilds and conversions weighs, in the energy prices technology installation weighs, and in the calibration of [RouteSpeedOptimal](fleet.md#routespeedoptimal).
- Which vessel types bunker a fuel in short supply that they value alike. One of them may take all of it and another none; the fuel is not split in proportion to their needs.
- How a cut in emissions is split among the vessel types of a binding `FLEXIBLE` `Regulation` that could each make it at the same cost. The pool's emissions are the same, but the `flexibility_units` and `surplus_units`, and each vessel type's flexibility expenses and surplus revenue, follow the split, and two identical vessel types can get different ones.
- Which of two speeds of the same cost a vessel type sails under speed management, or which mix of them, such as the route's speed and the next speed of its load tables once [RouteSpeedOptimal](fleet.md#routespeedoptimal) has calibrated, until a price changes. The fleet is sized for the speed returned.
- Where a vessel can burn two fuels alike, at the same price and counted the same by its regulations, such as a fuel and a copy of it: how much of each it bunkers and burns, and on which leg, at which port and in which converter.
- Which of a producer's plant types, or of the time steps it can order at, takes the plants foreseen where they pay alike ([Producer](producer.md)), and with it which plants the producer orders at the current time step. Where the vessels would pay for a new plant over the years it runs but not in one year more than in another, its expected prices in those years can likewise lie between two values.

Whether two solutions are equally cheap is judged within the [SolutionTolerance](#solutiontolerance), relative to the largest cost in the bunkering problem. Which of them is returned can differ between solver backends (HiGHS, Gurobi), their versions, the [SolverMethod](#solvermethod), and the order in which the deck declares its nodes. The same deck run again on the same machine and installation, with the same settings, returns the same results, unless `SolverMethod` is `NON_DETERMINISTIC` on Gurobi.

## Attributes

### Solver

This attribute selects the solver backend for the bunker algorithm. AUTOMATIC uses Gurobi when a full license is available and HiGHS otherwise, also with a size-limited license, such as the one installed with `pip install gurobipy`, which stops a run at a bunkering problem above its limit of 2,000 constraints or variables. GUROBI uses Gurobi with any license, a size-limited one included, and falls back to HiGHS, with a warning, when no Gurobi license is available. HIGHS uses HiGHS without trying Gurobi. It can also be set from the command line with `--solver`, which accepts lowercase values (`auto`, `gurobi`, `highs`) and takes precedence over the deck setting.

* **Data type**: `ID`
* **Legal values**: [SolverBackendID](appendix_ids.md#solverbackendid)
* **Default**: AUTOMATIC

### SolverMethod

This attribute selects the LP solution method. It is passed to Gurobi as its `Method` parameter; the HiGHS backend ignores it. It changes how fast a bunkering problem is solved, and it can change which of [equally cheap solutions](#equally-cheap-solutions) is returned.

* **Data type**: `ID`
* **Legal values**: [SolverMethodID](appendix_ids.md#solvermethodid)
* **Default**: DETERMINISTIC

### SolutionTolerance

This attribute sets the tolerance of the solution for the bunker algorithm. The SolutionTolerance defines the lower tolerance for what to consider in results, i.e., if a vessel bunkers a fuel in an amount smaller than the SolutionTolerance, it is rounded to 0 and thus not brought into reports and plots. A vessel's remedial units, or a pool's, smaller than the SolutionTolerance likewise count as none, and the `Regulation` as complied with. On costs it is relative: a difference in cost per unit counts as none where it is below the SolutionTolerance times a 16,000th to a 33,000th of the largest cost per unit in the bunkering problem of a time step, so that it means the same in a small deck as in a large one. The problem of expected bunkering holds dates from the time step to the end of the timeline ([AnnualAnticipation](#annualanticipation)), so a year whose costs lie far below another year's has a wider tolerance against its own costs, and a costlier choice in it can count as equally cheap. The same value is passed to the LP solver as its feasibility and optimality tolerance, so it also affects how the solver converges.

* **Data type**: `Float`
* **Example value**: `1e-6`
* **Minimum value**: >0
* **Default**: 1e-6

### Threads

This attribute sets the number of threads used by the LP solver to solve the bunker algorithm.

Notice that '0' lets the solver choose the number of threads automatically. It can also be set from the command line with `--threads`, which takes precedence over the deck setting.

* **Data type**: `Integer`
* **Example value**: `2`
* **Minimum value**: 0
* **Default**: 0

### AnnualAnticipation

This attribute sets the years from each time step in which the expected bunkering holds every date of the timeline. After them it holds one date per calendar period of [AnticipationPeriod](#anticipationperiod) years. Holding fewer dates makes each time step's bunkering problem smaller and faster to solve, and its look-ahead coarser; results are still written at every date. Set it together with `AnticipationPeriod`, or neither.

For example, on a yearly timeline from 2027 to 2050 with `AnnualAnticipation = 5` and `AnticipationPeriod = 5`, the time step of 2028 holds every date from 2028 to 2032, then 2033, the first date after them in the period 2030 to 2034, then 2035, 2040, 2045 and 2050.

* **Data type**: `Integer`
* **Example value**: `5`
* **Minimum value**: 1
* **Default**: Not set. The expected bunkering holds every date from the time step on.

### AnticipationPeriod

This attribute sets the length, in years, of the calendar periods after the [AnnualAnticipation](#annualanticipation) years in which the expected bunkering holds one date. The periods are fixed in the calendar: each starts on 1 January of a year divisible by `AnticipationPeriod`, so `5` gives the periods 2030 to 2034, 2035 to 2039 and so on. A period holds the first date of the timeline in it that lies after the `AnnualAnticipation` years, and one without such a date holds none. With `1` on a yearly timeline, every date is held. Set it together with `AnnualAnticipation`, or neither.

* **Data type**: `Integer`
* **Example value**: `5`
* **Minimum value**: 1
* **Default**: Not set. The expected bunkering holds every date from the time step on.
