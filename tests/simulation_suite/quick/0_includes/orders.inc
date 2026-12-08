# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# E-diesel from one producer with one plant type of round economics, so that
# its costs can be worked out by hand: a process without feeds or energy, an
# uptime of 1 and no cost of capital. A ton costs its fixed OPEX to run,
# 400 USD/t, and its CAPEX over the plant's lifetime, 6,000 / 20 = 300 USD/t,
# as capital; a new plant so pays at 700 USD/t. The plant is delivered three
# years after its order. Its well-to-tank CO2 is pinned at the ports to offset
# its tank-to-wake CO2, as in green_fuel_supply.inc. The producer starts with
# no plants and may order freely; a deck limits it by re-opening the producer.
Import Fuel "diesel_electro"
Import Source "renewable"

Port "*" {
	set_fuel_wtt("diesel_electro", "carbon_dioxide", -3.206)     # t/t
}

Process "ediesel_synthesis" {
}

Plant "plant_ediesel" {
	Fuel = Fuel("diesel_electro")
	Process = Process("ediesel_synthesis")
	Region = Region("ediesel_region")
	Source = Source("renewable")

	Capacity = 100                      # t/day
	Uptime = 1
	LeadTime = 3                        # years
	Lifetime = 20                       # years
	CostOfCapital = 0
}

Region "ediesel_region" {
	set_process_capex("ediesel_synthesis", 6000)             # USD/(t/year)
	set_process_opex("ediesel_synthesis", 400)               # USD/(t/year)/year
}

Producer "epc_ediesel" {
	Plants = [Plant("plant_ediesel")]

	MaximumDevelopment = 1e6            # plants/year

	set_export_weight("*", 1)
}
