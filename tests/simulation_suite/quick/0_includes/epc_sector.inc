# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The testing rates of an EPC sector for the producer of orders.inc. They are
# inert until a deck gives the producer a finite, positive EpcCapacity.
Producer "epc_ediesel" {
	EpcMargin = 0.05
	EpcNormalUtilization = 0.8
	EpcTiers = 10
	EpcMaximumGrowth = 0.3              # 1/year
	EpcDecay = 0.05                     # 1/year
	EpcIdleShare = [0.5, 0.5]
	EpcIdleDecay = [0.1, 0.2]           # 1/year
}
