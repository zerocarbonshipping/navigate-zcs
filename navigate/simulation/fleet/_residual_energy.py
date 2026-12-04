# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Residual energy demand of vessels carrying a technology mix.

The technologies of a mix are carried independently of each other. A technology that
only saves a fraction of a demand acts on the share of the vessels carrying it, so
the savings of a mix compound exactly. A saturating technology
(``TechnologyEffects.saturating``) serves a demand no further than it reaches, on
the vessels that carry it, so the energy of a mix is the average over the
combinations of those technologies a vessel can carry (``calculate_mix_energy``).

The demands and times of a calculation hold one operating point, or a stack of them
on trailing axes, such as the time-steps of a horizon or the speed bins of a vessel.
Every operating point is calculated on its own, to the same value alone as in a stack.
"""

from __future__ import annotations

import itertools
from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.fleet.shore_power import calculate_shore_power_potential
from navigate.util import (
    divide_nonzero,
    energy_to_power,
    power_to_energy,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._technology_mix import TechnologyEffects
    from navigate.util.types_ import FloatArray, FloatLike


def calculate_mix_energy(
    vessel: Vessel,
    effects: TechnologyEffects,
    mixes: Sequence[FloatArray],
    counts: Sequence[float],
    demand_sea: Mapping[EnergyDemandID, FloatArray],
    demand_port: Mapping[EnergyDemandID, FloatArray],
    times_sea: FloatArray,
    times_port: FloatArray,
) -> tuple[
    dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray], FloatArray
]:
    """
    Calculate the residual energy and shore-power potential of groups of vessels.

    Each group of vessels carries a mix. The energy and the potential are averaged
    over the combinations of saturating technologies the vessels of each group carry
    (``_iterate_combinations``). On the vessels of a combination, the savings and
    external powers reduce the operational energy demand of each sailing condition
    and port, the power transfers move energy between the energy demand types by the
    converter loads, and the shore-power capacity serves the electrical demand left
    in port.

    The technologies that only save a fraction of a demand enter every combination
    at their mean over the vessels of its group, also where a supply is held against
    the demand it serves and where a transfer curve is read at a converter load. That
    is exact unless a demand is fully served on some of those vessels and not on
    others, or a transfer curve bends between their loads.

    Parameters
    ----------
    vessel
        Vessel whose converters set the loads.
    effects
        Effects of the fleet's technologies.
    mixes
        Share of the vessels of each group carrying each technology, fraction.
    counts
        Vessels in each group, at least one group with any.
    demand_sea
        Operational energy demand at sea per energy demand type, the condition axis
        first, in GJ/year.
    demand_port
        Operational energy demand in port per energy demand type, the port axis
        first, in GJ/year.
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
    weights = []
    residuals_sea = []
    residuals_port = []
    potentials = []

    for weight, carried in _iterate_combinations(effects, mixes, counts):
        sea = _calculate_residuals(vessel, effects, carried, times_sea, demand_sea)
        port = _calculate_residuals(vessel, effects, carried, times_port, demand_port)
        potential = calculate_shore_power_potential(effects, carried, times_port, port)

        weights.append(weight)
        residuals_sea.append(sea)
        residuals_port.append(port)
        potentials.append(potential)

    average_sea = _average_per_key(residuals_sea, weights)
    average_port = _average_per_key(residuals_port, weights)
    average_potential = _average(potentials, weights)

    return average_sea, average_port, average_potential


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


def _iterate_combinations(
    effects: TechnologyEffects, mixes: Sequence[FloatArray], counts: Sequence[float]
) -> Iterator[tuple[float, FloatArray]]:
    """
    Yield the combinations of saturating technologies that groups of vessels carry.

    Each saturating technology is carried or not, independently of the others, so a
    combination holds a group's vessels times the product of its technologies' shares
    and of what the shares of the technologies it lacks leave. Only the technologies
    that part of a group's vessels carry are combined, as one that all or none of
    them carry has a single state; the combinations double with each of them.

    Parameters
    ----------
    effects
        Effects of the fleet's technologies.
    mixes
        Share of the vessels of each group carrying each technology, fraction.
    counts
        Vessels in each group.

    Yields
    ------
    tuple[float, FloatArray]
        Vessels of a group carrying exactly the combination, and what those vessels
        carry of each technology: 1 for a saturating technology of the combination,
        0 for one it lacks, and the share of the group's mix for a technology that
        only saves.
    """
    saturating = effects.saturating

    for mix, count in zip(mixes, counts, strict=True):
        is_partial = (mix[saturating] > 0.0) & (mix[saturating] < 1.0)
        partial = saturating[is_partial]
        shares = mix[partial]

        for states in itertools.product((0.0, 1.0), repeat=partial.size):
            on = np.array(states)
            share = float(np.prod(on * shares + (1.0 - on) * (1.0 - shares)))

            carried = mix.copy()
            carried[partial] = on

            yield count * share, carried


def _calculate_residuals(
    vessel: Vessel,
    effects: TechnologyEffects,
    carried: FloatArray,
    times: FloatArray,
    raw_demands: Mapping[EnergyDemandID, FloatArray],
) -> dict[EnergyDemandID, FloatArray]:
    """
    Calculate the residual energy of each sailing condition or port.

    The savings compound, each technology saving its fraction of what the others
    leave, and the external energy over each step's duration reduces the demand,
    floored at zero, before any power transfer moves energy between the types. Only
    the energy demand types of the given demands take part: there is no propulsion
    in port.

    Parameters
    ----------
    vessel
        Vessel whose converters set the loads.
    effects
        Effects of the fleet's technologies.
    carried
        What the vessels carry of each technology: 1 or 0 for a saturating
        technology, a share for one that only saves.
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

        net_demand = raw_demand * np.prod(1.0 - carried * savings)
        external_energy = power_to_energy(np.dot(carried, powers), times)
        residuals[energy_id] = np.maximum(net_demand - external_energy, 0.0)

    if not effects.transfer_curves:
        return residuals

    return _subtract_transfers(vessel, effects, carried, times, residuals)


def _subtract_transfers(
    vessel: Vessel,
    effects: TechnologyEffects,
    carried: FloatArray,
    times: FloatArray,
    residuals: Mapping[EnergyDemandID, FloatArray],
) -> dict[EnergyDemandID, FloatArray]:
    """
    Reduce each sink's residual energy by the energy transferred into it.

    The source's residual power before any transfer sets its converter's load, and
    the energy every transfer into a sink moves over the step's duration is
    subtracted from the sink's residual, floored at zero.

    Parameters
    ----------
    vessel
        Vessel whose converters set the loads.
    effects
        Effects of the fleet's technologies.
    carried
        What the vessels carry of each technology: 1 or 0 for a saturating
        technology, a share for one that only saves.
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
    transferred = {key: np.zeros_like(value) for key, value in residuals.items()}

    for (source_id, sink_id), curves in effects.transfer_curves.items():
        if source_id not in residuals or sink_id not in residuals:
            continue

        residual_power = energy_to_power(residuals[source_id], times)
        load = _calculate_converter_load(vessel, source_id, residual_power)

        # a technology that transfers power saturates, so the vessels carry it or not
        for technology_idx, curve in curves.items():
            if carried[technology_idx] == 0.0:
                continue

            transferred[sink_id] += power_to_energy(curve.get(load), times)

    remaining: dict[EnergyDemandID, FloatArray] = {}

    for energy_id, residual in residuals.items():
        remaining[energy_id] = np.maximum(residual - transferred[energy_id], 0.0)

    return remaining


def _calculate_converter_load(
    vessel: Vessel, energy_id: EnergyDemandID, residual_power: FloatArray
) -> FloatArray:
    """Return the load of the converter serving a demand, fraction of capacity."""
    converter = vessel.get_converter(energy_id)
    capacity = converter.power_capacity.get()
    return residual_power / capacity


def _average_per_key(
    energies: Sequence[Mapping[EnergyDemandID, FloatArray]], weights: Sequence[float]
) -> dict[EnergyDemandID, FloatArray]:
    """
    Average the energy of each demand type over groups of vessels, by their weight.

    Parameters
    ----------
    energies
        Energy per energy demand type of each group, in GJ/year.
    weights
        Vessels in each group.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Weighted average energy per energy demand type, in GJ/year.
    """
    averages: dict[EnergyDemandID, FloatArray] = {}

    for energy_id in energies[0]:
        values = [energy[energy_id] for energy in energies]
        averages[energy_id] = _average(values, weights)

    return averages


def _average(values: Sequence[FloatArray], weights: Sequence[float]) -> FloatArray:
    """
    Average arrays of equal shape by their weights, adding them in order.

    A numpy reduction sums in order or pairwise depending on the shape it reduces,
    so an operating point could average differently alone than in a stack; summing
    in order averages it alike in both.

    Parameters
    ----------
    values
        Arrays to average.
    weights
        Weight of each array.

    Returns
    -------
    FloatArray
        Weighted average, in the shape of the arrays.
    """
    total = weights[0] * values[0]

    for weight, value in zip(weights[1:], values[1:], strict=True):
        total = total + weight * value

    return total / float(np.sum(weights))
