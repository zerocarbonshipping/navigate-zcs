# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The plant of orders.inc takes biogenic CO2 as its one feed, 3.2 t a ton of
# fuel, at no cost, so its economics stay those of orders.inc.
Import Feedstock "carbon_dioxide_biogenic"

Process "ediesel_synthesis" {
	Feeds = [Feedstock("carbon_dioxide_biogenic")]
	Conversions = [3.2]
}

Region "ediesel_region" {
	set_feedstock_cost("carbon_dioxide_biogenic", 0)
}
