# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# A well-to-wake CO2 standard per nominal cargo-mile at port_europe, met
# vessel by vessel: a leg within the jurisdiction counts whole, a leg to or
# from it half, a leg outside it not at all. Its threshold falls from
# 50 g/nominal cargo-mile in 2026, about the oil vessel's at its route's
# speeds, to 45 in 2030 and 20 in 2050. The remedial cost lies above
# e-diesel's abatement cost, so the vessel blends in e-diesel to comply.
Regulation "transport_standard" {
	Measure = TRANSPORT_NOMINAL
	Scheme = INDIVIDUAL
	Scope = WTW

	Emissions = Emission("carbon_dioxide")
	Fuels = Fuel("*")
	Jurisdiction = [Port("port_europe")]
	IntraFraction = 1
	InterFraction = 0.5
	ExtraFraction = 0

	RemedialCost = 1000                 # USD/t CO2

	set_include_vessel("*", TRUE)
	set_vessel_threshold("*", Forecast("transport_standard_threshold"))
}

Forecast "transport_standard_threshold" {
	Table = [
		"01-01-2026",	50;
		"01-01-2030",	45;
		"01-01-2050",	20;
	]

	Extrapolate = FLAT
}
