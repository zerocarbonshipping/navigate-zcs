<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Plant

A `Plant` node defines a fuel production plant which is part of the modeling of the available fuel supply.
Examples of plants are e-methanol plants and blue ammonia plants.

A plant type may have site tiers: bands of the capacity its plants can be built at, each at a multiple of the plant's
CAPEX ([SiteCapacity](#sitecapacity), [SiteCapexFactor](#sitecapexfactor)). The orders a producer foresees of the
type, at every step it looks ahead over, share the sites left, and the cheaper sites go to the orders they save the
most capital: the earliest, wherever the capital a plant is charged over the years it is foreseen to run does not rise
from one step's order to the next's. A site stays taken after its plant retires. The plants of the initial capacity
and the existing pipeline ([Producer](producer.md)) take none. Where every tier is finite and has no sites left, the
type can be ordered no more, and its `plant.site_capex_factor` is missing. A plant's capital is its CAPEX times the
factor of the tier it was built in, which `plant.instantaneous_cost` and `producer.plant_tied_capital` include and
`plant.investment_cost` does not ([Results file](results_file.md#plant)). Where the sites left of two plant types pay
alike, or a tier's sites save two orders alike, which of them takes them is one of the equally cheap solutions
([BunkerOptions](bunker_options.md#equally-cheap-solutions)).

Example:

```python
Plant "plant_methanol_electro" {
    Fuel = Fuel("methanol_electro")
    Process = Process("methanol_synthesis_electro")
    Region = Region("europe")
    Source = Source("grid")
    
    Capacity = Forecast("methanol_electro_plant_capacity")
    
    LeadTime = 3
    Lifetime = 20
    Uptime = 0.9
}
```


## Attributes

### Fuel 

This attribute sets the fuel that is produced by the plant.

The fuel must not belong to a liquid market (`LiquidMarket = TRUE`); see [Fuel](fuel.md#liquidmarket).

* **Data type**: `Fuel` node
* **Example value**: `Fuel("name")`
* **Default**: None. Must be provided by the user.

### Process 

This attribute sets the production process used by the plant.

* **Data type**: `Process` node
* **Example value**: `Process("name")`
* **Default**: None. Must be provided by the user.

### Region 

This attribute sets the region in which the plant is built.

* **Data type**: `Region` node
* **Example value**: `Region("name")`
* **Default**: None. Must be provided by the user.

### Source 

This attribute sets the energy source which is used to generate power for the plant.

* **Data type**: `Source` node
* **Example value**: `Source("name")`
* **Default**: None. Must be provided by the user.

### Capacity 

This attribute sets the production capacity of the plant in tons/day. `INF` is rejected.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `3000`
  + `Forecast("name")`
* **Unit**: tons / day
* **Minimum value**: >0
* **Default**: None. Must be provided by the user.

### Uptime

This attribute sets the production uptime of the plant in time/time.

The uptime scales the plant's production, and with it the costs and WTT emissions that follow the amount produced: energy, feedstock, transport and the process WTT. The process CAPEX and fixed OPEX are paid on the capacity, so a lower uptime spreads them over fewer tons, which raises the levelized cost of production where they are positive.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.95`
  + `Forecast("name")`
* **Unit**: Fraction
* **Minimum value**: >0
* **Maximum value**: 1
* **Default**: 1

### Lifetime

This attribute sets the lifetime of the plant in years.

The plant is decommissioned when it surpasses its lifetime.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example value**: `30`
* **Unit**: Years
* **Minimum value**: >0
* **Default**: 30

### LeadTime

This attribute sets the planning to production lead time of the plant in years.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `4`
  + `Forecast("name")`
* **Unit**: Years
* **Minimum value**: 0
* **Default**: 1

### CostOfCapital

This attribute sets the cost of capital used to calculate the costs associated with financing the investment (through debt and equity) as well as the discount rate used in calculating the levelized costs of production and delivery. A plant ordered by a producer pays its capital at the levelized cost of the investment alone, per ton the plant can make in each year it is in service ([Producer](producer.md)).

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.1`
  + `Forecast("name")`
* **Unit**: Fraction/year
* **Minimum value**: 0
* **Default**: 0

### SiteCapacity

This attribute sets the capacity of the sites of each site tier of the plant in tons/day, cheapest tier first: the nameplate capacity (`Capacity`) of the plants that can be built there, counted from the start of the run.

Only the last entry may be `INF`. The list must have the same length as `SiteCapexFactor`.

This attribute is only allowed in the `DEFINE` section.

* **Data type**: List of `Float`
* **Example value**: `[8000, 8000, INF]`
* **Unit**: tons / day
* **Minimum value**: >0
* **Default**: `[INF]`: no site tiers, sites without limit at the plant's own CAPEX

### SiteCapexFactor

This attribute sets the factor on the CAPEX of a plant built at the sites of each site tier, cheapest tier first. A factor may not be lower than the one before it. `INF` is rejected.

The list must have the same length as `SiteCapacity`.

This attribute is only allowed in the `DEFINE` section.

* **Data type**: List of `Float`
* **Example value**: `[1, 1.15, 1.3]`
* **Unit**: Multiple of CAPEX
* **Minimum value**: 1
* **Default**: `[1]`

## Commands

### set\_feed\_transport

This command sets the transport mode used for transporting a specific feedstock or process output to the plant.

* **Primary key type**: String (Name of feedstock or process; supports wildcards)
* **Data type**: `Transport` node
* **Example values**:
  + `"feedstock_name", Transport("name")`
  + `"process_name", Transport("name")`
* **Default**: Not set. The feed is not transported, so no transport cost or emissions accrue.

### set\_feed\_distance

This command sets the distance a given feedstock or process output is transported to the plant in nautical miles. A distance can only be assigned to a feed that is also assigned a transport with `set_feed_transport`.

* **Primary key type**: String (Name of feedstock or process; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"feedstock_name", 100`
  + `"process_name", 100`
  + `"process_name", Forecast("name")`
* **Unit**: nautical miles
* **Minimum value**: 0
* **Default**: 0 for a feed assigned a transport

### set\_fuel\_transport

This command sets the transport mode used for delivering the produced fuel to a given port. The cost and WTT emissions of the delivery are given by the transport rates of the plant's region, see `set_transport_cost` and `set_transport_wtt` on the [Region](region.md) node. Weighted by the producer's [export weights](producer.md#set_export_weight), they count in the cost of the plant's fuel in its market and in the fuel's WTT emissions.

* **Primary key type**: String (Name of port; supports wildcards)
* **Data type**: `Transport` node
* **Example value**: `"port_name", Transport("name")`
* **Default**: Not set. The fuel is not transported to the port, so no delivery cost or emissions accrue.

### set\_fuel\_distance

This command sets the distance the produced fuel is transported to a given port in nautical miles. A distance can only be assigned to a port that is also assigned a transport with `set_fuel_transport`.

* **Primary key type**: String (Name of port; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"port_name", 100`
  + `"port_name", Forecast("name")`
* **Unit**: nautical miles
* **Minimum value**: 0
* **Default**: 0 for a port assigned a transport
