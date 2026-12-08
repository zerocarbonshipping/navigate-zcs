<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Producer

A `Producer` node defines an engineering, procurement, and construction (EPC) market for fuel production and is
used to control the decisions made by actors of that market.  Examples of producers are the global EPC market
for large scale methanol, ammonia, methane, and diesel plants and regional markets for bio-methane plants.

A producer orders plants for the fuel its market would buy from them at a price that pays for them. Each time step
the model foresees the fleets' bunkering of every year up to the last `Date`, with the vessels at every port selling a
fuel from producers buying it from one market ([Port](port.md#fuels-on-sale-and-their-prices)). In each year ahead,
that market offers the fuel of the plants in service and in the pipeline, at what they take to run, and of the plants
the producers can order by then. The same foresight decides which plants each producer orders at each step ahead: a
plant is ordered where what its fuel sells for, less what it takes to run, over the years it runs up to the last
`Date`, pays for its capital in those years ([CostOfCapital](plant.md#costofcapital)), later years discounted at the
`DiscountRate` ([ModelDefinition](model_definition.md#discountrate)). The capital is charged for each year the plant
is in service, so the years after the last `Date` neither pay for a plant nor charge it. A plant takes its operating
costs, its fixed costs included, only in the years it produces, as a plant in service does.

Each step a producer orders at most the plants its `MaximumDevelopment` allows over the step, for all its plant types
together, and only those that its feed limits ([set\_feed\_limit](#set_feed_limit)) leave room for while they run.
Of the orders foreseen, a producer commits those of the current time step to its pipeline; the later steps' orders
are foreseen again at each step. Where plant types of a producer, or the steps they could be ordered at, pay alike,
which of them takes the orders is one of the equally cheap solutions
([BunkerOptions](bunker_options.md#equally-cheap-solutions)).

As the plants foreseen stay within the producers' `MaximumDevelopment` and feed limits, these limits also bound the
supply the fleets expect in the years ahead, and with it the fuel prices they plan their newbuilds and conversions on.

Example:

```python
Producer "engineering_procurement_construction" {
    Plants = [Plant("plant_methane_electro"), Plant("plant_ammonia_blue")]

    FuelSensitivity = 1.25
    VariantSensitivity = 0.5
}
```

## Attributes

### Plants 

This attribute defines a list of plant types that can be built.

All 'Plants' must be unique, i.e., a plant cannot be duplicated in the input list. A Plant node belongs to one producer: a deck in which two producers list the same Plant node is rejected when it is read.

* **Data type**: List of `Plant` nodes
* **Example values**:
  + `[Plant("name1"), Plant("name2")]`
  + `[Plant("*")]`
* **Default**: None. Must be provided by the user.

### MinimumOfftakeDuration

This attribute sets the minimum offtake duration required for building new plants: the producer orders no more plants of a type than the demand for its new plants of the fuel keeps busy in every year of this duration from their delivery. The duration is rounded up to whole years, so a duration under one year counts as one year.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `7`
  + `Forecast("name")`
* **Unit**: Years
* **Minimum value**: >0
* **Default**: 1

### FuelSensitivity

Set how strongly the split between plants producing different fuel pathways responds to the demand for the producer's new plants of each fuel (see the introduction), over the operating years of a plant ordered now.

The value is an odds ratio against a 10% increase: a pathway whose demand is 10% higher receives this many times the odds of an otherwise identical pathway. For example `1.25` means a 10%-higher demand gives 1.25 times the odds, and `1` means no preference. Demand is higher-is-better, so use a value above `1`.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `1.25`
  + `Forecast("name")`
* **Minimum value**: >0
* **Default**: None. Must be provided by the user.

### VariantSensitivity

Set how strongly the split between plants producing the same fuel responds to the levelized cost of fuel (LCoF).

The value is an odds ratio against a 10% increase: a plant whose LCoF is 10% higher receives this many times the odds of an otherwise identical plant. For example `0.5` means a 10%-higher LCoF halves the odds, and `1` means no preference. LCoF is lower-is-better, so use a value below `1`.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.5`
  + `Forecast("name")`
* **Minimum value**: >0
* **Default**: None. Must be provided by the user.

### InitialCapacity

This attribute sets the list of initial capacity for each plant type in tons/day.

The list must have the same length as the list of plants.

* **Data type**: List of `Float` and/or `Variable` nodes
* **Example value**: `[500, 0]`
* **Unit**: tons/day
* **Minimum value**: 0
* **Default**: 0 for every plant

### InitialAgeDistribution

This attribute sets the initial age distribution of each plant type.

The list must have a length corresponding to the number of plant types. Each entry is either a Curve reference (where the Curve's x-values are ages in increasing order and y-values are the corresponding fractions) or a number for plant types with no custom distribution. `0`, any other number, or leaving the attribute unset all give a uniform age spread over the plant's lifetime. The Curve's values must be finite, and its ages and fractions must not be negative.

* **Data type**: List of `Float` and/or `Curve` nodes
* **Example value**: `[Curve("age_dist_1"), 0, Curve("age_dist_3")]`
* **Minimum value**: 0
* **Default**: Not set. Every plant type gets a uniform age spread over its lifetime.

### MaximumDevelopment

This attribute sets the maximum number of plants the producer can order per year. The limit applies in every time step, whatever its length: a step orders at most this number times the step's length in years. It also bounds the plants the producer is foreseen to order at each step ahead (see the introduction).

If an unconstrained scenario is required, assign a value far above any development the demand could call for, such as `1e6`; `INF` is rejected.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `10`
  + `Forecast("name")`
* **Unit**: Plants/year
* **Minimum value**: 0
* **Default**: None. Must be provided by the user.

## Commands

### set\_existing\_pipeline

This command sets an existing pipeline for a given plant, used for determining the new plants from the pipeline. The forecast gives the cumulative capacity committed up to each delivery date.

The pipeline forecast must be finite and non-strictly increasing. This command is only allowed in the `DEFINE` section.

* **Primary key type**: String (Plant name; supports wildcards)
* **Data type**: `Forecast`
* **Example value**: `"plant_name", Forecast("name")`
* **Unit**: tons/day
* **Minimum value**: 0
* **Default**: Not set. The plant has no committed pipeline.

### set\_allow\_plant

This command sets a boolean flag for a given plant from the list of plants whether it is allowed or not.

* **Primary key type**: String (Plant name; supports wildcards)
* **Data type**: `Boolean`
* **Example values**:
  + `"plant_name", TRUE`
  + `"plant_name", FALSE`
* **Default**: TRUE

### set\_feed\_limit

This command sets a limit on the amount of feed (feedstock or process output) available to the producer in tons/year. A plant uses its feed in every year it is in service, whether it produces or not, and the producer orders no plant using the feed beyond what the plants in service and in the pipeline leave of the limit in the years it would run (see the introduction). `INF` means no limit.

* **Primary key type**: String (Feedstock or Process name; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"feedstock_name", 1e6`
  + `"feedstock_name", Forecast("name")`
* **Unit**: tons / year
* **Minimum value**: 0
* **Default**: Not set. The feed is unlimited, as with `INF`.

### set\_export\_weight

This command sets the relative weight of a given port in the producer's deliveries of its fuel.

The weights of the ports that allow a fuel are normalized to sum to one in every time-step, giving each port its share of the deliveries, so a weight is a share only when the weights assigned across those ports already sum to one. Assigning `0.5` to one of three ports, and nothing to the other two, therefore gives that port the whole share, not half of it. If none of them carries a positive weight, they share equally. A port that does not allow bunkering a fuel has no share of it.

A port with a share sells the producer's fuel; a port without one does not, unless another producer delivers the fuel there ([Port](port.md#fuels-on-sale-and-their-prices)). The shares do not decide how much of the fuel the vessels bunker at each port, as the vessels at every port selling a fuel buy from one market. They weigh the cost and WTT emissions of delivering the producer's fuel to each port ([set\_fuel\_transport](plant.md#set_fuel_transport)) into the average a ton of it carries, which counts in its cost in the market and in the fuel's WTT emissions.

* **Primary key type**: String (Port name; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"port_name", 0.2`
  + `"port_name", Forecast("name")`
* **Unit**: Relative weight
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 0. Where none of the ports allowing a fuel is weighted, they share equally.
