# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# A copy of simulations/scenarios/0_includes/mepc_85_3_8.inc.

# ==================================================================================================
# MEPC 85/3/8 (Australia, Canada, South Africa and United Kingdom): the GHG Fuel Intensity (GFI)
# requirement of the IMO Net-Zero Framework as approved
# ==================================================================================================
# What the proposal sets, as entered:
#   - GFI targets for 2029-2050 in gCO2e/MJ well-to-wake, from 87.70 in 2029 to 0 in 2050;
#     first target year 2029.
#   - RU price USD 380/tCO2e in 2029 and 2030. After 2030 it rises 5% a year, to USD 1,008 in 2050:
#     an assumption, not in the proposal.
#
# How it is modelled, as in every IMO scenario:
#   - Regulation "imo_nzf", the same name in every IMO scenario, so results compare across decks.
#   - Measure INTENSITY: the well-to-wake GHG intensity of the energy a vessel uses (gCO2e/MJ),
#     CO2, CH4 and N2O with methane and N2O slip, against the year's target; all fuels and
#     emissions.
#   - International vessels only (Fleet "*_international"); domestic vessels stay under EU ETS and
#     FuelEU Maritime, which every deck loads through DefaultRegulation.
#   - Jurisdiction: port_global and port_europe.
#   - Scheme FLEXIBLE: vessels that beat the target earn surplus units (SUs) and sell them to
#     vessels above it in the same year; the shortfall left over is paid at the remedial unit (RU)
#     price, which caps the SU price. Single tier; no banking, borrowing, rewards or multipliers.
#   - Foresight: the regulation is in force from the simulation start but non-binding before the
#     first target year (threshold 100 gCO2e/MJ and RU price 0), so investment decisions see the
#     targets ahead.
#   - Targets are entered one value per year, held through the year (Interpolate = PREVIOUS).

Regulation "imo_nzf" {
    Measure = INTENSITY
    Scheme = FLEXIBLE

    Scope = WTW
    IncludeSlip = TRUE

    Emissions = Emission("*")
    Fuels = Fuel("*")

    Jurisdiction = [Port("port_global"), Port("port_europe")]

    RemedialCost = Forecast("imo_nzf_remedial_cost")

    set_vessel_threshold("*", Forecast("imo_nzf_threshold"))

    set_include_vessel("*_international", TRUE)
}

# gCO2e/MJ (= kg/GJ)
Forecast "imo_nzf_threshold" {
    Table = [
        "01-01-2026",	100;
        "31-12-2028",	100;
        "01-01-2029",	87.70;
        "01-01-2030",	85.84;
        "01-01-2031",	81.73;
        "01-01-2032",	77.63;
        "01-01-2033",	73.52;
        "01-01-2034",	69.42;
        "01-01-2035",	65.31;
        "01-01-2036",	58.78;
        "01-01-2037",	52.25;
        "01-01-2038",	45.72;
        "01-01-2039",	39.19;
        "01-01-2040",	32.66;
        "01-01-2041",	29.39;
        "01-01-2042",	26.12;
        "01-01-2043",	22.86;
        "01-01-2044",	19.59;
        "01-01-2045",	16.33;
        "01-01-2046",	13.06;
        "01-01-2047",	9.80;
        "01-01-2048",	6.53;
        "01-01-2049",	3.27;
        "01-01-2050",	0.00;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}

# USD/t CO2e
Forecast "imo_nzf_remedial_cost" {
    Table = [
        "01-01-2026",	0;
        "31-12-2028",	0;
        "01-01-2029",	380;
        "01-01-2030",	380;
        "01-01-2031",	399;
        "01-01-2032",	419;
        "01-01-2033",	440;
        "01-01-2034",	462;
        "01-01-2035",	485;
        "01-01-2036",	509;
        "01-01-2037",	535;
        "01-01-2038",	561;
        "01-01-2039",	590;
        "01-01-2040",	619;
        "01-01-2041",	650;
        "01-01-2042",	682;
        "01-01-2043",	717;
        "01-01-2044",	752;
        "01-01-2045",	790;
        "01-01-2046",	829;
        "01-01-2047",	871;
        "01-01-2048",	915;
        "01-01-2049",	960;
        "01-01-2050",	1008;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}
