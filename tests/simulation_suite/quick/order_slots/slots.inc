# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The producer may order one plant a year, of three types: orders.inc's, a
# copy of it, and a copy delivered one year after its order. Its EPC sector is
# held at the capital of one plant of any of them a year, 36,525 t/year at
# 6,000 USD per t/year: no margin, growth or decay, so its capacity stays one
# plant's capital and its slots cost nothing.
Copy Plant "plant_ediesel" "plant_ediesel_twin"
Copy Plant "plant_ediesel" "plant_ediesel_fast"

Plant "plant_ediesel_fast" {
	LeadTime = 1                        # years
}

Producer "epc_ediesel" {
	Plants = [Plant("plant_ediesel"), Plant("plant_ediesel_twin"), Plant("plant_ediesel_fast")]

	EpcCapacity = 219150000             # USD/year
	EpcMargin = 0
	EpcNormalUtilization = 0.8
	EpcTiers = 10
	EpcMaximumGrowth = 0                # 1/year
	EpcDecay = 0                        # 1/year
	EpcIdleShare = [1]
	EpcIdleDecay = [0]                  # 1/year
}
