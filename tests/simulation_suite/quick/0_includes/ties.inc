# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# A twin of fossil oil: the same fuel under a second name, at the same price
# and upstream emissions at both ports. Every vessel is indifferent between
# the two, so how the oil it burns splits between them is not decided by cost.
Copy Fuel "fossil_fuel_oil" "fossil_fuel_oil_twin"

Port "*" {
	set_fuel_price("fossil_fuel_oil_twin", Forecast("fossil_fuel_oil_price_global"))
	set_fuel_wtt("fossil_fuel_oil_twin", "carbon_dioxide", Forecast("fossil_fuel_oil_wtt_carbon_dioxide"))
}
