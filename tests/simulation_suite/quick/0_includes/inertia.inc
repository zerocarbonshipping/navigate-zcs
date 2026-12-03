# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The intensity standard of regulation.inc as one step in 2030, from above
# oil's intensity to far below it, so the fleet switches from oil to e-diesel
# in one year where nothing holds it back.
Forecast "intensity_standard_threshold" {
	Table = [
		"01-01-2026",	100;
		"01-01-2029",	100;
		"01-01-2030",	20;
	]
}
