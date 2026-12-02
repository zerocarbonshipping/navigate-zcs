# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# ==================================================================================================
# ISWG-GHG 23/2/6 (Norway): the GHG Fuel Intensity (GFI) requirement of the IMO Net-Zero Framework
# with Norway's targets and its multiplier for zero- and near-zero-emission (ZNZ) fuels
# ==================================================================================================
# What the proposal sets, as entered:
#   - GFI targets for 2029-2050 in gCO2e/MJ well-to-wake, from 89.94 in 2029 to 0 in 2050;
#     first target year 2029.
#   - RU price USD 380/tCO2e in 2029 and 2030. After 2030 it rises 5% a year, to USD 1,008 in 2050:
#     an assumption, not in the proposal.
#   - ZNZ multiplier (ISWG-GHG 23/2/5 option 2, draft regulation 36.13): ZNZ fuels earn bonus SUs,
#     m x (93.3 - I) x E, where I is the fuel's well-to-wake intensity in a main engine as imo_nzf
#     counts it and E its energy. The multiplier m falls from 1.25 in 2029 to 0.3 by 2033 and ends
#     after 2036.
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
#
# How the ZNZ multiplier is modelled:
#   - Emission "znz_credit" with GWP 0, so it counts nowhere (EU ETS and FuelEU list their emissions
#     explicitly); imo_nzf alone sets its GWP to 1.
#   - Each eligible fuel carries a negative well-to-tank factor of znz_credit, the bonus per MJ
#     converted to tonnes per tonne of fuel with the fuel's LHV, so it lowers that fuel's intensity
#     in imo_nzf alone. A regulation sets emission factors per fuel, not per engine, so every engine
#     gets the main engine's credit, also one with more methane slip, such as an auxiliary engine.
#     Credit in gCO2e/MJ by fuel and year (0 from 2037):
#       fuel                  2029     2030     2031     2032     2033     2034     2035     2036
#       ammonia_blue          0.00     0.00   -52.70   -38.00   -23.02   -23.23     0.00     0.00
#       ammonia_electro    -116.62  -102.63   -65.31   -46.65   -27.99   -27.99   -27.99   -27.99
#       diesel_electro     -116.62  -102.63   -65.31   -46.65   -27.99   -27.99   -27.99   -27.99
#       ethanol_bio         -98.71   -88.36   -57.16   -41.48   -25.12   -25.35   -25.57   -25.79
#       methane_bio        -107.47   -96.68   -62.48   -45.31   -27.50   -27.82   -28.14   -28.35
#       methane_electro    -115.19  -101.37   -64.51   -46.08   -27.65   -27.65   -27.65   -27.65
#       methanol_bio       -107.27   -95.55   -60.99   -44.09   -26.74   -26.94   -27.14   -27.34
#       methanol_electro   -116.62  -102.63   -65.31   -46.65   -27.99   -27.99   -27.99   -27.99

Emission "znz_credit" {
    Gwp = 0
}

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

    # ZNZ multiplier (imo_nzf only)
    set_gwp("znz_credit", 1)
    set_fuel_wtt("ammonia_blue", "znz_credit", Forecast("znz_credit_ammonia_blue"))
    set_fuel_wtt("ammonia_electro", "znz_credit", Forecast("znz_credit_ammonia_electro"))
    set_fuel_wtt("diesel_electro", "znz_credit", Forecast("znz_credit_diesel_electro"))
    set_fuel_wtt("ethanol_bio", "znz_credit", Forecast("znz_credit_ethanol_bio"))
    set_fuel_wtt("methane_bio", "znz_credit", Forecast("znz_credit_methane_bio"))
    set_fuel_wtt("methane_electro", "znz_credit", Forecast("znz_credit_methane_electro"))
    set_fuel_wtt("methanol_bio", "znz_credit", Forecast("znz_credit_methanol_bio"))
    set_fuel_wtt("methanol_electro", "znz_credit", Forecast("znz_credit_methanol_electro"))
}

# gCO2e/MJ (= kg/GJ)
Forecast "imo_nzf_threshold" {
    Table = [
        "01-01-2026",	100;
        "31-12-2028",	100;
        "01-01-2029",	89.94;
        "01-01-2030",	88.82;
        "01-01-2031",	86.58;
        "01-01-2032",	84.34;
        "01-01-2033",	79.40;
        "01-01-2034",	74.45;
        "01-01-2035",	69.60;
        "01-01-2036",	64.66;
        "01-01-2037",	56.66;
        "01-01-2038",	48.66;
        "01-01-2039",	40.66;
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

# t znz_credit / t ammonia_blue (= credit gCO2e/MJ x LHV 18.8 MJ/kg / 1000)
Forecast "znz_credit_ammonia_blue" {
    Table = [
        "01-01-2026",	0.000000000;
        "01-01-2029",	0.000000000;
        "01-01-2030",	0.000000000;
        "01-01-2031",	-0.990842276;
        "01-01-2032",	-0.714454754;
        "01-01-2033",	-0.432710046;
        "01-01-2034",	-0.436736209;
        "01-01-2035",	0.000000000;
        "01-01-2036",	0.000000000;
        "01-01-2037",	0.000000000;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}

# t znz_credit / t ammonia_electro (= credit gCO2e/MJ x LHV 18.8 MJ/kg / 1000)
Forecast "znz_credit_ammonia_electro" {
    Table = [
        "01-01-2026",	0.000000000;
        "01-01-2029",	-2.192550000;
        "01-01-2030",	-1.929444000;
        "01-01-2031",	-1.227828000;
        "01-01-2032",	-0.877020000;
        "01-01-2033",	-0.526212000;
        "01-01-2034",	-0.526212000;
        "01-01-2035",	-0.526212000;
        "01-01-2036",	-0.526212000;
        "01-01-2037",	0.000000000;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}

# t znz_credit / t diesel_electro (= credit gCO2e/MJ x LHV 42.7 MJ/kg / 1000)
Forecast "znz_credit_diesel_electro" {
    Table = [
        "01-01-2026",	0.000000000;
        "01-01-2029",	-4.979887500;
        "01-01-2030",	-4.382301000;
        "01-01-2031",	-2.788737000;
        "01-01-2032",	-1.991955000;
        "01-01-2033",	-1.195173000;
        "01-01-2034",	-1.195173000;
        "01-01-2035",	-1.195173000;
        "01-01-2036",	-1.195173000;
        "01-01-2037",	0.000000000;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}

# t znz_credit / t ethanol_bio (= credit gCO2e/MJ x LHV 26.7 MJ/kg / 1000)
Forecast "znz_credit_ethanol_bio" {
    Table = [
        "01-01-2026",	0.000000000;
        "01-01-2029",	-2.635612128;
        "01-01-2030",	-2.359299005;
        "01-01-2031",	-1.526283706;
        "01-01-2032",	-1.107626877;
        "01-01-2033",	-0.670792990;
        "01-01-2034",	-0.676868022;
        "01-01-2035",	-0.682821168;
        "01-01-2036",	-0.688652426;
        "01-01-2037",	0.000000000;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}

# t znz_credit / t methane_bio (= credit gCO2e/MJ x LHV 50.0 MJ/kg / 1000)
Forecast "znz_credit_methane_bio" {
    Table = [
        "01-01-2026",	0.000000000;
        "01-01-2029",	-5.373400175;
        "01-01-2030",	-4.833864065;
        "01-01-2031",	-3.123905839;
        "01-01-2032",	-2.265511689;
        "01-01-2033",	-1.375204275;
        "01-01-2034",	-1.391054933;
        "01-01-2035",	-1.406905590;
        "01-01-2036",	-1.417395185;
        "01-01-2037",	0.000000000;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}

# t znz_credit / t methane_electro (= credit gCO2e/MJ x LHV 50.0 MJ/kg / 1000)
Forecast "znz_credit_methane_electro" {
    Table = [
        "01-01-2026",	0.000000000;
        "01-01-2029",	-5.759578125;
        "01-01-2030",	-5.068428750;
        "01-01-2031",	-3.225363750;
        "01-01-2032",	-2.303831250;
        "01-01-2033",	-1.382298750;
        "01-01-2034",	-1.382298750;
        "01-01-2035",	-1.382298750;
        "01-01-2036",	-1.382298750;
        "01-01-2037",	0.000000000;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}

# t znz_credit / t methanol_bio (= credit gCO2e/MJ x LHV 19.9 MJ/kg / 1000)
Forecast "znz_credit_methanol_bio" {
    Table = [
        "01-01-2026",	0.000000000;
        "01-01-2029",	-2.134597274;
        "01-01-2030",	-1.901532961;
        "01-01-2031",	-1.213660093;
        "01-01-2032",	-0.877394321;
        "01-01-2033",	-0.532118985;
        "01-01-2034",	-0.536089174;
        "01-01-2035",	-0.540059363;
        "01-01-2036",	-0.544029552;
        "01-01-2037",	0.000000000;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}

# t znz_credit / t methanol_electro (= credit gCO2e/MJ x LHV 19.9 MJ/kg / 1000)
Forecast "znz_credit_methanol_electro" {
    Table = [
        "01-01-2026",	0.000000000;
        "01-01-2029",	-2.320837500;
        "01-01-2030",	-2.042337000;
        "01-01-2031",	-1.299669000;
        "01-01-2032",	-0.928335000;
        "01-01-2033",	-0.557001000;
        "01-01-2034",	-0.557001000;
        "01-01-2035",	-0.557001000;
        "01-01-2036",	-0.557001000;
        "01-01-2037",	0.000000000;
    ]
    Interpolate = PREVIOUS
    Extrapolate = FLAT
}
