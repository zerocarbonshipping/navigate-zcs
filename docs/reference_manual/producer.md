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

Each step a producer orders only the plants that its feed limits ([set\_feed\_limit](#set_feed_limit)) leave room
for while they run, of a plant type with site tiers only as many as its sites left allow ([Plant](plant.md)), and,
where it has an EPC sector, only as many as the sector can build ([EPC sector](#epc-sector)). Of the orders foreseen,
a producer commits those of the current time step to its pipeline; the later steps' orders are foreseen again at each
step. Where plant types of a producer, or the steps they could be ordered at, pay alike, which of them takes the
orders is one of the equally cheap solutions ([BunkerOptions](bunker_options.md#equally-cheap-solutions)).

As the plants foreseen stay within the producers' feed limits, sites and EPC sectors, these limits also bound the
supply the fleets expect in the years ahead, and with it the fuel prices they plan their newbuilds and conversions on.

Example:

```python
Producer "engineering_procurement_construction" {
    Plants = [Plant("plant_methane_electro"), Plant("plant_ammonia_blue")]
}
```

## EPC sector

A producer with a finite, positive `EpcCapacity` has an EPC sector: the firms that engineer, procure and build its
plants. Its capacity is the capital of the plants it can deliver in a year. A plant ordered takes as much of that
capacity, its slots, spread over the time step it is ordered in, as the plant costs to build, at a site of factor 1
([SiteCapexFactor](plant.md#sitecapexfactor)), and pays a price for its slots, as a share of that capital. With an
`EpcCapacity` of `0` the producer has no EPC sector, and may order no plant.

The price rises with the share of the capacity the step's orders use, in `EpcTiers` equal tiers. At the normal
utilization, `EpcNormalUtilization`, an order pays the `EpcMargin`. Below it, it pays less, and less than nothing
where most of the capacity would idle, as the firms would rather build at a loss than lose their teams. Above it, it
pays more, and where the capacity is full, as much as the plants ordered can pay. The normal utilization is the edge
between two tiers, so a sector used at exactly that share reports the price of the tier below it or of the tier
above it, one a little under the margin and one a little over.

The capacity changes from step to step. Each year it loses `EpcDecay` of itself, and more of what it leaves idle: the
idle part is cut into the bands of `EpcIdleShare`, each losing its rate of `EpcIdleDecay` a year. It grows where the
sector invests, by at most `EpcMaximumGrowth` of itself a year. The cost of that investment and the price of each tier
follow from the inputs above and the `DiscountRate` ([ModelDefinition](model_definition.md#discountrate)), so that a
sector used at its normal utilization that invests each year charges the margin.

The foresight that decides the orders at each step ahead also decides the sector's investment and the price of its
capacity at each of them. Each step the sector makes the investment foreseen for that step, and its capacity at the
next step follows from the plants committed and that investment. Over a time step longer than a year, each year's
loss compounds: exactly where the capacity is fully used or fully idle over the step, and by interpolation between
the two where part of it idles. The plants in place at the start and the existing pipeline take no capacity.

What an order pays for its capacity is reported on its own (`producer.epc_slot_price`). It is not part of the plants'
costs in the results file.

## Attributes

### Plants 

This attribute defines a list of plant types that can be built.

All 'Plants' must be unique, i.e., a plant cannot be duplicated in the input list. A Plant node belongs to one producer: a deck in which two producers list the same Plant node is rejected when it is read.

* **Data type**: List of `Plant` nodes
* **Example values**:
  + `[Plant("name1"), Plant("name2")]`
  + `[Plant("*")]`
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

### EpcCapacity

This attribute sets the capacity of the producer's EPC sector at the first `Date` after the start date, in the capital of the plants it can deliver a year ([EPC sector](#epc-sector)). Without it, or with `INF`, the producer has no EPC sector and orders as many plants as pay for themselves; with `0` it has no EPC sector, and may order no plant. A finite, positive value requires the seven attributes below.

This attribute is only allowed in the `DEFINE` section.

* **Data type**: `Float`
* **Example value**: `5e9`
* **Unit**: currency/year
* **Minimum value**: 0
* **Default**: `INF`: no EPC sector

### EpcMargin

This attribute sets what an order pays for its EPC slots, as a share of the capital of its plants, while the sector is used at its normal utilization.

This attribute is only allowed in the `DEFINE` section.

* **Data type**: `Float`
* **Example value**: `0.05`
* **Unit**: Fraction of capital
* **Minimum value**: 0
* **Default**: None. Must be provided where `EpcCapacity` is finite and positive.

### EpcNormalUtilization

This attribute sets the share of its capacity at which the EPC sector charges the margin. Its product with `EpcTiers` must be a whole number, and 1 minus it must not fall on an edge of the idle bands (`EpcIdleShare`).

This attribute is only allowed in the `DEFINE` section.

* **Data type**: `Float`
* **Example value**: `0.8`
* **Unit**: Fraction
* **Minimum value**: 0 (exclusive)
* **Maximum value**: 1 (exclusive)
* **Default**: None. Must be provided where `EpcCapacity` is finite and positive.

### EpcTiers

This attribute sets the number of equal tiers of utilization the slot price is set in.

This attribute is only allowed in the `DEFINE` section.

* **Data type**: `Integer`
* **Example value**: `10`
* **Unit**: Count
* **Minimum value**: 1
* **Default**: None. Must be provided where `EpcCapacity` is finite and positive.

### EpcMaximumGrowth

This attribute sets the most the EPC sector adds to its capacity a year, as a share of its capacity. `0` holds it from growing.

A deck in which an EPC sector can grow is rejected when it is read where `DiscountRate`, `EpcDecay` and the `EpcIdleDecay` of the band holding 1 − `EpcNormalUtilization` are all 0: capacity would then cost nothing to keep.

This attribute is only allowed in the `DEFINE` section.

* **Data type**: `Float`
* **Example value**: `0.3`
* **Unit**: 1/year
* **Minimum value**: 0
* **Default**: None. Must be provided where `EpcCapacity` is finite and positive.

### EpcDecay

This attribute sets the share of its capacity the EPC sector loses a year, used or not.

This attribute is only allowed in the `DEFINE` section.

* **Data type**: `Float`
* **Example value**: `0.05`
* **Unit**: 1/year
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: None. Must be provided where `EpcCapacity` is finite and positive.

### EpcIdleShare

This attribute sets the bands the idle part of the EPC sector's capacity is cut into, as shares of the capacity, the first band the first capacity left idle.

The list should sum to 1; any other positive total is rescaled proportionally, and a deviation of more than 1% is logged at `WARNING`.

This attribute is only allowed in the `DEFINE` section.

* **Data type**: List of `Float`
* **Example value**: `[0.5, 0.5]`
* **Unit**: Fraction
* **Minimum value**: 0 (exclusive)
* **Default**: None. Must be provided where `EpcCapacity` is finite and positive.

### EpcIdleDecay

This attribute sets the share of each idle band's capacity lost a year beyond `EpcDecay`, one per band of `EpcIdleShare`. A rate may not be lower than the one before it, and `EpcDecay` plus the loss of a year left wholly idle must not exceed 1.

The list must have the same length as `EpcIdleShare`.

This attribute is only allowed in the `DEFINE` section.

* **Data type**: List of `Float`
* **Example value**: `[0.1, 0.2]`
* **Unit**: 1/year
* **Minimum value**: 0
* **Default**: None. Must be provided where `EpcCapacity` is finite and positive.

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
