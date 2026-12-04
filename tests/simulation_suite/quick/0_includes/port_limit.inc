# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The e-diesel of green_fuel_supply.inc from a fixed capacity far above what
# the fleet bunkers, so that its market price stays at the plants' operating
# cost, and a handling cost on it at port_global, so that the fleet bunkers
# it at port_europe where it can. A deck sets port_europe's bunkering limit.
Producer "epc_diesel" {
	InitialCapacity = [100000]          # t/day
	InitialAgeDistribution = [Curve("age_dist_new_plants")]
}

Port "port_global" {
	set_handling_cost("diesel_electro", 200)                 # USD/t
}
