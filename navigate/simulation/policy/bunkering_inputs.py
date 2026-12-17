# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The allowances and spend coefficients each regulation gives the bunkering LP."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import RegulationMeasureID
from navigate.simulation.policy.measure import calculate_measure_per_cargo_mile
from navigate.util import TON_TO_KG

if TYPE_CHECKING:
    from navigate.core.nodes.regulation import Regulation
    from navigate.core.nodes.vessel import Vessel
    from navigate.util.types_ import FloatLike


def calculate_regulation_bunkering_inputs(
    regulations: dict[str, Regulation], vessels: dict[str, Vessel], idx: int
) -> None:
    """
    Calculate the inputs each active regulation gives the bunkering LP.

    Every vessel gets the spend coefficients its threshold constraints weigh, and
    every policed vessel its allowance, whole and per cargo-mile, from the current
    time step on.

    Parameters
    ----------
    regulations
        All regulations in the simulation.
    vessels
        All vessels in the simulation.
    idx
        Current time-step index.
    """
    forward = np.s_[idx:]

    for regulation in regulations.values():
        if not regulation.active:
            continue

        expectation = regulation.expectation

        for vessel_name, vessel in vessels.items():
            threshold = expectation.vessel_threshold[vessel_name][forward]

            calculate_vessel_spend_coefficients(regulation, vessel, threshold, forward)

            if regulation.vessel_is_policed(vessel_name):
                calculate_vessel_allowance(regulation, vessel, threshold, forward)


def calculate_vessel_allowance(
    regulation: Regulation, vessel: Vessel, threshold: FloatLike, idx: int | slice
) -> None:
    """
    Calculate a policed vessel's allowance under a regulation, whole and per cargo-mile.

    The allowance, the threshold times the measure, is a vessel's: the threshold
    constraint of its type in the bunkering LP holds it times the type's count.
    Under INTENSITY the measure is zero, and so is the allowance: the threshold
    enters the spend coefficients instead.

    The allowance a cargo-mile on each leg earns, actual and nominal, is the
    threshold times the measure the cargo-mile adds: the bunkering LP derives from it
    the allowance of the work it moves to the vessel's speed bins. It is zero where
    the measure counts no such cargo-mile, and a measure that counts none, which a
    regulation keeps for the whole run, leaves it at its default of zero.

    Parameters
    ----------
    regulation
        Regulation policing the vessel.
    vessel
        Vessel policed.
    threshold
        Threshold the vessel is held to at the steps of `idx`.
    idx
        Time-step index, or the slice of the steps, the allowance is written at.
    """
    vessel_name = vessel.name
    expectation = regulation.expectation

    measure = expectation.vessel_measure[vessel_name][idx]
    expectation.vessel_allowance[vessel_name][idx] = threshold * measure

    measures = calculate_measure_per_cargo_mile(regulation, vessel, idx)
    if measures is None:
        return

    legs = vessel.route.get_leg_keys()
    measure_actual, measure_nominal = measures

    for leg, actual, nominal in zip(legs, measure_actual, measure_nominal, strict=True):
        key = (vessel_name, leg)
        expectation.allowance_per_cargo_mile[key][idx] = threshold * actual
        expectation.allowance_per_cargo_mile_nominal[key][idx] = threshold * nominal


def calculate_vessel_spend_coefficients(
    regulation: Regulation, vessel: Vessel, threshold: FloatLike, idx: int | slice
) -> None:
    """
    Calculate the spend coefficients a regulation's bunkering constraints weigh.

    Under an INTENSITY measure, a spend coefficient is the emission coefficient net of
    the vessel's threshold, converted from kg emission/GJ by the effective LHV, so the
    constraint compares the weighted spend with zero; shore power is in GJ, so its
    effective LHV is 1. Under any other measure the threshold enters the right-hand
    side instead, and the spend coefficient is the emission coefficient. Every fuel a
    converter can burn gets one, as the constraints weigh all spend: an untargeted
    fuel, without an emission coefficient, nets out the threshold alone.

    Parameters
    ----------
    regulation
        Regulation whose constraints weigh the spend.
    vessel
        Vessel whose spend coefficients are calculated.
    threshold
        Threshold the spend is netted against at the steps of `idx`.
    idx
        Time-step index, or the slice of the steps, the coefficients are written at.
    """
    vessel_name = vessel.name
    expectation = regulation.expectation

    # in ton emission/GJ; zero where the threshold enters the right-hand side
    is_intensity = regulation.measure == RegulationMeasureID.INTENSITY
    threshold_term = threshold / TON_TO_KG if is_intensity else 0.0

    for converter_name, fuel_names in vessel.fuels_per_converter.items():
        for fuel_name in fuel_names:
            fuel_key = (vessel_name, converter_name, fuel_name)
            lhv = vessel.expectation.effective_lhv[converter_name, fuel_name]
            emission = expectation.emission_coefficient[fuel_key][idx]

            spend = emission - threshold_term * lhv
            expectation.spend_coefficient[fuel_key][idx] = spend

    for port in vessel.route.distinct_ports:
        port_key = (vessel_name, port.name)
        emission = expectation.shore_power_emission_coefficient[port.name][idx]

        spend = emission - threshold_term
        expectation.shore_power_spend_coefficient[port_key][idx] = spend
