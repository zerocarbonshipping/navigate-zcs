# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The LNG design of lng_vessels.inc may not be built, so the fleet can gain
# LNG vessels only by converting oil vessels. LNG comes from the liquid
# market, so its supply counts in full and never caps a conversion. Every
# vessel reaches a conversion window every five years of age from age five.
Fleet "container_15000_teu" {
	set_allow_newbuild("container_15000_teu_ice_methane", FALSE)

	RetrofitInterval = 5                # years
	MinimumConversionAge = 5            # years
	ConversionSensitivity = 2
}
