# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The producer's biogenic CO2 is limited, the limit rising in steps from
# 2030 to 2040.
Producer "epc_ediesel" {
	set_feed_limit("carbon_dioxide_biogenic", Forecast("ediesel_co2_limit"))
}

Forecast "ediesel_co2_limit" {
	Table = [
		"01-01-2026",	0;
		"01-01-2030",	1e6;
		"01-01-2035",	2e6;
		"01-01-2040",	3e6;
	]

	Interpolate = PREVIOUS
	Extrapolate = FLAT
}
