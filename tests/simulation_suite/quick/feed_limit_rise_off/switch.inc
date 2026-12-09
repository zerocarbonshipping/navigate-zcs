# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The producer's biogenic CO2 is unlimited.
Producer "epc_ediesel" {
	set_feed_limit("carbon_dioxide_biogenic", INF)
}
