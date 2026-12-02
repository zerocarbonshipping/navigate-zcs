# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# ==================================================================================================
# MEPC 85/3/17 (Liberia): a GHG Fuel Intensity (GFI) requirement with a slower target path and
# detention in place of remedial units
# ==================================================================================================
# What the proposal sets, as entered:
#   - GFI targets for 2029-2050 in gCO2e/MJ well-to-wake, from 94.87 in 2029 to 55.92 in 2050;
#     first target year 2029.
#   - No remedial units: a vessel that misses its target is detained. Detention is modelled as an
#     RU price of USD 10,000/tCO2e from 2029, a proxy high enough that vessels comply; higher values
#     made the model unstable. RU payments in the results are this proxy, not a real cost.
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
        "01-01-2029",	94.87;
        "01-01-2030",	94.26;
        "01-01-2031",	93.65;
        "01-01-2032",	93.04;
        "01-01-2033",	92.43;
        "01-01-2034",	90.28;
        "01-01-2035",	88.14;
        "01-01-2036",	85.99;
        "01-01-2037",	83.84;
        "01-01-2038",	81.69;
        "01-01-2039",	79.55;
        "01-01-2040",	77.40;
        "01-01-2041",	75.25;
        "01-01-2042",	73.10;
        "01-01-2043",	70.95;
        "01-01-2044",	68.81;
        "01-01-2045",	66.66;
        "01-01-2046",	64.51;
        "01-01-2047",	62.36;
        "01-01-2048",	60.22;
        "01-01-2049",	58.07;
        "01-01-2050",	55.92;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}

# USD/t CO2e
Forecast "imo_nzf_remedial_cost" {
    Table = [
        "01-01-2026",	0;
        "31-12-2028",	0;
        "01-01-2029",	10000;
        "01-01-2030",	10000;
        "01-01-2031",	10000;
        "01-01-2032",	10000;
        "01-01-2033",	10000;
        "01-01-2034",	10000;
        "01-01-2035",	10000;
        "01-01-2036",	10000;
        "01-01-2037",	10000;
        "01-01-2038",	10000;
        "01-01-2039",	10000;
        "01-01-2040",	10000;
        "01-01-2041",	10000;
        "01-01-2042",	10000;
        "01-01-2043",	10000;
        "01-01-2044",	10000;
        "01-01-2045",	10000;
        "01-01-2046",	10000;
        "01-01-2047",	10000;
        "01-01-2048",	10000;
        "01-01-2049",	10000;
        "01-01-2050",	10000;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}
