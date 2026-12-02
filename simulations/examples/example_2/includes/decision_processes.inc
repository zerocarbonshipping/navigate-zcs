# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# --------------------------- DECISION PROCESSES ----------------------------------
#
# This file defines how quickly the fleet and producers can adopt new fuels or technologies
# over time. These settings act as behavioral levers, influencing the model’s flexibility 
# in switching between fuels or retrofitting ships.
#
# -----------------------------------------------------------------------------------

Fleet "bulk_carrier_handysize" {
	# Decision sensitivities for newbuilds (odds ratios)
	FuelSensitivity = 0.5      # Between engine fuel types: a 10% higher LCOT halves the odds
	VariantSensitivity = 0.5      # Within a single engine fuel type
	TechnologySensitivity = 2       # Energy efficiency: a saving 10% higher relative to the cost doubles the odds of installing
}

Producer "producer_fame" {
	# Decision sensitivities for split between plants
    FuelSensitivity = 1.25 # Between fuel pathways: a 10% higher expected demand gives 1.25x the odds
    VariantSensitivity = 0.5    # Within a pathway: a 10% higher LCoF halves the odds
}
