# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The producer of green_fuel_supply.inc builds nothing: its supply is the
# initial capacity a deck gives it. Giving each plant type the age
# distribution below builds that capacity in the year before the run, so its
# plants outlast the run and the supply stays the same throughout.
Curve "age_dist_new_plants" {
	Table = [
		0,	1;
		1,	0;
	]
}

Producer "epc_diesel" {
	EpcCapacity = 0                     # USD/year: no plant is ordered
}
