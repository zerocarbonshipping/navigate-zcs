# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# What the horizon decks share past regulation.inc: the run reports to 2050,
# the last date of DefaultTimeStepYearly, while the expected bunkering looks
# ahead to the last Date of the deck, which a deck sets past 2050; and the
# intensity standard keeps tightening past 2050, from 10 kg/GJ to 0 in 2065,
# where it stays, so that each Date past 2050 up to 2065 holds a tighter
# standard than the year before.
ModelDefinition {
	EndDate = "01-01-2050"
}

Forecast "intensity_standard_threshold" {
	Table = [
		"01-01-2026",	100;
		"01-01-2030",	90;
		"01-01-2050",	10;
		"01-01-2065",	0;
	]
}
