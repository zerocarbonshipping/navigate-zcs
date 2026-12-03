# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# E-diesel as a liquid-market fuel at a pinned price: a drop-in green fuel the
# base fleet's oil vessels can burn, in unlimited supply. Its well-to-tank CO2
# offsets its tank-to-wake CO2, so its well-to-wake intensity is zero.
Import Fuel "diesel_electro"

Fuel "diesel_electro" {
	LiquidMarket = TRUE
}

Port "*" {
	set_fuel_price("diesel_electro", 2000)                       # USD/t
	set_fuel_wtt("diesel_electro", "carbon_dioxide", -3.206)     # t/t
}
