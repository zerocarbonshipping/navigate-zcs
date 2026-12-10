# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# INVENTED INPUT, not evidence: a shaft generator the library does not hold,
# carried by half of the base fleet's vessels at every age, so that the fleet
# is one technology mix whose vessels carry it or not. Its CAPEX is set so high
# that newbuilds and retrofits install it only at the tail of the choice, and
# the share carrying it changes slowly, through scrapping and newbuilds. The
# power it moves from the propulsion to the electrical demand is up to the
# deck. Under speed management, the bunkering may move the fleet's work to
# faster bins, where the transfer covers the whole electrical demand.
Technology "shaft_generator_invented" {
	Capex = 1e9                         # USD, invented
}

# share of the vessels carrying it (x = age in years; y = fraction), invented
Curve "shaft_generator_invented_share" {
	Table = [
		0,	0.5;
		30,	0.5;
	]
}

Fleet "container_15000_teu" {
	Technologies = [Technology("shaft_generator_invented")]

	set_initial_technology_share("*", "shaft_generator_invented", Curve("shaft_generator_invented_share"))

	TechnologySensitivity = 2
}
