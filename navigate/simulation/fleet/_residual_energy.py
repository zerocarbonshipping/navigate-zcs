# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Residual energy demand of vessels carrying a technology mix.

The technologies of a mix are carried independently of each other. An energy saving
acts on the share of the vessels carrying its technology, so the savings of a mix
compound exactly. External power, a power transfer and shore power serve a demand
and cannot exceed it, which a mix holds them to technology by technology
(``calculate_served_energy``). A mix of shares 0 and 1 is one set of technologies on
every vessel and takes that set's energy exactly.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.util import (
    divide_nonzero,
    energy_to_power,
    power_to_energy,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.fleet_technology import TechnologyEffects
    from navigate.core.nodes.vessel import Vessel
    from navigate.util.types_ import FloatArray, FloatLike


def calculate_residual_energy(
    vessel: Vessel,
    effects: TechnologyEffects,
    mix: FloatArray,
    idx: int | slice,
) -> tuple[dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray]]:
    """
    Calculate a vessel's residual energy demand at sea and in port with a mix.

    The savings and external powers of the mix reduce the operational energy demand
    of each sailing condition and port, and its power transfers move energy between
    the energy demand types by the converter loads.

    Parameters
    ----------
    vessel
        Vessel providing the operational energy demand and the converters.
    effects
        Effects of the fleet's technologies.
    mix
        Share of the vessels carrying each technology, fraction.
    idx
        Time-step index or slice of the evaluation.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Residual energy at sea per energy demand type, the condition axis first, in
        GJ/year.
    dict[EnergyDemandID, FloatArray]
        Residual energy in port per energy demand type, the port axis first, in
        GJ/year.
    """
    expectation = vessel.expectation

    raw_demand_sea = _stack_steps(expectation.operational_energy_sea_condition.at[idx])
    raw_demand_port = _stack_steps(expectation.operational_energy_port.at[idx])

    if not mix.any():
        return raw_demand_sea, raw_demand_port

    times_sea = np.asarray(expectation.time_sea_condition.at[idx], dtype=float)
    times_port = np.asarray(expectation.time_port.at[idx], dtype=float)

    sea = _calculate_residuals(vessel, effects, mix, times_sea, raw_demand_sea)
    port = _calculate_residuals(vessel, effects, mix, times_port, raw_demand_port)

    return sea, port


def calculate_served_energy(
    mix: FloatArray, supplies: FloatArray, demand: FloatArray
) -> FloatArray:
    """
    Calculate the energy of a demand that the technologies of a mix serve.

    On a vessel that carries it, a technology serves at most the demand, so its
    supply is capped at the demand before its share weighs it. Together the
    technologies serve at most the demand as well.

    The share-weighted sum is exact where the shares are 0 or 1, where one technology
    serves the demand, or where the supplies together stay below the demand. Where
    several technologies that could each cover much of the demand are each carried by
    part of the vessels, it serves more than vessels carrying them independently
    would, as a vessel carrying two of them cannot use both in full.

    Parameters
    ----------
    mix
        Share of the vessels carrying each technology, fraction.
    supplies
        Energy each technology can supply to the demand on a vessel carrying it, the
        technology axis first, in GJ/year.
    demand
        Energy demand the technologies serve, in GJ/year.

    Returns
    -------
    FloatArray
        Energy served, at most the demand, in GJ/year.
    """
    supplied = np.minimum(supplies, demand)
    served: FloatArray = np.tensordot(mix, supplied, axes=1)

    return np.minimum(served, demand)


def calculate_supplied_energy(powers: FloatArray, times: FloatArray) -> FloatArray:
    """
    Calculate the energy each technology's power supplies over each step.

    Parameters
    ----------
    powers
        Power of each technology, in MW.
    times
        Time spent on each step, in days/year.

    Returns
    -------
    FloatArray
        Energy each technology supplies, the technology axis first, in GJ/year.
    """
    energy_per_power = power_to_energy(1.0, times)
    return np.multiply.outer(powers, energy_per_power)


def calculate_net_energy(
    raw_energies: Mapping[EnergyDemandID, FloatArray],
    savings: Mapping[EnergyDemandID, Sequence[FloatLike]],
) -> dict[EnergyDemandID, list[FloatLike]]:
    """
    Apply per-step saving fractions to the raw energy demand of each energy type.

    Parameters
    ----------
    raw_energies
        Raw energy demand per energy demand type and step, in GJ/year.
    savings
        Saving per energy demand type and step, fraction.

    Returns
    -------
    dict[EnergyDemandID, list[FloatLike]]
        Net energy demand per energy demand type and step, in GJ/year.
    """
    net_energies: dict[EnergyDemandID, list[FloatLike]] = {}

    for energy_id, raw_energy in raw_energies.items():
        steps = zip(raw_energy, savings[energy_id], strict=True)
        net_energies[energy_id] = [(1.0 - saving) * energy for energy, saving in steps]

    return net_energies


def scale_per_key(
    energies: Mapping[EnergyDemandID, Sequence[FloatLike] | FloatArray],
    factors: Mapping[EnergyDemandID, float],
) -> dict[EnergyDemandID, FloatArray]:
    """
    Scale the energy of each demand type by its factor.

    Parameters
    ----------
    energies
        Energy per energy demand type, one value per condition or port call, in
        GJ/year.
    factors
        Factor per energy demand type, fraction.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Scaled energy per energy demand type, one value per condition or port call,
        in GJ/year.
    """
    scaled: dict[EnergyDemandID, FloatArray] = {}

    for energy_id, energy in energies.items():
        scaled[energy_id] = np.asarray(energy, dtype=float) * factors[energy_id]

    return scaled


def calculate_energy_savings(
    net_energies: Mapping[EnergyDemandID, Sequence[FloatLike]],
    raw_energies: Mapping[EnergyDemandID, Sequence[FloatLike]],
    fallbacks: Mapping[EnergyDemandID, float],
) -> dict[EnergyDemandID, list[float]]:
    """
    Calculate the saving fraction of each step's net energy against its raw energy.

    A step without raw energy saves its energy demand type's fallback.

    Parameters
    ----------
    net_energies
        Net energy demand per energy demand type and step, in GJ/year.
    raw_energies
        Raw energy demand per energy demand type and step, in GJ/year.
    fallbacks
        Saving of a step without raw energy per energy demand type, fraction.

    Returns
    -------
    dict[EnergyDemandID, list[float]]
        Saving per energy demand type and step, fraction.
    """
    savings: dict[EnergyDemandID, list[float]] = {}

    for energy_id, net_energy in net_energies.items():
        default = 1.0 - fallbacks[energy_id]
        steps = zip(net_energy, raw_energies[energy_id], strict=True)
        remaining = [divide_nonzero(net, raw, default=default) for net, raw in steps]
        savings[energy_id] = [1.0 - float(ratio) for ratio in remaining]

    return savings


def _stack_steps(
    energies: Mapping[EnergyDemandID, Sequence[FloatLike]],
) -> dict[EnergyDemandID, FloatArray]:
    """Stack the energy of each step into one array per type, the step axis first."""
    return {key: np.asarray(value, dtype=float) for key, value in energies.items()}


def _calculate_residuals(
    vessel: Vessel,
    effects: TechnologyEffects,
    mix: FloatArray,
    times: FloatArray,
    raw_demands: Mapping[EnergyDemandID, FloatArray],
) -> dict[EnergyDemandID, FloatArray]:
    """
    Calculate the residual energy of each sailing condition or port.

    The savings of the mix compound, and the external energy over each step's
    duration serves the demand they leave, before any power transfer moves energy
    between the types. Only the energy demand types of the given demands take part:
    there is no propulsion in port.

    Parameters
    ----------
    vessel
        Vessel whose converters set the loads.
    effects
        Effects of the fleet's technologies.
    mix
        Share of the vessels carrying each technology, fraction.
    times
        Time spent on each step, in days/year.
    raw_demands
        Operational energy demand per energy demand type, the step axis first, in
        GJ/year.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Residual energy per energy demand type, the step axis first, in GJ/year.
    """
    residuals: dict[EnergyDemandID, FloatArray] = {}

    for energy_id, raw_demand in raw_demands.items():
        savings = effects.energy_saving[energy_id]
        powers = effects.external_power[energy_id]

        # a technology saves its fraction of what the others leave, on the share of
        # the vessels carrying it
        net_demand = raw_demand * np.prod(1.0 - mix * savings)
        external_energy = calculate_supplied_energy(powers, times)
        served = calculate_served_energy(mix, external_energy, net_demand)

        residuals[energy_id] = net_demand - served

    if not effects.transfer_curves:
        return residuals

    return _subtract_transfers(vessel, effects, mix, times, residuals)


def _subtract_transfers(
    vessel: Vessel,
    effects: TechnologyEffects,
    mix: FloatArray,
    times: FloatArray,
    residuals: Mapping[EnergyDemandID, FloatArray],
) -> dict[EnergyDemandID, FloatArray]:
    """
    Reduce each sink's residual energy by the energy transferred into it.

    The source's residual power before any transfer sets its converter's load, and
    the energy a technology's transfers move into a sink over the step's duration
    serves the sink's residual, whatever source it comes from.

    Parameters
    ----------
    vessel
        Vessel whose converters set the loads.
    effects
        Effects of the fleet's technologies.
    mix
        Share of the vessels carrying each technology, fraction.
    times
        Time spent on each step, in days/year.
    residuals
        Residual energy before the transfers per energy demand type, the step axis
        first, in GJ/year.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Residual energy after the transfers per energy demand type, the step axis
        first, in GJ/year.
    """
    transferred = {}
    for energy_id, residual in residuals.items():
        transferred[energy_id] = np.zeros((mix.size, *residual.shape))

    for (source_id, sink_id), curves in effects.transfer_curves.items():
        if source_id not in residuals or sink_id not in residuals:
            continue

        residual_power = energy_to_power(residuals[source_id], times)
        load = _calculate_converter_load(vessel, source_id, residual_power)

        for technology_idx, curve in curves.items():
            transfer_energy = power_to_energy(curve.get(load), times)
            transferred[sink_id][technology_idx] += transfer_energy

    remaining: dict[EnergyDemandID, FloatArray] = {}

    for energy_id, residual in residuals.items():
        served = calculate_served_energy(mix, transferred[energy_id], residual)
        remaining[energy_id] = residual - served

    return remaining


def _calculate_converter_load(
    vessel: Vessel, energy_id: EnergyDemandID, residual_power: FloatArray
) -> FloatArray:
    """Return the load of the converter serving a demand, fraction of capacity."""
    converter = vessel.get_converter(energy_id)
    capacity = converter.power_capacity.get()
    return residual_power / capacity
