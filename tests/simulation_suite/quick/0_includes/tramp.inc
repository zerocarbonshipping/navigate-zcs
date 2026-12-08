# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The base vessel on a tramp route between the two ports in place of the liner:
# laden at 18 knots for 40 % of its sea time and in ballast at 15 knots for
# 60 %, on every leg but the shuttle within port_europe, which sails at one
# utilization. The sailing conditions differ in utilization, so a mean speed
# that shifts the miles between them shifts the cargo-miles between the legs,
# and the nominal cargo-miles against the actual ones.
Route "tramp" {
	RouteType = TRAMP
	Ports = [Port("port_global"), Port("port_europe")]

	TimeAtSea = 0.7
	set_port_calls("port_global", 10)
	set_port_calls("port_europe", 5)
	set_distance_share("*", "*", 1)

	set_speed("*", "*", Curve("tramp_speeds"))
	set_utilization("*", "*", Curve("tramp_utilizations"))
	set_utilization("port_europe", "port_europe", 0.6)
}

# share of the sea time sailed at each speed (x = knots; y = fraction)
Curve "tramp_speeds" {
	Table = [
		15,	0.6;
		18,	0.4;
	]
}

# utilization at each speed (x = knots; y = fraction)
Curve "tramp_utilizations" {
	Table = [
		15,	0.0;
		18,	0.9;
	]
}

Vessel "container_15000_teu_ice_oil" {
	Route = Route("tramp")
}
