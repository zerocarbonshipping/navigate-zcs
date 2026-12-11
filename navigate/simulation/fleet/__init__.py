# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The shipowner domain: operation, decisions and per-step expectations others read."""

from __future__ import annotations

from navigate.simulation.fleet.booking import (
    book_energy,
    record_last_plans,
    warn_negative_bookings,
)
from navigate.simulation.fleet.charter import (
    calculate_asset_charter,
    calculate_cargo_charter,
)
from navigate.simulation.fleet.conversion import (
    calculate_fuel_type_spare,
    perform_fuel_conversions,
)
from navigate.simulation.fleet.expectation import (
    calculate_fleet_evolution_expectation,
    calculate_fleet_expectations,
)
from navigate.simulation.fleet.fuel_option import (
    check_fuel_options,
    determine_fuel_type,
)
from navigate.simulation.fleet.initialization import (
    assign_vessels_to_fleets,
    initialize_existing_fleet,
)
from navigate.simulation.fleet.post_process import (
    complete_fleet_results,
    complete_global_fleet_results,
    complete_vessel_results,
)
from navigate.simulation.fleet.power import verify_power_capacity, verify_speed_limits
from navigate.simulation.fleet.results import (
    record_booking_cap_prices,
    record_fleet_results,
    record_vessel_results,
)
from navigate.simulation.fleet.scrapping import perform_primary_scrapping
from navigate.simulation.fleet.ship_year_cost import (
    calibrate_ship_year_costs,
    update_ship_year_costs,
)
from navigate.simulation.fleet.shore_power import calculate_vessel_shore_power_limits
from navigate.simulation.fleet.speed import (
    apply_speed_decisions,
    calculate_speed_bins,
    rebuild_energy_demand,
    record_speed_decisions,
    update_operations,
)
from navigate.simulation.fleet.speed_range import (
    SpeedLimits,
    SpeedRange,
    derive_speed_limits,
    derive_speed_ranges,
)
from navigate.simulation.fleet.technology_adoption import (
    perform_technology_installation,
    transfer_technology_charter_rate,
)
from navigate.simulation.fleet.technology_effect import update_energy_demand
from navigate.simulation.fleet.trade import close_trade_gap
