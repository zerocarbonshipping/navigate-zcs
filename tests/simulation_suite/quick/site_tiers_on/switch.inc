# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# Sites for ten plants at the plant's own CAPEX, ten more at 1.2 times it and
# any number at 1.5 times it.
Plant "plant_ediesel" {
	SiteCapacity = [1000, 1000, INF]    # t/day
	SiteCapexFactor = [1, 1.2, 1.5]
}
