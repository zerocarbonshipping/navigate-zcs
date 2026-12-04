# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The speed bins of a vessel: its operating points at the mean speeds it can move to.

The fleet writes them on the vessel's expectation at each time-step it manages the
vessel's speed, for the bunkering LP to choose between and for the fleet to write the
chosen mix of them as the year's operation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from navigate.core.enum_ import EnergyDemandID
    from navigate.util.types_ import FloatArray


@dataclass(frozen=True, kw_only=True)
class SpeedBins:
    """
    The operating points of one vessel of a type, one per mean speed, at a time-step.

    A bin is the vessel's route sailed for a year at one set of speeds, one per
    sailing condition. Every array holds the bins on its last axis, in the order of
    their mean speeds, the slowest first; a value per sailing condition, leg or port
    call has that axis first, in the order of the vessel's expectation.

    Attributes
    ----------
    reference_idx
        Bin of the operating point the time-step starts at, the speeds of the
        previous time-step.
    speed_mean
        Mean speed of each bin, weighted by the share of the sea time in each
        condition at the route's reference speeds, in knots.
    speeds_condition
        Speed in each condition, in knots.
    voyages
        Voyages of the route's reference trip, in voyages/year.
    time_sea_condition
        Time at sea in each condition, in days/year.
    time_port
        Time in each port call, in days/year.
    cargo_miles
        Cargo-miles delivered, in cargo-miles/year.
    cargo_miles_leg
        Cargo-miles delivered on each leg, in cargo-miles/year.
    cargo_miles_leg_nominal
        Cargo-miles on each leg at full capacity utilization, in cargo-miles/year.
    raw_energy_sea_condition
        Converter output at sea per energy demand type and condition, in GJ/year.
    raw_energy_port
        Converter output in port per energy demand type and port call, in GJ/year.
    operational_energy_sea_condition
        Raw energy at sea less the operational savings, per energy demand type and
        condition, in GJ/year.
    operational_energy_sea_leg
        Operational energy at sea per energy demand type and leg, in GJ/year.
    operational_energy_port
        Raw energy in port less the operational savings, per energy demand type and
        port call, in GJ/year.
    energy_sea_condition
        Residual energy at sea, the operational energy less what the installed
        technology saves, per energy demand type and condition, in GJ/year.
    energy_sea_leg
        Residual energy at sea per energy demand type and leg, in GJ/year.
    energy_port
        Residual energy in port per energy demand type and port call, in GJ/year.
    shore_power_potential_port
        Shore-power energy the vessel could take in each port call were shore power
        available the whole time there, in GJ/year.
    """

    reference_idx: int
    speed_mean: FloatArray
    speeds_condition: FloatArray

    # trip
    voyages: FloatArray
    time_sea_condition: FloatArray
    time_port: FloatArray

    # cargo
    cargo_miles: FloatArray
    cargo_miles_leg: FloatArray
    cargo_miles_leg_nominal: FloatArray

    # energy
    raw_energy_sea_condition: dict[EnergyDemandID, FloatArray]
    raw_energy_port: dict[EnergyDemandID, FloatArray]
    operational_energy_sea_condition: dict[EnergyDemandID, FloatArray]
    operational_energy_sea_leg: dict[EnergyDemandID, FloatArray]
    operational_energy_port: dict[EnergyDemandID, FloatArray]
    energy_sea_condition: dict[EnergyDemandID, FloatArray]
    energy_sea_leg: dict[EnergyDemandID, FloatArray]
    energy_port: dict[EnergyDemandID, FloatArray]
    shore_power_potential_port: FloatArray
