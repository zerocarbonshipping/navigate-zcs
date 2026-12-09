# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# The IMO measure's levers, named as Session 2's global fuel standard's; under 1,
# GLOBAL_STANDARD_TARGET is stricter.

Regulation "imo_nzf" {
    set_vessel_threshold("*", <Forecast("imo_nzf_threshold") * %GLOBAL_STANDARD_TARGET%>)
}

Forecast "imo_nzf_remedial_cost" {
    Multiplier = %GLOBAL_STANDARD_PENALTY%
}
