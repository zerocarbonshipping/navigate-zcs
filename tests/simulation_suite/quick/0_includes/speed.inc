# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# Speed settings of the base fleet as the library's fleets carry them, read
# only where speed management is allowed: the route's speed is taken as the
# optimum at the start, and speed moves by at most half a knot a year.
Fleet "container_15000_teu" {
	RouteSpeedOptimal = TRUE
	MaximumSpeedChange = 0.5            # knots/year
}
