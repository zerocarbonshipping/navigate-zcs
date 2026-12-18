# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# General nodes: ModelDefinition, BunkerOptions
#
# Attributes covered:
#   ModelDefinition: StartDate, EndDate, DiscountRate, EmissionsLifetime, Currency
#   BunkerOptions:   Solver, SolverMethod, SolutionTolerance, Threads,
#                    AnnualAnticipation, AnticipationPeriod

ModelDefinition {
	StartDate = "01/01/2024"
	EndDate = "01/01/2034"
	DiscountRate = 0.05
	EmissionsLifetime = 20
	Currency = "EUR"
}

BunkerOptions {
	Solver = AUTOMATIC
	SolverMethod = DETERMINISTIC
	SolutionTolerance = 1e-6
	Threads = 0
	AnnualAnticipation = 2
	AnticipationPeriod = 3
}
