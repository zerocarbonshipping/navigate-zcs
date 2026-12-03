# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# Two e-diesel plant types of fixed capacity for the producer of
# green_fuel_supply.inc: its European plant, whose electricity costs
# 50 USD/MWh, and the same plant in a region whose electricity costs 90. A ton
# of e-diesel takes 28.5 MWh, so the second type's operating cost lies
# 1,140 USD/t above the first's. The cheap type makes about 493,000 t a year,
# the dear one about 690,000.
Copy Region "europe" "europe_dear_power"

Region "europe_dear_power" {
	set_source_opex("renewable", 90)                         # USD/MWh
}

Copy Plant "plant_diesel_europe" "plant_diesel_dear"

Plant "plant_diesel_dear" {
	Region = Region("europe_dear_power")
}

Producer "epc_diesel" {
	Plants = [Plant("plant_diesel_europe"), Plant("plant_diesel_dear")]

	InitialCapacity = [1500, 2100]      # t/day
	InitialAgeDistribution = [Curve("age_dist_new_plants"), Curve("age_dist_new_plants")]
}
