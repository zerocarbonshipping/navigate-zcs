# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# Half the base fleet starts on the LNG design of lng_vessels.inc. LNG's
# well-to-wake CO2 intensity (about 66 kg/GJ) lies below oil's (about
# 92 kg/GJ), so while the intensity standard's threshold lies between the two,
# the LNG vessels comply on LNG alone and the oil vessels do not.
Fleet "container_15000_teu" {
	InitialSplit = [0.5, 0.5]
	InitialAgeDistribution = [
		Curve("age_dist_container_15000_teu_oil"),
		Curve("age_dist_container_15000_teu_oil")
	]
}
