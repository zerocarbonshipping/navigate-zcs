# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# DEVELOPMENT ASSUMPTION, not evidence the library holds: an EPC sector for the
# library's epc_global and epc_bio, with values chosen as reasonable for the
# suite's large runs until the library holds Navigate's own inputs. The DSL has
# no block for every producer, so each is named. epc_fame_europe has no sector.
#
# epc_global's capacity is the capital of the plants a year the library's
# forecasts epc_global_capacity_mid times epc_global_share_shipping give for
# 2027, the first Date that orders: 8.3125 plants at the mean capital to build
# over its plant types in 2027, 917,529,855 USD, the same in the three large
# decks.
#
# epc_bio's capacity is not the plants a year of the library's forecast
# epc_bio_maximum_development, 625 in 2027, which at the mean capital to build
# of 135,358,180 USD would be 84.6 bn USD a year, five times the record the
# world invested in biofuels, 16 bn USD in 2025 (IEA, World Energy Investment
# 2025). That record is taken as the sector at its normal utilization,
# 16 / 0.8 = 20 bn USD a year, times shipping's share of 0.5 that the library's
# epc_global_share_shipping gives.
#
# The rates, the same for both:
# - EpcMargin: operating margins of process-plant contractors run 2 to 8%
#   through the cycle, and a textbook contractor's fee is 2 to 6% of fixed
#   capital.
# - EpcNormalUtilization and EpcTiers: the long-run capacity utilization of
#   manufacturing is 78% (Federal Reserve, G.17).
# - EpcMaximumGrowth: contractors' headcount grew 10 to 20% a year in booms.
# - EpcDecay: retirement alone takes 2.5 to 3% of the staff a year.
# - EpcIdleShare and EpcIdleDecay: contractors cut 6 to 17% of their staff a
#   year after the oil price fell in 2014; at 55% utilization these rates lose
#   9.5% of capacity a year.

Producer "epc_global" {
	EpcCapacity = 7.627e9               # USD/year
	EpcMargin = 0.05
	EpcNormalUtilization = 0.8
	EpcTiers = 10
	EpcMaximumGrowth = 0.2              # 1/year
	EpcDecay = 0.05                     # 1/year
	EpcIdleShare = [0.5, 0.5]
	EpcIdleDecay = [0.1, 0.2]           # 1/year
}

Producer "epc_bio" {
	EpcCapacity = 1.0e10                # USD/year
	EpcMargin = 0.05
	EpcNormalUtilization = 0.8
	EpcTiers = 10
	EpcMaximumGrowth = 0.2              # 1/year
	EpcDecay = 0.05                     # 1/year
	EpcIdleShare = [0.5, 0.5]
	EpcIdleDecay = [0.1, 0.2]           # 1/year
}
