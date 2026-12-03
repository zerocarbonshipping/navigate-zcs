# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# E-diesel from one producer with one European plant type: a drop-in green
# fuel the base fleet's oil vessels can burn, in the supply the plants make.
# Its price forms in its market from the plants' costs, from pinned round
# economics; its well-to-tank CO2 is pinned at the ports to offset its
# tank-to-wake CO2, as in green_fuel_liquid_market.inc. The producer starts
# with no plants and develops freely; a deck limits it by re-opening the
# producer.
Import Fuel "diesel_electro"

Port "*" {
	set_fuel_wtt("diesel_electro", "carbon_dioxide", -3.206)     # t/t
}

Copy Plant "plant_diesel_electro_alkaline" "plant_diesel_europe"

Plant "plant_diesel_europe" {
	Region = Region("europe")
	Source = Source("renewable")
	Capacity = 100                      # t/day
	LeadTime = 1                        # years
	Lifetime = 30                       # years
	Uptime = 0.9
}

Producer "epc_diesel" {
	Plants = [Plant("plant_diesel_europe")]

	FuelSensitivity = 1.25
	VariantSensitivity = 0.5
	MaximumDevelopment = 1e6            # plants/year

	set_export_weight("*", 1)
}

Import Source "renewable"
Import Process "diesel_synthesis_electro_alkaline"
Import Process "hydrogen_electro_alkaline"
Import Process "electrolysis_stack_alkaline"
Import Feedstock "demineralized_water"
Import Feedstock "carbon_dioxide_biogenic"

# Defined here rather than imported, so the default region's prices of
# unrelated feedstocks stay out of the deck (USD/t unless noted).
Region "europe" {
	set_source_opex("renewable", 50)                         # USD/MWh

	set_feedstock_cost("demineralized_water", 2)
	set_feedstock_cost("carbon_dioxide_biogenic", 100)

	set_process_capex("electrolysis_stack_alkaline", 4000)
	set_process_opex("electrolysis_stack_alkaline", 160)
	set_process_energy("electrolysis_stack_alkaline", 51)    # MWh/t
	set_process_lifetime("electrolysis_stack_alkaline", 10)  # years
	set_process_replacement("electrolysis_stack_alkaline", 0.2)

	set_process_capex("hydrogen_electro_alkaline", 3600)
	set_process_opex("hydrogen_electro_alkaline", 145)
	set_process_energy("hydrogen_electro_alkaline", 4.0)     # MWh/t

	set_process_capex("diesel_synthesis_electro_alkaline", 1500)
	set_process_opex("diesel_synthesis_electro_alkaline", 60)
	set_process_energy("diesel_synthesis_electro_alkaline", 1.0)  # MWh/t
}
