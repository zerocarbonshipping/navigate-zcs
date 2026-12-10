# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# the power the shaft generator moves to the electrical demand (x = load of the
# propulsion converter, fraction of its capacity; y = MW), invented
Curve "shaft_generator_invented_transfer" {
	Table = [
		0,	0;
		1,	9;
	]
}

Technology "shaft_generator_invented" {
	set_power_transfer(PROPULSION, ELECTRICAL, Curve("shaft_generator_invented_transfer"))
}
