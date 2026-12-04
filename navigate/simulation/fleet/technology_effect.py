# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Each vessel's energy demand after its installed technology.

The converter output of an operating point, or of a stack of them such as a vessel's
speed bins, becomes its energy demand in one sequence (``calculate_energy_demand``):
the operational savings, then the technology the vessel type's cohorts carry or,
for a fleet that cannot retrofit, the ratio of residual to operational energy of the
fleets that can, and the residual energy at sea summed per leg.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core.enum_ import PORT_ENERGY_DEMANDS, EnergyDemandID
from navigate.simulation.fleet._composition import get_count
from navigate.simulation.fleet._residual_energy import (
    calculate_mix_energy,
    scale_per_key,
)
from navigate.simulation.fleet._technology_mix import build_technology_effects
from navigate.simulation.fleet._trip import bind_conditions_to_legs, sum_energy_per_leg
from navigate.simulation.fleet.operation import transfer_operational_savings
from navigate.util import divide_nonzero, sum_per_key

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.increment import VesselIncrement
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._technology_mix import TechnologyEffects
    from navigate.util.types_ import FloatArray, FloatLike

type RetrofitRatios = tuple[dict[EnergyDemandID, float], dict[EnergyDemandID, float]]


class FleetTechnology(NamedTuple):
    """How a fleet's technology acts on the energy of its vessels."""

    effects: TechnologyEffects
    ratios: RetrofitRatios | None


class EnergyDemand(NamedTuple):
    """A vessel's operational and residual energy and its shore-power potential."""

    operational_sea: dict[EnergyDemandID, FloatArray]
    operational_port: dict[EnergyDemandID, FloatArray]
    sea: dict[EnergyDemandID, FloatArray]
    sea_leg: dict[EnergyDemandID, FloatArray]
    port: dict[EnergyDemandID, FloatArray]
    potential: FloatArray


def update_energy_demand(fleets: dict[str, Fleet], idx: int) -> None:
    """
    Update every vessel's energy demand to its operations and fleet.

    The fleets that approximate their technology take the retrofit ratios of those
    that can retrofit, so they follow once the others are updated.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    idx
        Current time-step index.
    """
    for fleet in fleets.values():
        if not approximates_technology(fleet):
            technology = derive_fleet_technology(fleet, None)
            _update_fleet_energy_demand(fleet, technology, idx)

    ratios = calculate_retrofit_ratios(fleets, idx)

    for fleet in fleets.values():
        if approximates_technology(fleet):
            technology = derive_fleet_technology(fleet, ratios)
            _update_fleet_energy_demand(fleet, technology, idx)


def derive_fleet_technology(
    fleet: Fleet, ratios: RetrofitRatios | None
) -> FleetTechnology:
    """
    Derive how a fleet's technology acts on the energy of its vessels.

    Parameters
    ----------
    fleet
        Fleet of the vessels.
    ratios
        Ratio of residual to operational energy over the retrofit fleets per energy
        demand type, at sea and in port, fraction; read only where the fleet
        approximates its technology.

    Returns
    -------
    FleetTechnology
        Effects of the fleet's technologies, and the retrofit ratios where the fleet
        approximates its technology; None where it does not.
    """
    effects = build_technology_effects(fleet.technologies)
    approximation = ratios if approximates_technology(fleet) else None

    return FleetTechnology(effects, approximation)


def calculate_energy_demand(
    vessel: Vessel,
    technology: FleetTechnology,
    increments: Sequence[VesselIncrement],
    raw_sea: Mapping[EnergyDemandID, Sequence[FloatLike] | FloatArray],
    raw_port: Mapping[EnergyDemandID, Sequence[FloatLike] | FloatArray],
    times_sea: FloatArray,
    times_port: FloatArray,
) -> EnergyDemand:
    """
    Calculate a vessel type's energy demand from its converter output.

    The operational savings reduce the converter output to the operational energy,
    and the technology of the type's cohorts reduces that to the residual energy
    (``calculate_residual_energy``), or the retrofit ratios do where the fleet
    approximates its technology (``approximate_residual_energy``), which leaves the
    shore-power potential as the cohorts' technology sets it. The demands and times
    hold one operating point, or a stack of them on trailing axes.

    Parameters
    ----------
    vessel
        Vessel type whose energy demand is calculated.
    technology
        How the fleet's technology acts on the vessel type's energy.
    increments
        Age cohorts of the vessel type.
    raw_sea
        Converter output at sea per energy demand type, the condition axis first, in
        GJ/year.
    raw_port
        Converter output in port per energy demand type, the port axis first, in
        GJ/year.
    times_sea
        Time at sea in each condition, the condition axis first, in days/year.
    times_port
        Time in each port, the port axis first, in days/year.

    Returns
    -------
    EnergyDemand
        Operational and residual energy at sea per condition and in port, residual
        energy at sea per leg, in GJ/year, and shore-power potential, the port axis
        first, in GJ/year.
    """
    operational_sea, operational_port = calculate_operational_energy(
        vessel, raw_sea, raw_port
    )
    sea, port, potential = calculate_residual_energy(
        vessel,
        technology.effects,
        increments,
        operational_sea,
        operational_port,
        times_sea,
        times_port,
    )

    if technology.ratios is not None:
        ratio_sea, ratio_port = technology.ratios
        sea, port = approximate_residual_energy(
            operational_sea, operational_port, ratio_sea, ratio_port
        )

    condition_legs = bind_conditions_to_legs(vessel.route)
    sea_leg = sum_energy_per_leg(condition_legs, sea)

    return EnergyDemand(
        operational_sea, operational_port, sea, sea_leg, port, potential
    )


def _update_fleet_energy_demand(
    fleet: Fleet, technology: FleetTechnology, idx: int
) -> None:
    """
    Update the energy demand of every vessel of a fleet to its operations.

    Parameters
    ----------
    fleet
        Fleet whose vessels are updated.
    technology
        How the fleet's technology acts on the energy of its vessels.
    idx
        Current time-step index.
    """
    transfer_operational_savings(fleet)

    for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
        expectation = vessel.expectation

        raw_sea = expectation.raw_energy_sea_condition.at[idx]
        raw_port = expectation.raw_energy_port.at[idx]
        times_sea = np.asarray(expectation.time_sea_condition.at[idx], dtype=float)
        times_port = np.asarray(expectation.time_port.at[idx], dtype=float)

        demand = calculate_energy_demand(
            vessel, technology, increments, raw_sea, raw_port, times_sea, times_port
        )

        operational_sea = demand.operational_sea
        operational_port = demand.operational_port

        _transfer_operational_energy(vessel, operational_sea, operational_port, idx)
        transfer_residual_energy(vessel, demand.sea, demand.sea_leg, demand.port, idx)
        expectation.shore_power_potential_port.at[idx:] = demand.potential


def calculate_operational_energy(
    vessel: Vessel,
    raw_sea: Mapping[EnergyDemandID, Sequence[FloatLike] | FloatArray],
    raw_port: Mapping[EnergyDemandID, Sequence[FloatLike] | FloatArray],
) -> tuple[dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray]]:
    """
    Calculate a vessel's raw energy demand less its operational savings.

    The operational savings are zero-cost reductions such as JIT and weather routing.
    The demands hold one operating point, or a stack of them on trailing axes.

    Parameters
    ----------
    vessel
        Vessel whose operational savings apply.
    raw_sea
        Raw energy demand at sea per energy demand type, the condition axis first, in
        GJ/year.
    raw_port
        Raw energy demand in port per energy demand type, the port axis first, in
        GJ/year.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Operational energy at sea per energy demand type, the condition axis first,
        in GJ/year.
    dict[EnergyDemandID, FloatArray]
        Operational energy in port per energy demand type, the port axis first, in
        GJ/year.
    """
    expectation = vessel.expectation

    saving_sea = expectation.operational_saving_fraction_sea
    saving_port = expectation.operational_saving_fraction_port

    remaining_sea = {key: 1.0 - value for key, value in saving_sea.items()}
    remaining_port = {key: 1.0 - value for key, value in saving_port.items()}

    sea = scale_per_key(raw_sea, remaining_sea)
    port = scale_per_key(raw_port, remaining_port)

    return sea, port


def calculate_residual_energy(
    vessel: Vessel,
    effects: TechnologyEffects,
    increments: Sequence[VesselIncrement],
    operational_sea: Mapping[EnergyDemandID, FloatArray],
    operational_port: Mapping[EnergyDemandID, FloatArray],
    times_sea: FloatArray,
    times_port: FloatArray,
) -> tuple[
    dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray], FloatArray
]:
    """
    Calculate a vessel type's residual energy and shore-power potential.

    The energy is the average over the technology mixes its cohorts carry
    (``calculate_mix_energy``). A vessel type without vessels keeps its operational
    energy and has no shore-power potential. The demands and times hold one operating
    point, or a stack of them on trailing axes.

    Parameters
    ----------
    vessel
        Vessel type whose converters set the loads.
    effects
        Effects of the fleet's technologies.
    increments
        Age cohorts of the vessel type.
    operational_sea
        Operational energy at sea per energy demand type, the condition axis first,
        in GJ/year.
    operational_port
        Operational energy in port per energy demand type, the port axis first, in
        GJ/year.
    times_sea
        Time at sea in each condition, the condition axis first, in days/year.
    times_port
        Time in each port, the port axis first, in days/year.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Residual energy at sea per energy demand type, the condition axis first, in
        GJ/year.
    dict[EnergyDemandID, FloatArray]
        Residual energy in port per energy demand type, the port axis first, in
        GJ/year.
    FloatArray
        Shore-power potential, the port axis first, in GJ/year.
    """
    mixes, counts = _count_vessels_per_mix(increments)

    if not mixes:
        return dict(operational_sea), dict(operational_port), np.zeros_like(times_port)

    return calculate_mix_energy(
        vessel,
        effects,
        mixes,
        counts,
        operational_sea,
        operational_port,
        times_sea,
        times_port,
    )


def transfer_residual_energy(
    vessel: Vessel,
    sea: Mapping[EnergyDemandID, FloatArray],
    sea_leg: Mapping[EnergyDemandID, FloatArray],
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
    sea_leg
        Residual energy at sea per energy demand type, one value per leg, in GJ/year.
    port
        Residual energy in port per energy demand type, one value per port call, in
        GJ/year.
    idx
        Current time-step index.
    """
    expectation = vessel.expectation
    results = vessel.results

    expectation.energy_sea_condition.at[idx:] = sea
    expectation.energy_sea_leg.at[idx:] = sea_leg
    expectation.energy_port.at[idx:] = port

    totals_sea = sum_per_key(sea)
    totals_port = sum_per_key(port)

    for key, value in totals_sea.items():
        results.energy_sea[key][idx] = value

    for key, value in totals_port.items():
        results.energy_port[key][idx] = value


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

    populated = [key for key, count in counts.items() if count > 0.0]

    return [mixes[key] for key in populated], [counts[key] for key in populated]


def approximates_technology(fleet: Fleet) -> bool:
    """
    Check whether a fleet takes its technology effect from the fleets that can retrofit.

    Parameters
    ----------
    fleet
        Fleet to check.

    Returns
    -------
    bool
        Whether the fleet cannot retrofit and allows the approximation.
    """
    return not fleet.can_retrofit() and fleet.allow_technology_approximation


def calculate_retrofit_ratios(fleets: dict[str, Fleet], idx: int) -> RetrofitRatios:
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


def approximate_residual_energy(
    operational_sea: Mapping[EnergyDemandID, Sequence[FloatLike] | FloatArray],
    operational_port: Mapping[EnergyDemandID, Sequence[FloatLike] | FloatArray],
    ratio_sea: Mapping[EnergyDemandID, float],
    ratio_port: Mapping[EnergyDemandID, float],
) -> tuple[dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray]]:
    """
    Scale a vessel's operational energy demand by the retrofit ratios.

    The demands hold one operating point, or a stack of them on trailing axes.

    Parameters
    ----------
    operational_sea
        Operational energy at sea per energy demand type, the condition axis first,
        in GJ/year.
    operational_port
        Operational energy in port per energy demand type, the port axis first, in
        GJ/year.
    ratio_sea
        Ratio of residual to operational energy at sea per energy demand type,
        fraction.
    ratio_port
        Ratio of residual to operational energy in port per energy demand type,
        fraction.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Approximated residual energy at sea per energy demand type, the condition
        axis first, in GJ/year.
    dict[EnergyDemandID, FloatArray]
        Approximated residual energy in port per energy demand type, the port axis
        first, in GJ/year.
    """
    sea = scale_per_key(operational_sea, ratio_sea)
    port = scale_per_key(operational_port, ratio_port)

    return sea, port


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
