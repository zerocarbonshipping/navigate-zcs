# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# An EPC sector held at the capital of one plant_diesel_europe a year, 36,525
# t/year of nameplate capacity at 5,300 USD per t/year: no margin, growth or
# decay, so its capacity stays one plant's capital and its slots cost nothing.
Producer "epc_diesel" {
	EpcCapacity = 193582500             # USD/year
	EpcMargin = 0
	EpcNormalUtilization = 0.8
	EpcTiers = 10
	EpcMaximumGrowth = 0                # 1/year
	EpcDecay = 0                        # 1/year
	EpcIdleShare = [1]
	EpcIdleDecay = [0]                  # 1/year
}
