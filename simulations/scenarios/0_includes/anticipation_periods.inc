# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# ==================================================================================================
# Anticipation periods: the look-ahead of every scenario
# ==================================================================================================
# The bunkering the fleets and producers foresee at each time step holds every date of its first
# five years, then one date per five calendar years (BunkerOptions in the reference manual). Each
# time step's bunkering problem is so smaller and faster to solve, at a coarser look-ahead; results
# are still written for every year. Without this include the foreseen bunkering holds every date.

BunkerOptions {
    AnnualAnticipation = 5
    AnticipationPeriod = 5
}
