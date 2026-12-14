<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Fleet

A `Fleet` node defines a segment of vessels and is used to control the decisions made by actors of that segment.
Examples of fleets are handymax bulk carriers and LR1 tankers.

Example:

```python
Fleet "tug" {
    Vessels = [Vessel("tug_ice_oil"),
               Vessel("tug_ice_ammonia"),
               Vessel("tug_ice_methane"),
               Vessel("tug_ice_methanol")]

    InitialVessels = 8464

    InitialSplit = [0.998,
                    0.000,
                    0.002,
                    0.000]

    Orderbooks = [Forecast("tug_orderbook_oil"),
                  Forecast("tug_orderbook_ammonia"),
                  Forecast("tug_orderbook_methane"),
                  Forecast("tug_orderbook_methanol")]

    TradeGrowth = Forecast("tug_trade_growth")
}
```


## Attributes

### Vessels 

This attribute sets the list of vessel types that exist for the fleet. Vessel types can be viewed as a discretization of the fuel types and technologies of the fleet.

Every Vessel node assigned must be unique. A Vessel node belongs to one fleet: a deck in which two fleets list the same Vessel node is rejected when it is read.

* **Data type**: List of `Vessel` nodes
* **Example values**:
  + `[Vessel("name1"), Vessel("name2")]`
  + `[Vessel("*")]`
* **Default**: None. Must be provided by the user.

### Inertia

This attribute defines the inertia used in the uptake decision of newbuild vessels. The inertia is defined as the fraction of newbuilds that must follow the same vessel type distribution as the previous time-step.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.66`
  + `Forecast("name")`
* **Unit**: Fraction/year
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 0

### Memory

This attribute sets the exponential decay of the memory of the fleet used in the expected uptake decision of newbuild vessels: the expected uptake averages the past uptake over the years, each year's weight multiplied by the memory for every year since. A high memory means that the expected uptake of newbuild vessels is more stable.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.66`
  + `Forecast("name")`
* **Unit**: Fraction/year
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 0.5

### FixedScrapRate

This attribute sets the fixed scrap rate of the fleet in fraction/year. If the fixed scrap rate is set it overwrites the age-based scrapping functionality resulting in vessels potentially being scrapped prior to their technical lifetime.

The rate compounds over a time step of any length: each year scraps its fraction of what the years before left, so a rate of 0.1 scraps 41% of the fleet over a 5-year step.

A rate too low to keep the vessels within their [`Lifetime`](vessel.md#lifetime) stops the run with an error naming the fleet and the vessel type.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.1`
  + `Forecast("name")`
* **Unit**: Fraction/year
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: Not set. Vessels are scrapped by age at the end of their lifetime.

### AllowSecondaryScrapping

This attribute sets whether secondary scrapping is permitted. Secondary scrapping occurs if a drop in trade is not offset by the amount of scrapped vessels. If secondary scrapping is not allowed the actual capacity of the fleet may be higher than the projected trade.

* **Data type**: `Boolean`
* **Default**: TRUE

### FuelSensitivity

Set how strongly newbuild fuel-type choice responds to the levelized cost of transport (LCOT).

The value is an odds ratio against a 10% increase: a fuel whose LCOT is 10% higher receives this many times the odds of an otherwise identical fuel. For example `0.5` means a 10%-higher LCOT halves the odds, and `1` means no preference. LCOT is lower-is-better, so use a value below `1`.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.5`
  + `Forecast("name")`
* **Minimum value**: >0
* **Default**: None. Must be provided by the user.

### VariantSensitivity

Set how strongly newbuild technology-variant choice within a single fuel type responds to the levelized cost of transport (LCOT).

The value is an odds ratio against a 10% increase: a variant whose LCOT is 10% higher receives this many times the odds of an otherwise identical variant. For example `0.5` means a 10%-higher LCOT halves the odds, and `1` means no preference. Use a value below `1`.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.5`
  + `Forecast("name")`
* **Minimum value**: >0
* **Default**: None. Must be provided by the user.

### TechnologySensitivity

Set how strongly the choice to install an energy-saving technology responds to what the technology saves relative to what it costs.

Each of the fleet's [Technologies](#technologies) is a choice of its own, to install it or not. Its saving is what it is expected to save the vessels' bunkering over the years it would serve ([Technologies](#technologies)), with the fuel's levy and regulation costs and what its [ShorePowerCapacity](technology.md#shorepowercapacity) saves in port. Its cost is its CAPEX, OPEX and replacements over the same years. Both are present values at the [TechnologyCostOfCapital](#technologycostofcapital). Where the saving equals the cost, half the vessels install the technology. A technology that saves nothing is not installed.

The value is an odds ratio against a 10% increase: a technology whose saving is 10% higher relative to its cost receives this many times the odds of being installed. For example `2` means a 10%-higher saving doubles the odds, and `1` means half the vessels install every technology that saves anything, whatever it costs. A higher saving is better, so use a value above `1`.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `2`
  + `Forecast("name")`
* **Minimum value**: >0
* **Default**: None. Must be provided by the user when Technologies are assigned.

### TechnologyCostOfCapital

This attribute sets the cost of capital used for evaluating technology investments. It is the discount rate at which what a technology saves and what it costs are valued, on newbuilds and in retrofits, and reflects the opportunity cost of capital and the risk associated with technology adoption.

A technology's cost falls mostly at installation and its saving over the years it serves, so a higher value lowers the saving against the cost and with it the uptake. Half the vessels install a technology whose saving equals its cost at this rate ([TechnologySensitivity](#technologysensitivity)); set a rate above the vessels' cost of capital to ask more of a technology than breaking even.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.08`
  + `Forecast("name")`
* **Unit**: Fraction
* **Minimum value**: 0
* **Default**: Not set. Each vessel's own [CostOfCapital](vessel.md#costofcapital) is used for its technology adoption decisions, which typically leads to a higher uptake of technologies.

### TradeGrowth

This attribute sets the trade-growth rate of the fleet, expressed in fraction/year.

The rate read at each whole year from the start date holds for the year after it, so the trade at a date does not depend on the other dates of the deck.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.05`
  + `Forecast("name")`
* **Unit**: Fraction/year
* **Default**: 0

### InitialVessels 

This attribute sets the initial number of vessels in the fleet.

* **Data type**: `Float`, `Variable`
* **Example value**: `150`
* **Unit**: Number of vessels
* **Minimum value**: >0
* **Default**: None. Must be provided by the user.

### InitialSplit

This attribute sets the initial distribution of vessel types in the fleet.

The list must have the same length as the list of vessels.

Entries must be finite, non-negative numbers. The list should sum to 1; any other positive total is rescaled proportionally, and a deviation of more than 1% is logged at `WARNING`. A list whose total is 0 (an all-zero or empty list), an `INF` entry, or a total too large to represent is an error; omit `InitialSplit` for a uniform split over the vessels.

* **Data type**: List of `Float`
* **Example value**: `[0.3, 0.7]`
* **Unit**: Fraction
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: Not set. The split is uniform over the vessels.

### InitialAgeDistribution

This attribute sets the initial age distribution of each vessel type in the fleet.

The list must have a length corresponding to the number of vessel types. Each entry is either a Curve reference (where the Curve's x-values are ages in increasing order and y-values are the corresponding fractions) or `0` for vessel types with no custom distribution. The Curve's values must be finite, and its ages and fractions must not be negative.

A number in place of a Curve gives a uniform age spread over the vessel type's lifetime, shortened to 1/[FixedScrapRate](#fixedscraprate) when that is lower. `0` is the conventional entry, but any other non-negative number behaves the same.

* **Data type**: List of `Float`, `Curve`
* **Example value**: `[Curve("age_dist_1"), 0, Curve("age_dist_3")]`
* **Minimum value**: 0
* **Default**: Not set. Every vessel type gets a uniform age spread over its lifetime.

### RetrofitInterval

This attribute sets the interval, in years of vessel age, between a vessel's retrofit windows: a vessel can retrofit technology or perform a fuel conversion only in the time-step its age reaches a multiple of the interval. For example `5` opens a window at ages 5, 10, 15 and so on.

A window does not by itself lead to a technology retrofit: the vessels at a window retrofit a technology only as far as it pays back for more of them than carry it ([Technologies](#technologies)).

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `5`
  + `Forecast("name")`
* **Unit**: Years
* **Minimum value**: >0
* **Default**: 5

### Orderbooks

This attribute sets the list of orderbooks used for determining the newbuild uptake from orderbooks. Each orderbook is the cumulative number of vessels of that vessel type ordered up to each date, not the number of new vessels per year. The vessels delivered in a time-step are the increase over the orders already delivered or postponed.

The list must have the same length as the list of vessels.

If the orderbook is a forecast, it must be non-strictly increasing (meaning that it cannot decrease as time progresses in the forecast).

* **Data type**: List of `Float`, `Forecast`, `Variable`
* **Example value**: `[Forecast("name"), 0]`
* **Unit**: Number of vessels
* **Minimum value**: 0
* **Default**: Not set. No vessels are delivered from orderbooks.

### AllowSpeedManagement

This attribute sets the flag for whether speed management is allowed.

Under speed management, the bunkering chooses each vessel type's speed for the year together with its fuel, among [SpeedBins](#speedbins) mean speeds no further than [MaximumSpeedChange](#maximumspeedchange) from last year's. The bunkering the fleets and producers foresee for later years may move the speed further for each year ahead. A slower speed saves fuel, levy and regulation expenses, but the same transport work takes more ship-years, each at the vessel type's asset charter plus the fleet's average technology cost per vessel. The fleet evolution then sizes the fleet for the speed chosen. Each sailing condition of the route keeps its difference from the route's mean speed, within the vessel's technical speed limits. On a `TRAMP` route whose sailing conditions differ in utilization, a speed also shifts the miles between the conditions, and with them the cargo-miles a `TRANSPORT` or `TRANSPORT_NOMINAL` [Regulation](regulation.md) counts: the same work earns a different allowance at each speed, by up to a few percent, and the choice of speed weighs that allowance too. The regulation's allowance, compliance and flexibility results are those of the speed sailed.

The bunkering of the fleet as it stands may choose again around that speed, for example where a fuel turns out scarcer than expected. The vessels then do their work at the speed it chose, [`ship_years`](results_file.md#transport-work-speeds-and-freight-rate) reports the ship-years the work took, and next year's fleet evolution closes the difference. The next year starts from the speed sailed.

The loads of a vessel are linear between the speeds of their tables, so the speed chosen tends to settle at or next to one of those speeds, or at a limit [MaximumSpeedChange](#maximumspeedchange) sets; where a fuel's supply runs short, the year may be sailed at a mix of two speeds. Load tables with more speeds, and more [SpeedBins](#speedbins), give finer speeds.

Speed management has these limits:

- The ship-years beyond the vessels in service have no vessels behind them in that year: their charter counts in the choice of speed and shows in `ship_years`, but not in the expense results.
- An `ABSOLUTE` [Regulation](regulation.md) holds a vessel type to the threshold of its vessels in service, however many ship-years the speed chosen takes.
- A `TRANSPORT` or `TRANSPORT_NOMINAL` [Regulation](regulation.md) with [AllowThresholdAdjustment](regulation.md#allowthresholdadjustment) has its threshold adjusted to the speed the bunkering first chose. The adjusted threshold also changes the allowance each speed earns, so on a `TRAMP` route whose sailing conditions differ in utilization the bunkering may then choose another speed, at which the vessel type exceeds the adjusted threshold by a percent or so and pays the remedial cost on that.
- On a `LINER` route, a [Tank](tank.md) is held to the fuel of the year's average voyage. Where the year is sailed at a mix of two speeds, a voyage at the faster of them carries more than that average.
- [Technologies](#technologies) are chosen on the energy they save at the speeds chosen for each year in the bunkering the fleets and producers foresee, not at the speeds the technology would itself make worth sailing. A vessel type with no vessel in that bunkering is valued at the speed the year starts at.
- A foreseen year that mixes speeds has another mean speed over its time than over its work. Measured over their time, two consecutive foreseen years can so lie further apart than [MaximumSpeedChange](#maximumspeedchange) allows, the more so the further apart the speeds a year mixes. A vessel type allowed as a newbuild but not yet in service is foreseen from its route's speeds at first, then, as any vessel type, from the speed the bunkering last chose for it.

* **Data type**: `Boolean`
* **Default**: FALSE

### MaximumSpeedChange

This attribute sets the largest change of a vessel type's mean speed per year under speed management: the bunkering is offered no speed further than this from last year's. The bunkering the fleets and producers foresee for later years may move the speed this much further for each year ahead, summed over the years where it is a `Forecast`, up to the vessel type's technical speed limits. Each foreseen year's speed also lies within this of the year before, a year's speed taken as the mean over its work, each speed weighted by the work sailed at it. `INF` means no limit within the vessel type's technical speed limits. It is only used when [AllowSpeedManagement](#allowspeedmanagement) is TRUE.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `0.5`
  + `Forecast("name")`
* **Unit**: Knots/year
* **Minimum value**: 0
* **Default**: INF

### SpeedBins

This attribute sets the number of mean speeds offered to each vessel type of the fleet under speed management. They put last year's speed in the middle, with as many on either side, evenly spaced up to [MaximumSpeedChange](#maximumspeedchange) from it, so the number must be odd; the speeds last year sailed are offered whatever the number. Where `MaximumSpeedChange` is `INF`, they are spaced up to the vessel type's technical speed limits instead, and in either case none lies beyond those limits. The bunkering foreseen for later years is also offered one more speed on each side for each year ahead, as far as that year may move the speed, up to the technical speed limits; `SpeedBins` does not count these. A year whose speed that far would demand more than a converter delivers reaches only the speed before. More speeds resolve the speed more finely, at the cost of a larger bunkering problem. It is only used when [AllowSpeedManagement](#allowspeedmanagement) is TRUE.

* **Data type**: `Integer`
* **Example value**: `17`
* **Minimum value**: 3
* **Default**: 17

### RouteSpeedOptimal

This attribute sets the flag for whether the speeds of each vessel's route, set with [set\_speed](route.md#set_speed), are taken as the market optimum, accounting for effects the model leaves out. When enabled, a vessel type sails its route's speeds through the first year the bunkering expects it in service under speed management with a [MaximumSpeedChange](#maximumspeedchange) above 0. A ship-year then costs the vessel type's charter plus a constant, set once so that the route's speeds are optimal at that year's prices of the fuel each speed burns and the allowance its work earns, and held after, so the speed moves only as prices move from there. When disabled, a ship-year costs the charter alone, and the speed moves toward its cost optimum from the first year of speed management. It is only used when [AllowSpeedManagement](#allowspeedmanagement) is TRUE.

Where the route's speeds lie between two speeds of the vessel's load tables, every speed between those two costs the same at that year's prices: which of them is sailed is one of [equally cheap solutions](bunker_options.md#equally-cheap-solutions) until a price changes, and the speed then moves to one of the two. A warning names a vessel type whose loads leave no constant at which its route's speeds are optimal.

* **Data type**: `Boolean`
* **Default**: FALSE

### ConversionSensitivity

Set how strongly the fuel-conversion choice responds to its net present value (NPV).

The value is an odds ratio against an advantage equal to 5% of the summed ship CAPEX: a conversion whose NPV advantage equals 5% of the ship CAPEX receives this many times the odds of an otherwise identical conversion (the do-nothing option has an NPV of zero). For example `2` means such an advantage doubles the odds, and `1` means no preference. NPV is higher-is-better, so use a value above `1`.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `2`
  + `Forecast("name")`
* **Minimum value**: >0
* **Default**: 2

### MinimumConversionAge

This attribute sets the minimum age, in years, at which a vessel can perform a fuel conversion.

* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `5`
  + `Forecast("name")`
* **Unit**: Years
* **Minimum value**: 0
* **Default**: 0

### Technologies

This attribute sets the list of technologies which can be installed on vessels in the fleet either directly on newbuilds or via retrofit to existing vessels.

Every Technology node assigned must be unique.

Each technology is installed on its own, whatever the others and the order of the list. The share of the vessels it pays back for follows from what it saves and what it costs over the years it would serve ([TechnologySensitivity](#technologysensitivity)):

* Newbuilds carry the share the technology pays back for over the vessel's lifetime.
* Vessels at a retrofit window ([RetrofitInterval](#retrofitinterval)) retrofit the gap between the share it pays back for over their remaining lifetime and the share of them already carrying it. Where as many carry it already, none retrofit, as with vessels built at prices that have not changed since.

A technology's saving is counted on each group of a vessel type's vessels that carry the same technologies, at the speeds chosen for each year in the bunkering the fleets and producers foresee: what it changes in the energy that bunkering must and may buy for them, and in what they may take from shore, at that bunkering's prices. The groups are weighted by their vessels. Where that bunkering would burn more of a type's fuel than its energy demand if it could, energy saved counts only on the vessels burning more than the type's average vessel there; on the others it changes nothing the bunkering buys. A technology saves less on vessels that carry more of the other technologies acting on the same energy demand. A vessel type with no vessel in that bunkering is valued on its average vessel at the speed the year starts at.

The bunkering buys a vessel type's fuel for its energy demand. Where the vessels of a type carry different technologies, it may buy more, up to `booking_window`. Under [AllowSpeedManagement](#allowspeedmanagement), the bunkering counts the technologies installed since the last expected bunkering at the speeds that bunkering chose, so the fuel it buys at the speeds it chooses now can differ from the energy demand at those speeds, by `booking_error`. A fleet that [approximates](#allowtechnologyapproximation) its technologies has neither.

* **Data type**: List of `Technology` nodes
* **Example value**: `[Technology("name1"), Technology("name2")]`
* **Default**: Not set. No technologies can be installed on the fleet's vessels.

### AllowTechnologyApproximation

This attribute sets the flag for whether the fleet should approximate technology uptake based on the average impact of technology uptake on other fleets which model it bottom-up. If there is no fleet which models the technology bottom-up, then the technology uptake is set to zero.

* **Data type**: `Boolean`
* **Default**: TRUE

## Commands

### set\_initial\_technology\_share

This command sets the initial technology uptake as a function of vessel age. The Curve's x-axis is vessel age and its y-axis is the uptake fraction in `[0, 1]`. Wildcards are supported in both keys.

The initial vessels of each age carry the technology at the Curve's share, whatever the shares of the fleet's other technologies: the share of the vessels carrying two technologies is the product of the two shares.

This command is only allowed in the `DEFINE` section.

* **Primary key type**: String (Vessel name; supports wildcards)
* **Secondary key type**: String (Technology name; supports wildcards)
* **Data type**: `Curve`
* **Example values**:
  + `"vessel_name", "technology_name", Curve("uptake_curve")`
  + `"*oil*", "hull_painting*", Curve("uptake_hull_painting")`
* **Unit**: x: Years, y: Fraction
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: Not set. The vessel type starts with no uptake of the technology.

### set\_conversion\_cost

This command sets the cost of performing a fuel conversion from one vessel type to another, in currency. A pair of vessel types without a cost cannot be converted.

* **Primary key type**: String (Vessel name being converted from; supports wildcards)
* **Secondary key type**: String (Vessel name being converted to; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"vessel_name_from", "vessel_name_to", 10e6`
  + `"vessel_name_from", "vessel_name_to", Forecast("name")`
* **Unit**: currency
* **Minimum value**: 0
* **Default**: Not set. The pair cannot be converted.

### set\_allow\_vessel

This command sets a boolean flag indicating whether a specific vessel from the list is allowed in the fleet.

If this command is set to FALSE, the vessel can neither enter the fleet as a newbuild nor enter the fleet through a fuel conversion.

Any existing vessels in the fleet however are unaffected.

This flag supersedes both `set_allow_newbuild` and `set_allow_conversion`.

* **Primary key type**: String (Vessel name; supports wildcards)
* **Data type**: `Boolean`
* **Example values**:
  + `"vessel_name", TRUE`
  + `"vessel_name", FALSE`
* **Default**: TRUE

### set\_allow\_newbuild

This command sets a boolean flag indicating whether a specific vessel from the list is allowed as a newbuild in the fleet.

If this command is set to FALSE the vessel cannot enter the fleet as a newbuild, and the fleet no longer expects it to.
A fleet with no vessel type available as a newbuild builds none, so trade beyond the capacity of its vessels goes uncarried.

* **Primary key type**: String (Vessel name; supports wildcards)
* **Data type**: `Boolean`
* **Example values**:
  + `"vessel_name", TRUE`
  + `"vessel_name", FALSE`
* **Default**: TRUE

### set\_allow\_conversion

This command sets a boolean flag indicating whether a specific vessel type is allowed as the target of a fuel conversion in the fleet.

If this command is set to FALSE it is not possible to perform fuel conversions to vessels of that type.

* **Primary key type**: String (Vessel name; supports wildcards)
* **Data type**: `Boolean`
* **Example values**:
  + `"vessel_name", TRUE`
  + `"vessel_name", FALSE`
* **Default**: TRUE

### set\_newbuild\_limit

This command caps the number of newbuilds of a given vessel type per year, as a fraction of the fleet's vessel count before newbuilds. For example, in a fleet of 100 vessels, a limit of 0.05 allows at most 5 newbuilds of that vessel type per year. The cap is shared by the orderbook, inertia, and modelled-uptake newbuild sources, so their combined newbuilds cannot exceed it; orderbook deliveries above the cap are postponed.

* **Primary key type**: String (Vessel name; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"vessel_name", 0.4`
  + `"*ammonia*", Forecast("name")`
* **Unit**: Fraction per year
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 1

### set\_conversion\_limit

This command sets the cap on fuel conversions from one vessel type to another, as the fraction of the total fleet allowed to convert on that pair per year. For example, in a fleet of 100 vessels, a limit of 0.05 allows at most 5 vessels per year to convert from `vessel_name_from` to `vessel_name_to`.

Beside this cap, a fleet converts vessels to a fuel type only as far as the fuels of that type were left spare in the time step before, and only its share of them: its share of the energy all fleets spent then. A fuel counts at the ports the fleet's vessels call at that sell it, as far as their [bunkering limits](port.md#set_bunkering_limit) and, for a fuel from producers, its market's supply were left unbunkered. A liquid-market fuel sold at a port without a bunkering limit is spare without bound.

* **Primary key type**: String (Vessel name being converted from; supports wildcards)
* **Secondary key type**: String (Vessel name being converted to; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"vessel_name_from", "vessel_name_to", 0.05`
  + `"vessel_name_from", "vessel_name_to", Forecast("name")`
* **Unit**: Fraction per year
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 1

### set\_newbuild\_technology\_limit

This command sets the maximum fraction of the existing fleet that can install a given technology on newbuilds in one year. The cap is applied per technology and is independent of the retrofit cap set with `set_retrofit_technology_limit`. A cap that binds scales down the installs of its own technology alone, on the newbuilds of every vessel type alike, and leaves the other technologies as they were.

* **Primary key type**: String (Technology name; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"technology_name", 0.05`
  + `"technology_name", Forecast("name")`
* **Unit**: Fraction per year
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 1

### set\_retrofit\_technology\_limit

This command sets the maximum fraction of the existing fleet that can retrofit a given technology in one year. The cap is applied per technology and is independent of the newbuild cap set with `set_newbuild_technology_limit`. A cap that binds scales down the retrofits of its own technology alone and leaves the other technologies as they were; the vessels it holds back can retrofit at their next retrofit window ([RetrofitInterval](#retrofitinterval)).

* **Primary key type**: String (Technology name; supports wildcards)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `"technology_name", 0.03`
  + `"technology_name", Forecast("name")`
* **Unit**: Fraction per year
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 1

### set\_operational\_saving\_sea

This command sets the fraction of energy saved at sea through operational measures that are not modeled through technology business cases. Examples include Just-In-Time (JIT) arrival, weather routing, trim optimization, and similar zero-cost energy reduction methods.

The operational saving is applied as an intermediate step between the raw energy demand (from speed/operation) and the technology-adjusted energy demand. It reduces the baseline energy against which technology savings are evaluated.

* **Primary key type**: [EnergyDemandID](appendix_ids.md#energydemandid)
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `PROPULSION, 0.1`
  + `ELECTRICAL, Forecast("name")`
* **Unit**: Fraction
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 0

### set\_operational\_saving\_port

This command sets the fraction of energy saved in port through operational measures that are not modeled through technology business cases.

The operational saving is applied as an intermediate step between the raw energy demand and the technology-adjusted energy demand.

* **Primary key type**: [EnergyDemandID](appendix_ids.md#energydemandid), restricted to the demands a vessel has in port: `ELECTRICAL` and `HEAT`
* **Data type**: `Float`, `Forecast`, `Variable`
* **Example values**:
  + `ELECTRICAL, 0.05`
  + `HEAT, Forecast("name")`
* **Unit**: Fraction
* **Minimum value**: 0
* **Maximum value**: 1
* **Default**: 0
