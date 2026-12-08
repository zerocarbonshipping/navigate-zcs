# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The producer may order one plant a year, of three types: orders.inc's, a
# copy of it, and a copy delivered one year after its order.
Copy Plant "plant_ediesel" "plant_ediesel_twin"
Copy Plant "plant_ediesel" "plant_ediesel_fast"

Plant "plant_ediesel_fast" {
	LeadTime = 1                        # years
}

Producer "epc_ediesel" {
	Plants = [Plant("plant_ediesel"), Plant("plant_ediesel_twin"), Plant("plant_ediesel_fast")]

	MaximumDevelopment = 1              # plants/year
}
