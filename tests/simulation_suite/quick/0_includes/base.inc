# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The base every quick deck shares: one fleet of the library's 15,000 TEU oil
# container vessel on one liner route between the library's two ports, burning
# fossil oil at the library's forecast price. No regulation, no levy, no
# technology, no speed management.

# ---- oil price ----
# A run sets OIL_PRICE_FACTOR with --set: 1, or slightly off 1 to probe
# continuity.
Import Forecast "fossil_fuel_oil_price_global"
Forecast "fossil_fuel_oil_price_global" {
	Multiplier = %OIL_PRICE_FACTOR%
}

# ---- ports ----
Import Fuel "fossil_fuel_oil"
Import Emission "carbon_dioxide"

Import Port "port_global"
Import Port "port_europe"

Port "*" {
	set_fuel_price("fossil_fuel_oil", Forecast("fossil_fuel_oil_price_global"))
	set_fuel_wtt("fossil_fuel_oil", "carbon_dioxide", Forecast("fossil_fuel_oil_wtt_carbon_dioxide"))
}

# ---- route ----
Route "liner" {
	RouteType = LINER
	Ports = [Port("port_global"), Port("port_europe")]

	set_speed("*", "*", 16.0)           # knots
	set_distance("*", "*", 11000)       # nautical miles
	set_port_duration("*", "*", 2.0)    # days
	set_utilization("*", "*", 0.7)
}

# ---- fleet ----
Import Vessel "container_15000_teu_ice_oil"

Vessel "container_15000_teu_ice_oil" {
	Route = Route("liner")
}

Fleet "container_15000_teu" {
	Vessels = [Vessel("container_15000_teu_ice_oil")]

	InitialVessels = 100
	InitialAgeDistribution = [Curve("age_dist_container_15000_teu_oil")]

	FuelSensitivity = 0.75
	VariantSensitivity = 0.75

	AllowSpeedManagement = FALSE
	AllowTechnologyApproximation = FALSE
}
