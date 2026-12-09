# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The plant's CAPEX halves from 2030 to 2040.
Region "ediesel_region" {
	set_process_capex("ediesel_synthesis", Forecast("ediesel_capex_falling"))
}

Forecast "ediesel_capex_falling" {
	Table = [
		"01-01-2030",	6000;
		"01-01-2040",	3000;
	]

	Extrapolate = FLAT
}
