# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# A well-to-wake CO2 intensity standard at both ports, met vessel by vessel.
# Its threshold falls linearly from 100 kg/GJ in 2026, above fossil oil's
# intensity of about 92, to 90 in 2030 and 10 in 2050, so from 2030 a fleet
# blends in more and more green fuel where it has one. The remedial cost lies
# above e-diesel's abatement cost, so complying pays.
Regulation "intensity_standard" {
	Measure = INTENSITY
	Scheme = INDIVIDUAL
	Scope = WTW

	Emissions = Emission("carbon_dioxide")
	Fuels = Fuel("*")
	Jurisdiction = [Port("port_global"), Port("port_europe")]

	RemedialCost = 1000                 # USD/t CO2

	set_include_vessel("*", TRUE)
	set_vessel_threshold("*", Forecast("intensity_standard_threshold"))
}

Forecast "intensity_standard_threshold" {
	Table = [
		"01-01-2026",	100;
		"01-01-2030",	90;
		"01-01-2050",	10;
	]

	Extrapolate = FLAT
}
