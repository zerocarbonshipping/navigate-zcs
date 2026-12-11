# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The nine energy-saving technologies of the library's 15,000 TEU fleet on the
# base fleet, at the library's initial shares, each the same at every age, so
# that the fleet starts as one technology mix. The fleet installs them on
# newbuilds and retrofits them at each vessel's retrofit window, every five
# years of age, as far as they pay back; newbuilds and retrofits split the
# fleet into mixes that save different amounts. The kite, which adds power, is
# the one technology part of a vessel carries whole.
Import Technology "air_lubrication_container_15000_teu"
Import Technology "exhaust_gas_boiler_ae_container_15000_teu"
Import Technology "hull_painting_container_15000_teu"
Import Technology "kite_container_15000_teu"
Import Technology "lighting_system_container_15000_teu"
Import Technology "propeller_improvement_devices_container_15000_teu"
Import Technology "shaft_motor_container_15000_teu"
Import Technology "variable_frequency_drive_container_15000_teu"
Import Technology "waste_heat_recovery_system_container_15000_teu"

Fleet "container_15000_teu" {
	Technologies = [
		Technology("air_lubrication_container_15000_teu"),
		Technology("exhaust_gas_boiler_ae_container_15000_teu"),
		Technology("hull_painting_container_15000_teu"),
		Technology("kite_container_15000_teu"),
		Technology("lighting_system_container_15000_teu"),
		Technology("propeller_improvement_devices_container_15000_teu"),
		Technology("shaft_motor_container_15000_teu"),
		Technology("variable_frequency_drive_container_15000_teu"),
		Technology("waste_heat_recovery_system_container_15000_teu")
	]

	set_initial_technology_share("*", "air_lubrication_container_15000_teu", Curve("uptake_air_lubrication_container_15000_teu"))
	set_initial_technology_share("*", "exhaust_gas_boiler_ae_container_15000_teu", Curve("uptake_exhaust_gas_boiler_ae_container_15000_teu"))
	set_initial_technology_share("*", "hull_painting_container_15000_teu", Curve("uptake_hull_painting_container_15000_teu"))
	set_initial_technology_share("*", "kite_container_15000_teu", Curve("uptake_kite_container_15000_teu"))
	set_initial_technology_share("*", "lighting_system_container_15000_teu", Curve("uptake_lighting_system_container_15000_teu"))
	set_initial_technology_share("*", "propeller_improvement_devices_container_15000_teu", Curve("uptake_propeller_improvement_devices_container_15000_teu"))
	set_initial_technology_share("*", "shaft_motor_container_15000_teu", Curve("uptake_shaft_motor_container_15000_teu"))
	set_initial_technology_share("*", "variable_frequency_drive_container_15000_teu", Curve("uptake_variable_frequency_drive_container_15000_teu"))
	set_initial_technology_share("*", "waste_heat_recovery_system_container_15000_teu", Curve("uptake_waste_heat_recovery_system_container_15000_teu"))

	TechnologySensitivity = 2
	RetrofitInterval = 5                # years
}
