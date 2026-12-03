# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The intensity standard of regulation.inc as one step in 2035, from above
# oil's well-to-wake CO2 intensity (about 92 kg/GJ) to 70 kg/GJ, which the LNG
# design of lng_vessels.inc meets (about 66 kg/GJ) and the oil design does not.
Forecast "intensity_standard_threshold" {
	Table = [
		"01-01-2026",	100;
		"01-01-2034",	100;
		"01-01-2035",	70;
	]
}
