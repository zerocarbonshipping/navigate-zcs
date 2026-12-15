# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# Two fleets compete for the e-diesel of green_fuel_supply.inc: the base fleet
# and a fleet of the library's 8,000 TEU oil container vessel on the same
# route. The producer builds nothing, so the supply is the initial capacity
# alone. Its plants live 100 years, their ages spread evenly over it, so the
# supply shrinks by only about 1 % a year as the oldest retire.
Import Vessel "container_8000_teu_ice_oil"

Vessel "container_8000_teu_ice_oil" {
	Route = Route("liner")
}

Fleet "container_8000_teu" {
	Vessels = [Vessel("container_8000_teu_ice_oil")]

	InitialVessels = 100
	InitialAgeDistribution = [Curve("age_dist_container_8000_teu_oil")]

	FuelSensitivity = 0.75
	VariantSensitivity = 0.75

	AllowSpeedManagement = FALSE
	AllowTechnologyApproximation = FALSE
}

Plant "plant_diesel_europe" {
	Lifetime = 100                      # years
}

Producer "epc_diesel" {
	EpcCapacity = 0                     # USD/year: no plant is ordered
}
