# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# Speed management of the base fleet with no calibration and no limit: a
# ship-year costs the charter alone, and the speed may move anywhere within
# the vessel's technical limits in one year.
Fleet "container_15000_teu" {
	AllowSpeedManagement = TRUE
	RouteSpeedOptimal = FALSE
	MaximumSpeedChange = INF            # knots/year
}
