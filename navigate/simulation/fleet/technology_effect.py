# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Each vessel's energy demand after its installed technology.

Fleets that cannot retrofit take the ratio of residual to operational energy of those
that can.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import PORT_ENERGY_DEMANDS, EnergyDemandID
from navigate.simulation.fleet._composition import get_count
from navigate.simulation.fleet._residual_energy import (
    calculate_residual_energy,
    scale_per_key,
)
from navigate.simulation.fleet._trip import bind_conditions_to_legs, sum_energy_per_leg
from navigate.simulation.fleet.operation import transfer_operational_savings
from navigate.simulation.fleet.shore_power import calculate_shore_power_potential
from navigate.util import divide_nonzero, sum_per_key

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.fleet_technology import TechnologyEffects
    from navigate.core.increment import VesselIncrement
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.util.types_ import FloatArray, FloatLike


def update_residual_energy_demand(fleet: Fleet, idx: int) -> None:
    """
    Update every vessel's residual energy demand to its operations and technology.

    Parameters
    ----------
    fleet
        Fleet whose vessels are updated.
    idx
        Current time-step index.
    """
    transfer_operational_savings(fleet)
    effects = fleet.technology_effects

    for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
        sea, port = _calculate_operational_energy(vessel, idx)
        _transfer_operational_energy(vessel, sea, port, idx)

        # a vessel type without vessels keeps its operational energy and has no
        # shore-power potential
        mixes, counts = _count_vessels_per_mix(increments)
        potential = np.zeros(len(vessel.route.ports))
        if mixes:
            averages = _average_over_mixes(vessel, effects, mixes, counts, idx)
            sea, port, potential = averages

        _transfer_residual_energy(vessel, sea, port, idx)
        vessel.expectation.shore_power_potential_port.at[idx:] = potential


def _calculate_operational_energy(
    vessel: Vessel, idx: int
) -> tuple[dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray]]:
    """
    Calculate the vessel's raw energy demand less its operational savings.

    The operational savings are zero-cost reductions such as JIT and weather routing.

    Parameters
    ----------
    vessel
        Vessel to calculate the operational energy for.
    idx
        Current time-step index.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Operational energy at sea per energy demand type, one value per condition, in
        GJ/year.
    dict[EnergyDemandID, FloatArray]
        Operational energy in port per energy demand type, one value per port call, in
        GJ/year.
    """
    expectation = vessel.expectation

    raw_sea = expectation.raw_energy_sea_condition.at[idx]
    raw_port = expectation.raw_energy_port.at[idx]

    saving_sea = expectation.operational_saving_fraction_sea
    saving_port = expectation.operational_saving_fraction_port

    remaining_sea = {key: 1.0 - value for key, value in saving_sea.items()}
    remaining_port = {key: 1.0 - value for key, value in saving_port.items()}

    sea = scale_per_key(raw_sea, remaining_sea)
    port = scale_per_key(raw_port, remaining_port)

    return sea, port


def _transfer_operational_energy(
    vessel: Vessel,
    sea: Mapping[EnergyDemandID, FloatArray],
    port: Mapping[EnergyDemandID, FloatArray],
    idx: int,
) -> None:
    """
    Store the vessel's operational energy demand on its expectation and results.

    Parameters
    ----------
    vessel
        Vessel to store the operational energy for.
    sea
        Operational energy at sea per energy demand type, one value per condition, in
        GJ/year.
    port
        Operational energy in port per energy demand type, one value per port call, in
        GJ/year.
    idx
        Current time-step index.
    """
    expectation = vessel.expectation
    results = vessel.results

    condition_legs = bind_conditions_to_legs(vessel.route)
    sea_leg = sum_energy_per_leg(condition_legs, sea)

    expectation.operational_energy_sea_condition.at[idx:] = sea
    expectation.operational_energy_sea_leg.at[idx:] = sea_leg
    expectation.operational_energy_port.at[idx:] = port

    totals_sea = sum_per_key(sea)
    totals_port = sum_per_key(port)

    for key, value in totals_sea.items():
        results.operational_energy_sea[key][idx] = value

    for key, value in totals_port.items():
        results.operational_energy_port[key][idx] = value


def _count_vessels_per_mix(
    increments: Sequence[VesselIncrement],
) -> tuple[list[FloatArray], list[float]]:
    """
    Count the vessels of a type carrying each distinct technology mix.

    A type's energy is the average over the mixes its cohorts carry, not the energy
    of its average mix, as the cohorts differ by age. Cohorts carrying an identical
    mix, as those split off one cohort do, are counted together so that the mix is
    evaluated once; mixes a rounding residual apart are evaluated apart, to the same
    energy.

    Parameters
    ----------
    increments
        Age cohorts of the vessel type.

    Returns
    -------
    list[FloatArray]
        The distinct mixes the cohorts carry, without those of empty cohorts.
    list[float]
        Vessels carrying each mix, summed over the cohorts, in vessels.
    """
    mixes: dict[bytes, FloatArray] = {}
    counts: dict[bytes, float] = {}

    for increment in increments:
        mix = increment.technology_mix
        key = mix.tobytes()

        mixes[key] = mix
        counts[key] = counts.get(key, 0.0) + increment.count

    carried = [key for key, count in counts.items() if count > 0.0]

    return [mixes[key] for key in carried], [counts[key] for key in carried]


def _average_over_mixes(
    vessel: Vessel,
    effects: TechnologyEffects,
    mixes: Sequence[FloatArray],
    counts: Sequence[float],
    idx: int,
) -> tuple[
    dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray], FloatArray
]:
    """
    Average the residual energy and shore-power potential over the vessel's mixes.

    The vessel's shore-power potential in a port is the average of its mixes'
    potentials there (calculate_shore_power_potential).

    Parameters
    ----------
    vessel
        Vessel providing the operational energy demand.
    effects
        Effects of the fleet's technologies.
    mixes
        The distinct technology mixes the vessel type's cohorts carry.
    counts
        Vessels carrying each mix, in vessels.
    idx
        Current time-step index.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Residual energy at sea per energy demand type, one value per condition, in
        GJ/year.
    dict[EnergyDemandID, FloatArray]
        Residual energy in port per energy demand type, one value per port call, in
        GJ/year.
    FloatArray
        Shore-power potential, one value per port call, in GJ/year.
    """
    residuals_sea = []
    residuals_port = []
    potentials = []

    for mix in mixes:
        sea, port = calculate_residual_energy(vessel, effects, mix, idx)
        potential = calculate_shore_power_potential(vessel, effects, mix, port, idx)

        residuals_sea.append(sea)
        residuals_port.append(port)
        potentials.append(potential)

    average_sea = _average_per_key(residuals_sea, counts)
    average_port = _average_per_key(residuals_port, counts)
    average_potential = np.average(potentials, axis=0, weights=counts)

    return average_sea, average_port, average_potential


def _average_per_key(
    energies: Sequence[Mapping[EnergyDemandID, FloatArray]], weights: Sequence[float]
) -> dict[EnergyDemandID, FloatArray]:
    """
    Average the energy of each demand type over the mixes, weighted by their vessels.

    Parameters
    ----------
    energies
        Energy per energy demand type of each mix, in GJ/year.
    weights
        Vessels carrying each mix, summed over the cohorts, in vessels.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Weighted average energy per energy demand type, in GJ/year.
    """
    averages: dict[EnergyDemandID, FloatArray] = {}

    for energy_id in energies[0]:
        stacked = [energy[energy_id] for energy in energies]
        averages[energy_id] = np.average(stacked, axis=0, weights=weights)

    return averages


def _transfer_residual_energy(
    vessel: Vessel,
    sea: Mapping[EnergyDemandID, FloatArray],
    port: Mapping[EnergyDemandID, FloatArray],
    idx: int,
) -> None:
    """
    Store the vessel's residual energy demand on its expectation and results.

    Parameters
    ----------
    vessel
        Vessel to store the residual energy for.
    sea
        Residual energy at sea per energy demand type, one value per condition, in
        GJ/year.
    port
        Residual energy in port per energy demand type, one value per port call, in
        GJ/year.
    idx
        Current time-step index.
    """
    expectation = vessel.expectation
    results = vessel.results

    condition_legs = bind_conditions_to_legs(vessel.route)
    sea_leg = sum_energy_per_leg(condition_legs, sea)

    expectation.energy_sea_condition.at[idx:] = sea
    expectation.energy_sea_leg.at[idx:] = sea_leg
    expectation.energy_port.at[idx:] = port

    totals_sea = sum_per_key(sea)
    totals_port = sum_per_key(port)

    for key, value in totals_sea.items():
        results.energy_sea[key][idx] = value

    for key, value in totals_port.items():
        results.energy_port[key][idx] = value


def approximate_missing_technology(fleets: dict[str, Fleet], idx: int) -> None:
    """
    Estimate the energy-efficiency savings of the fleets that cannot retrofit.

    The fleet-wide ratio of residual to operational energy of the fleets that can
    retrofit is their technology effect alone. It scales the operational energy of
    every fleet allowing the approximation, which already carries that fleet's own
    operational savings. The approximation carries no cost, so the cost of the
    efficiency improvements is underestimated.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    idx
        Current time-step index.
    """
    ratio_sea, ratio_port = _calculate_retrofit_ratios(fleets, idx)

    for fleet in fleets.values():
        if fleet.can_retrofit() or not fleet.allow_technology_approximation:
            continue

        for vessel in fleet.vessels:
            sea, port = _calculate_approximation(vessel, ratio_sea, ratio_port, idx)
            _transfer_residual_energy(vessel, sea, port, idx)


def _calculate_retrofit_ratios(
    fleets: dict[str, Fleet], idx: int
) -> tuple[dict[EnergyDemandID, float], dict[EnergyDemandID, float]]:
    """
    Calculate the ratio of residual to operational energy over the retrofit fleets.

    Each ratio sums every condition or port call of every vessel, weighted by its
    number of vessels. A demand type without operational energy keeps its energy.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    idx
        Current time-step index.

    Returns
    -------
    dict[EnergyDemandID, float]
        Ratio at sea per energy demand type, fraction.
    dict[EnergyDemandID, float]
        Ratio in port per energy demand type, fraction.
    """
    total_residual_sea = dict.fromkeys(EnergyDemandID, 0.0)
    total_residual_port = dict.fromkeys(PORT_ENERGY_DEMANDS, 0.0)
    total_operational_sea = dict.fromkeys(EnergyDemandID, 0.0)
    total_operational_port = dict.fromkeys(PORT_ENERGY_DEMANDS, 0.0)

    for fleet in fleets.values():
        if not fleet.can_retrofit():
            continue

        for v, vessel in enumerate(fleet.vessels):
            count = get_count(fleet, v)
            expectation = vessel.expectation

            residual_sea = expectation.energy_sea_condition.at[idx]
            residual_port = expectation.energy_port.at[idx]
            operational_sea = expectation.operational_energy_sea_condition.at[idx]
            operational_port = expectation.operational_energy_port.at[idx]

            _accumulate_weighted(total_residual_sea, residual_sea, count)
            _accumulate_weighted(total_residual_port, residual_port, count)
            _accumulate_weighted(total_operational_sea, operational_sea, count)
            _accumulate_weighted(total_operational_port, operational_port, count)

    ratio_sea = _divide_per_key(total_residual_sea, total_operational_sea)
    ratio_port = _divide_per_key(total_residual_port, total_operational_port)

    return ratio_sea, ratio_port


def _accumulate_weighted(
    totals: dict[EnergyDemandID, float],
    energies: Mapping[EnergyDemandID, Sequence[FloatLike]],
    count: float,
) -> None:
    """
    Add one vessel type's energy, times its number of vessels, to the running totals.

    Parameters
    ----------
    totals
        Running total per energy demand type, in GJ/year; updated in place.
    energies
        Energy per energy demand type, one value per condition or port call, in
        GJ/year.
    count
        Number of vessels of the type.
    """
    for energy_id in totals:
        energy = np.asarray(energies[energy_id], dtype=float)
        totals[energy_id] += count * np.sum(energy)


def _divide_per_key(
    residuals: Mapping[EnergyDemandID, float],
    operationals: Mapping[EnergyDemandID, float],
) -> dict[EnergyDemandID, float]:
    """
    Divide each demand type's residual by its operational energy, 1 where that is zero.

    Parameters
    ----------
    residuals
        Residual energy per energy demand type, in GJ/year.
    operationals
        Operational energy per energy demand type, in GJ/year.

    Returns
    -------
    dict[EnergyDemandID, float]
        Ratio per energy demand type, fraction.
    """
    ratios: dict[EnergyDemandID, float] = {}

    for energy_id, residual in residuals.items():
        operational = operationals[energy_id]
        ratios[energy_id] = float(divide_nonzero(residual, operational, default=1.0))

    return ratios


def _calculate_approximation(
    vessel: Vessel,
    ratio_sea: Mapping[EnergyDemandID, float],
    ratio_port: Mapping[EnergyDemandID, float],
    idx: int,
) -> tuple[dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray]]:
    """
    Scale the vessel's operational energy demand by the retrofit ratios.

    Parameters
    ----------
    vessel
        Vessel to approximate the residual energy for.
    ratio_sea
        Ratio of residual to operational energy at sea per energy demand type,
        fraction.
    ratio_port
        Ratio of residual to operational energy in port per energy demand type,
        fraction.
    idx
        Current time-step index.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Approximated residual energy at sea per energy demand type, one value per
        condition, in GJ/year.
    dict[EnergyDemandID, FloatArray]
        Approximated residual energy in port per energy demand type, one value per
        port call, in GJ/year.
    """
    expectation = vessel.expectation

    operational_sea = expectation.operational_energy_sea_condition.at[idx]
    operational_port = expectation.operational_energy_port.at[idx]

    sea = scale_per_key(operational_sea, ratio_sea)
    port = scale_per_key(operational_port, ratio_port)

    return sea, port
