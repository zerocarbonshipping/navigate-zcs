# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The standard pauses at 70 kg/GJ from 2034 to 2042, then falls to 10 in 2050,
# so the plants ordered for it stop for eight years; the producer's EPC sector
# starts at 800 MUSD a year.
Forecast "intensity_standard_threshold" {
	Table = [
		"01-01-2026",	100;
		"01-01-2030",	90;
		"01-01-2034",	70;
		"01-01-2042",	70;
		"01-01-2050",	10;
	]

	Extrapolate = FLAT
}

Producer "epc_ediesel" {
	EpcCapacity = 800e6                 # USD/year
}
