# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# ==================================================================================================
# MEPC 85/7/30 (Djibouti et al.): a GHG Fuel Intensity (GFI) requirement with five-yearly targets
# and detention in place of remedial units
# ==================================================================================================
# What the proposal sets, as entered:
#   - GFI targets in gCO2e/MJ well-to-wake, stepping every five years: 91.43 from 2030, 87.70 from
#     2035, 79.77 from 2040, 64.38 from 2045 and 35.45 in 2050; first target year 2030.
#   - No remedial units: a vessel that misses its target is detained. Detention is modelled as an
#     RU price of USD 10,000/tCO2e from 2030, a proxy high enough that vessels comply; higher values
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
        "31-12-2029",	100;
        "01-01-2030",	91.43;
        "01-01-2031",	91.43;
        "01-01-2032",	91.43;
        "01-01-2033",	91.43;
        "01-01-2034",	91.43;
        "01-01-2035",	87.70;
        "01-01-2036",	87.70;
        "01-01-2037",	87.70;
        "01-01-2038",	87.70;
        "01-01-2039",	87.70;
        "01-01-2040",	79.77;
        "01-01-2041",	79.77;
        "01-01-2042",	79.77;
        "01-01-2043",	79.77;
        "01-01-2044",	79.77;
        "01-01-2045",	64.38;
        "01-01-2046",	64.38;
        "01-01-2047",	64.38;
        "01-01-2048",	64.38;
        "01-01-2049",	64.38;
        "01-01-2050",	35.45;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}

# USD/t CO2e
Forecast "imo_nzf_remedial_cost" {
    Table = [
        "01-01-2026",	0;
        "31-12-2029",	0;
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
