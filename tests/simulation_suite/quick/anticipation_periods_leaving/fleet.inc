# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The oil type is not allowed as a newbuild and is scrapped at 12% of the
# initial fleet a year, so it leaves the fleet in 2035; the methane type builds.
Fleet "container_15000_teu" {
	set_allow_newbuild("container_15000_teu_ice_oil", FALSE)
	FixedScrapRate = 0.12
}
