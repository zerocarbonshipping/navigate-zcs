# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# A second fleet beside the base fleet, without technologies of its own: the
# library's 8,000 TEU oil container vessel on the same route, 100 of them, its
# speed managed as speed.inc manages the base fleet's. Whether it takes the
# technology effect of the base fleet is up to the deck.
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

	AllowSpeedManagement = TRUE
	RouteSpeedOptimal = TRUE
	MaximumSpeedChange = 0.5            # knots/year
}
