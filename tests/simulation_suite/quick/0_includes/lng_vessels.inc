# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# A second design for the base fleet: the library's 15,000 TEU LNG vessel,
# none of it in the fleet at the start, and LNG at both ports at the library's
# forecast price and upstream emissions. Whether the fleet may build or
# convert to it is up to the deck.
Import Fuel "liquefied_natural_gas"
Import Emission "methane"

Port "*" {
	set_fuel_price("liquefied_natural_gas", Forecast("liquefied_natural_gas_price_global"))
	set_fuel_wtt("liquefied_natural_gas", "carbon_dioxide", Forecast("liquefied_natural_gas_wtt_carbon_dioxide"))
	set_fuel_wtt("liquefied_natural_gas", "methane", Forecast("liquefied_natural_gas_wtt_methane"))
}

Import Vessel "container_15000_teu_ice_methane"

Vessel "container_15000_teu_ice_methane" {
	Route = Route("liner")
}

Fleet "container_15000_teu" {
	Vessels = [
		Vessel("container_15000_teu_ice_oil"),
		Vessel("container_15000_teu_ice_methane")
	]

	InitialSplit = [1, 0]
	InitialAgeDistribution = [Curve("age_dist_container_15000_teu_oil"), 0]
}
