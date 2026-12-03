# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# One library energy-saving technology the base fleet may install, on
# newbuilds and by retrofit, none of it installed at the start. It saves 3% of
# the propulsion energy for 0.2 MUSD, so it pays back on most vessels, and
# every vessel reaches a retrofit window every five years of age.
Import Technology "propeller_improvement_devices_container_15000_teu"

Fleet "container_15000_teu" {
	Technologies = [Technology("propeller_improvement_devices_container_15000_teu")]

	TechnologySensitivity = 2
	RetrofitInterval = 5                # years
}
