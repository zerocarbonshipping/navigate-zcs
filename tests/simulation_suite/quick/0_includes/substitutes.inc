# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# A second green drop-in fuel for the base fleet's oil vessels beside the
# e-diesel of green_fuel_supply.inc: FAME from used cooking oil, made by a
# producer of its own. Its pinned economics make it cheaper per GJ than
# e-diesel, to build and to run, and its producer may add one plant a year,
# about 3.7 PJ of yearly production, less than the fleet's need for green fuel
# grows each year from 2030: its EPC sector is held at the capital of one plant
# a year, 109,575 t/year of nameplate capacity at 300 USD per t/year, with no
# margin, growth or decay, so its capacity stays one plant's capital and its
# slots cost nothing. Its well-to-tank CO2 is pinned at the ports to
# offset its tank-to-wake CO2, as e-diesel's is, so a GJ of either counts the
# same under the intensity standard.
Import Fuel "fatty_acid_methyl_ester"

Port "*" {
	set_fuel_wtt("fatty_acid_methyl_ester", "carbon_dioxide", -2.84)  # t/t
}

Copy Plant "plant_fatty_acid_methyl_ester" "plant_fame_europe"

Plant "plant_fame_europe" {
	Region = Region("europe")
	Source = Source("renewable")
	Capacity = 300                      # t/day
	LeadTime = 1                        # years
	Lifetime = 30                       # years
	Uptime = 0.9
}

Producer "epc_fame" {
	Plants = [Plant("plant_fame_europe")]

	EpcCapacity = 32872500              # USD/year
	EpcMargin = 0
	EpcNormalUtilization = 0.8
	EpcTiers = 10
	EpcMaximumGrowth = 0                # 1/year
	EpcDecay = 0                        # 1/year
	EpcIdleShare = [1]
	EpcIdleDecay = [0]                  # 1/year

	set_export_weight("*", 1)
}

Import Process "fatty_acid_methyl_ester_synthesis"
Import Feedstock "used_cooking_oil"
Import Feedstock "methanol_grey"

# USD/t unless noted
Region "europe" {
	set_feedstock_cost("used_cooking_oil", 1100)
	set_feedstock_cost("methanol_grey", 400)

	set_process_capex("fatty_acid_methyl_ester_synthesis", 300)
	set_process_opex("fatty_acid_methyl_ester_synthesis", 300)
	set_process_energy("fatty_acid_methyl_ester_synthesis", 0.3)  # MWh/t
}
