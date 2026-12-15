<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Port

A `Port` node defines a port in which a vessel can bunker fuel. Port nodes are often defined as a region in
which the vessel is operating. Examples of ports are Rotterdam (if used specifically) and Asia
(if used regionally). A port participates in the simulation only when a `Route`'s `Ports` lists it; an
unrouted port is removed (see [Unreachable nodes](dsl_reference.md#unreachable-nodes)).

Example:

```python
Port "asia" {
    ShorePowerPrice = 80
    ShorePowerAvailability = 0.8
    
    set_fuel_price("low_sulfur_fuel_oil", 250)
    set_fuel_wtt("low_sulfur_fuel_oil", "carbon_dioxide", 0.62)
}
```

## Fuels on sale and their prices

A port sells a fuel it allows ([set\_allow\_bunkering](#set_allow_bunkering)): a liquid-market fuel ([LiquidMarket](fuel.md#liquidmarket)) at the price the port sets for it ([set\_fuel\_price](#set_fuel_price)), and a fuel from producers only where a producer delivers that fuel to the port, which its [export weights](producer.md#set_export_weight) decide.

The vessels at every port selling a fuel from producers buy it from one market, which all the plants in service making the fuel supply, whichever ports the vessels call at. A plant in service offers its fuel at its operating cost: what a ton takes to make and deliver once the plant is built, its capital left out. The cost is the one expected when the plant was ordered, year by year for making the fuel and as the average over the plant's lifetime for delivering it: an event that changes a price afterwards reaches the plants ordered from then on. The fuel's price in a year is:

- while some of the supply is left unsold, the operating cost of the dearest plants in use;
- where the vessels use up the supply and would buy more, what a ton would save the next vessel to buy it, on its other fuels and on the regulations, less the handling cost and the levies that vessel pays on the ton at its port. This can be far above any plant's cost;
- where no vessel buys the fuel, anywhere from what its first ton would save a vessel, less the same handling cost and levies, up to the operating cost of the cheapest plants, and not below 0, as where no vessel can burn the fuel.

Where the vessels buy exactly what the plants in use make, the price lies anywhere from the operating cost of the dearest of them up to the cost of the next plants or, where none are left, what a ton more would save the next vessel to buy it. Where the price can lie anywhere between two values, the run returns one of them ([Equally cheap solutions](bunker_options.md#equally-cheap-solutions)).

A vessel pays the fuel's price plus the port's [handling cost](#set_handling_cost) and, where the port's [bunkering limit](#set_bunkering_limit) on the fuel binds, the limit's premium: what a ton more of the limit would be worth to the vessels bunkering there. The levies come on top. The same holds for a liquid-market fuel, whose price is the port's own. The results file records this bunker price, levies excluded, as `port.bunker_price`.

The fleets and the producers decide on the prices they expect in the years ahead. In those years, the market of a fuel from producers also holds the plants the producers can still order and have in service then, within their [feed limits](producer.md#set_feed_limit) and, where they have one, their [EPC sector](producer.md#epc-sector) ([Producer](producer.md)). Where new plants supply the fuel, the expected prices over the years a new plant runs pay for its capital as well as for running it, and they rise further only where the producers could not order plants early enough or lack the feed for them. How that capital spreads over the years can differ from one solution to another where the vessels would pay for it in any of them ([Equally cheap solutions](bunker_options.md#equally-cheap-solutions)).

## Attributes

### ShorePowerPrice

This attribute sets the price of shore power electricity in the port in currency/MWh. It is converted internally to currency/GJ for consistency with the energy model.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `80`
  + `Forecast("name")`
* **Unit**: currency/MWh
* **Minimum value**: 0
* **Default**: 0

### ShorePowerAvailability

This attribute sets the fraction of the time in port during which a shore power connection is available. A value of 0 means shore power is not available in the port. A vessel's shore power use in the port is capped at this share of its time in port, times the lesser of the combined `ShorePowerCapacity` of the technologies a vessel carries and its electrical load in port with them, averaged over the vessels by the technologies they carry.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.8`
  + `Forecast("name")`
* **Unit**: Fraction
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 0

## Commands

### set\_allow\_bunkering

This command sets whether it is allowed to bunker a specific fuel in the port.

A port that does not allow a fuel does not sell it: a producer's export weights for the fuel are shared among the ports that allow it ([set\_export\_weight](producer.md#set_export_weight)).

* **Primary key type**: String (Fuel name; supports wildcards)
* **Data type**: `Boolean`
* **Example values**:
  + `"fuel_name", TRUE`
  + `"fuel_name", FALSE`
* **Default**: TRUE

### set\_handling\_cost

This command sets the costs related to storage and the service of bunkering of a specific fuel in the port in currency/ton. It is part of the bunker price at the port (see [Fuels on sale and their prices](#fuels-on-sale-and-their-prices)).

* **Primary key type**: String (Fuel name; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"fuel_name", 50`
  + `"fuel_name", Forecast("name")`
* **Unit**: currency/ton
* **Minimum value**: 0
* **Default**: 0

### set\_bunkering\_limit

This command sets a limitation for the amount of fuel that can be bunkered in the port in tons/year.

The limit holds what all vessels bunker of the fuel at the port together, whether the fuel is from producers or a liquid-market fuel. Where it binds, the fuel costs the vessels bunkering there more than the fuel's price: by the most a ton more of the limit would be worth to them (see [Fuels on sale and their prices](#fuels-on-sale-and-their-prices)). The vessels then bunker the rest of what they want elsewhere, of the same fuel at other ports or of another fuel, and a fuel from producers that the limit keeps from the port is left for the other ports selling it. `INF` means no limit.

* **Primary key type**: String (Fuel name; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"fuel_name", 1e6`
  + `"fuel_name", Forecast("name")`
* **Unit**: tons/year
* **Minimum value**: 0
* **Default**: Not set. Bunkering of the fuel is unlimited, as with `INF`.

### set\_fuel\_price

This command sets the price of a liquid-market fuel in the port in currency/ton.

A liquid-market fuel has no production, so this is its only price. A fuel from producers is priced by its market (see [Fuels on sale and their prices](#fuels-on-sale-and-their-prices)): setting a price for it is an error, as is a wildcard that matches it. Mark the fuel as a liquid-market fuel ([LiquidMarket](fuel.md#liquidmarket)) to price it here instead.

* **Primary key type**: String (Fuel name; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"fuel_name", 600`
  + `"fuel_name", Forecast("name")`
* **Unit**: currency/ton
* **Minimum value**: 0
* **Default**: 0

### set\_fuel\_wtt

This command sets the WTT emissions of a specific fuel and emission in the port in ton emission/ton fuel.

Where it is set, it takes the place at this port of the WTT emissions of a fuel from producers. Without it, a ton of such a fuel carries the same WTT emissions at every port selling it: the average over the plants producing it, weighted by what they produce, of their production emissions and of the delivery of their producer's fuel by its [export weights](producer.md#set_export_weight). A liquid-market fuel has no production, so this is its only WTT.

It is also the WTT that regulations and levies assume for the fuel bunkered at this port, unless the policy sets its own with its `set_fuel_wtt` ([Levy](levy.md#set_fuel_wtt), [Regulation](regulation.md#set_fuel_wtt)).

* **Primary key type**: String (Fuel name; supports wildcards)
* **Secondary key type**: String (Emission name; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"fuel_name", "emission_name", 600`
  + `"fuel_name", "emission_name", Forecast("name")`
* **Unit**: ton emission / ton fuel
* **Default**: Not set. A fuel from producers carries the WTT emissions of its plants; for a liquid-market fuel they are 0.

### set\_shore\_power\_wtt

This command sets the WTT (Well-to-Tank) emissions of the shore power grid electricity for a specific emission in the port in ton emission/MWh. It is converted internally to ton emission/GJ. The grid emits upstream of the vessel, so regulations and levies count these emissions as WTT: one with `Scope = TTW` counts none of them.

* **Primary key type**: String (Emission name; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"emission_name", 0.18`
  + `"emission_name", Forecast("name")`
* **Unit**: ton emission/MWh
* **Minimum value**: 0
* **Default**: 0
