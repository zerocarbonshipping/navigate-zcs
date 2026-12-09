<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# ModelDefinition

The `ModelDefinition` general node defines system-wide information about the simulation.

Example:

```python
ModelDefinition {
    StartDate = "01-01-2024"
    EmissionsLifetime = 100
}
```


## Attributes

### StartDate

This attribute sets the start date of the simulation.

* **Data type**: `date`
* **Format**: dd-mm-yyyy, separated by hyphens or slashes
* **Example values**:
  + `"01-01-2024"`
  + `"01/01/2024"`
* **Default**: None. Must be provided by the user.

### EndDate

This attribute sets the last date the simulation runs to and writes results for. It must be the start date or a `Date` of the `EVENTS` section. The simulation takes no time step past it and never applies an event dated after it, but it still looks ahead over every date of the deck: the expectations the fleets and producers decide on reach the last `Date`, so that decisions near the end date are not taken as if the world ended there. The results file holds the dates up to the end date. Its achieved rates, `instantaneous_freight_rate` and `cargo_charter_rate`, cover the years a ship operates after the end date as well, and count the expenses and cargo-miles of those years as the ones at the end date, as they do after the last date of any run.

* **Data type**: `date`
* **Format**: dd-mm-yyyy, separated by hyphens or slashes
* **Example values**:
  + `"01-01-2050"`
  + `"01/01/2050"`
* **Default**: The last date of the timeline.

### DiscountRate

This attribute sets the rate per year at which the bunkering the fleets and producers foresee discounts the costs of later years to the time step it runs at. At each time step they decide on the foreseen bunkering of every year to the last `Date`; with a positive rate, a cost one year later weighs 1/(1 + rate) as much there as the same cost in the time step's own year. It so weighs what a plant a producer orders earns in its later years against its capital ([Producer](producer.md)). The prices the fleets and producers read for each year are that year's own, not discounted.

* **Data type**: `Float`
* **Example value**: `0.07`
* **Unit**: Fraction/year
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 0

### EmissionsLifetime

This attribute determines the emission lifetime used to calculate the Global Warming Potential (GWP) value for the computation of CO<sub>2</sub> equivalent emissions.

* **Data type**: `Float`
* **Example value**: `20`
* **Unit**: Years
* **Minimum value**: 0
* **Default**: 100

### Currency

This attribute names the currency of every monetary input and result. Navigate converts no currency, so every monetary input of the deck must be in it, those it loads from the assumptions library included, which are in USD. The reference manual writes a monetary unit with `currency`, such as `currency/ton` for a bunker price, and the [results file](results_file.md#metadata) writes the currency in its place, such as `EUR/t`.

* **Data type**: `String`, one word without a slash
* **Example values**:
  + `"USD"`
  + `"EUR"`
* **Default**: `"USD"`
