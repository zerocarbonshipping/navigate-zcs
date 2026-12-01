# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

Port "*" {
	set_bunkering_inertia("*", 0.0)
}

# Fleet decision-process calibration.
#
# Each sensitivity is an odds ratio against a fixed reference change. For the cost-based choices
# (lower-is-better levelized cost of transport) a value below 1 penalizes a 10% higher cost. For the
# fuel conversion (higher-is-better NPV) a value above 1 rewards an NPV advantage equal to 5% of the
# summed ship Capex. For the choice to install a technology (higher-is-better saving relative to its
# cost) a value above 1 rewards a saving 10% higher relative to the cost; half the vessels install a
# technology that saves what it costs. A value of 1 means no preference.
Fleet "*" {
	Inertia = 0.0
	FuelSensitivity = 0.75         # a 10% higher cost gives 25% lower odds of a fuel type
	VariantSensitivity = 0.75         # a 10% higher cost gives 25% lower odds of a technology variant
	ConversionSensitivity = 2       # an NPV advantage of 5% of ship Capex doubles the odds
	TechnologySensitivity = 2           # a saving 10% higher relative to the cost doubles the odds of installing
}

# Producer decision-process calibration.
#
# FuelSensitivity is higher-is-better (odds for a 10% higher expected demand); VariantSensitivity
# is lower-is-better (odds for a 10% higher levelized cost of fuel). A value of 1 means no preference.
Producer "*" {
	FuelSensitivity = 1.25        # a 10% higher expected demand gives 1.25x the odds of a pathway
	VariantSensitivity = 0.75          # a 10% higher LCoF gives 25% lower odds of a plant
}
