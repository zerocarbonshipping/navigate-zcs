# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Residual energy demand of vessels carrying a technology mix.

The technologies of a mix are carried independently of each other. A technology that
only saves a fraction of a demand acts on the share of the vessels carrying it, so
the savings of a mix compound exactly. A saturating technology
(``TechnologyEffects.saturating``) serves a demand no further than it reaches, on
the vessels that carry it, so the energy of a mix is the average over the
combinations of those technologies a vessel can carry (``MixEnergies.average``).

The vessels of a combination carry a state: 1 or 0 of each saturating technology,
and the share of the mix of each that only saves. The states of many mixes are
evaluated in one pass, each distinct state once (``calculate_mix_energies``): what
they carry holds a state per row, and the energies they leave hold a state on their
last axis, from which each mix's energy is averaged after.

The demands and times of a calculation hold one operating point, or a stack of them
on trailing axes, such as the time-steps of a horizon or the speed bins of a vessel.
Every operating point and every state is calculated on its own, to the same value
alone as in a stack.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.simulation.fleet.shore_power import calculate_shore_power_potential
from navigate.util import energy_to_power, power_to_energy

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._technology_mix import TechnologyEffects
    from navigate.util.types_ import FloatArray, FloatLike, IntArray


class _Combination(NamedTuple):
    """A combination of a mix's saturating technologies: its state's index and share."""

    state_idx: int
    share: float


@dataclass(frozen=True)
class MixEnergies:
    """
    The residual energy and shore-power potential of the states of technology mixes.

    Attributes
    ----------
    sea
        Residual energy at sea per energy demand type, the condition axis first and
        the state axis last, in GJ/year.
    port
        Residual energy in port per energy demand type, the port axis first and the
        state axis last, in GJ/year.
    potential
        Shore-power potential, the port axis first and the state axis last, in
        GJ/year.
    combinations
        The combinations of each mix, in the order ``_iterate_combinations`` yields
        them: the index of the state its vessels carry, and its share of the mix's
        vessels.
    """

    sea: dict[EnergyDemandID, FloatArray]
    port: dict[EnergyDemandID, FloatArray]
    potential: FloatArray
    combinations: list[list[_Combination]]

    def average(
        self, groups: Sequence[int], counts: Sequence[float]
    ) -> tuple[
        dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray], FloatArray
    ]:
        """
        Average the energy and potential over groups of vessels carrying mixes.

        A group's combinations weigh by its count times their share, in the order the
        groups are given.

        Parameters
        ----------
        groups
            Index of the mix each group carries, among the mixes evaluated.
        counts
            Vessels in each group, at least one group with any.

        Returns
        -------
        dict[EnergyDemandID, FloatArray]
            Residual energy at sea per energy demand type, the condition axis first,
            in GJ/year.
        dict[EnergyDemandID, FloatArray]
            Residual energy in port per energy demand type, the port axis first, in
            GJ/year.
        FloatArray
            Shore-power potential, the port axis first, in GJ/year.
        """
        state_indices = []
        weights = []

        for group, count in zip(groups, counts, strict=True):
            for state_idx, share in self.combinations[group]:
                state_indices.append(state_idx)
                weights.append(count * share)

        sea = _average_per_key(self.sea, state_indices, weights)
        port = _average_per_key(self.port, state_indices, weights)
        potential = _average(self.potential, state_indices, weights)

        return sea, port, potential

    def average_each(
        self,
    ) -> tuple[
        dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray], FloatArray
    ]:
        """
        Average the energy and potential of each mix over its own combinations.

        Each mix's energy is the energy ``average`` gives a group carrying it alone,
        to the bit: its combinations are added in the same order, and a mix with
        fewer combinations than another adds nothing for those it lacks.

        Returns
        -------
        dict[EnergyDemandID, FloatArray]
            Residual energy at sea per energy demand type, the condition axis first
            and the mix axis last, in GJ/year.
        dict[EnergyDemandID, FloatArray]
            Residual energy in port per energy demand type, the port axis first and
            the mix axis last, in GJ/year.
        FloatArray
            Shore-power potential, the port axis first and the mix axis last, in
            GJ/year.
        """
        combinations = max(len(mix) for mix in self.combinations)

        # a mix lacking a combination carries state 0 at no weight there, which adds
        # an exact zero to its sum of finite energies that are never below zero
        state_indices = np.zeros((combinations, len(self.combinations)), dtype=int)
        weights = np.zeros((combinations, len(self.combinations)))
        totals = np.empty(len(self.combinations))

        for m, mix in enumerate(self.combinations):
            for c, (state_idx, share) in enumerate(mix):
                state_indices[c, m] = state_idx
                weights[c, m] = share

            totals[m] = np.sum([share for _, share in mix])

        sea = _average_each_per_key(self.sea, state_indices, weights, totals)
        port = _average_each_per_key(self.port, state_indices, weights, totals)
        potential = _average_each(self.potential, state_indices, weights, totals)

        return sea, port, potential


def calculate_mix_energies(
    vessel: Vessel,
    effects: TechnologyEffects,
    mixes: Sequence[FloatArray],
    demand_sea: Mapping[EnergyDemandID, FloatArray],
    demand_port: Mapping[EnergyDemandID, FloatArray],
    times_sea: FloatArray,
    times_port: FloatArray,
) -> MixEnergies:
    """
    Calculate the residual energy and shore-power potential of the states of mixes.

    Each distinct state the combinations of the mixes carry is evaluated once,
    however many mixes share it. On the vessels carrying a state, the savings and
    external powers reduce the operational energy demand of each sailing condition
    and port, the power transfers move energy between the energy demand types by the
    converter loads, and the shore-power capacity serves the electrical demand left
    in port.

    The technologies that only save a fraction of a demand enter every state at
    their mean over the vessels of its mix, also where a supply is held against the
    demand it serves and where a transfer curve is read at a converter load. That
    is exact unless a demand is fully served on some of those vessels and not on
    others, or a transfer curve bends between their loads.

    Parameters
    ----------
    vessel
        Vessel whose converters set the loads.
    effects
        Effects of the fleet's technologies.
    mixes
        Share of the vessels carrying each technology, fraction, of each mix; a mix
        may repeat, and there may be none.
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
    MixEnergies
        Energy and potential of each distinct state, and the combinations of each
        mix.
    """
    state_idx_by_key: dict[bytes, int] = {}
    states: list[FloatArray] = []
    combinations: list[list[_Combination]] = []

    for mix in mixes:
        mix_combinations = []

        for share, state in _iterate_combinations(effects, mix):
            key = state.tobytes()

            if key not in state_idx_by_key:
                state_idx_by_key[key] = len(states)
                states.append(state)

            mix_combinations.append(_Combination(state_idx_by_key[key], share))

        combinations.append(mix_combinations)

    # a state per row, none without mixes; a state has an entry per technology
    technologies = effects.shore_power_capacity.size
    carried = np.reshape(states, (len(states), technologies))

    sea = _calculate_residuals(vessel, effects, carried, times_sea, demand_sea)
    port = _calculate_residuals(vessel, effects, carried, times_port, demand_port)
    potential = calculate_shore_power_potential(effects, carried, times_port, port)

    return MixEnergies(sea, port, potential, combinations)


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


def _iterate_combinations(
    effects: TechnologyEffects, mix: FloatArray
) -> Iterator[tuple[float, FloatArray]]:
    """
    Yield the combinations of saturating technologies that vessels of a mix carry.

    Each saturating technology is carried or not, independently of the others, so a
    combination holds the product of its technologies' shares and of what the shares
    of the technologies it lacks leave. Only the technologies that part of the
    vessels carry are combined, as one that all or none of them carry has a single
    state; the combinations double with each of them.

    Parameters
    ----------
    effects
        Effects of the fleet's technologies.
    mix
        Share of the vessels carrying each technology, fraction.

    Yields
    ------
    tuple[float, FloatArray]
        Share of the vessels carrying exactly the combination, and the state they
        carry: 1 for a saturating technology of the combination, 0 for one it lacks,
        and the share of the mix for a technology that only saves.
    """
    saturating = effects.saturating

    is_partial = (mix[saturating] > 0.0) & (mix[saturating] < 1.0)
    partial = saturating[is_partial]

    # the share of the vessels lacking, then carrying, each partial technology
    off_on = [(1.0 - share, share) for share in mix[partial].tolist()]

    for combination in itertools.product((0, 1), repeat=partial.size):
        shares = [pair[on] for pair, on in zip(off_on, combination, strict=True)]

        state = mix.copy()
        state[partial] = combination

        yield math.prod(shares, start=1.0), state


def _calculate_residuals(
    vessel: Vessel,
    effects: TechnologyEffects,
    carried: FloatArray,
    times: FloatArray,
    raw_demands: Mapping[EnergyDemandID, FloatArray],
) -> dict[EnergyDemandID, FloatArray]:
    """
    Calculate the residual energy of each sailing condition or port in each state.

    The savings compound, each technology saving its fraction of what the others
    leave, and the external energy over each step's duration reduces the demand,
    floored at zero, before any power transfer moves energy between the types. Only
    the energy demand types of the given demands take part: there is no propulsion
    in port.

    Each state's external power is its own dot product, as a stacked product sums in
    another order than the dot of one state alone.

    Parameters
    ----------
    vessel
        Vessel whose converters set the loads.
    effects
        Effects of the fleet's technologies.
    carried
        What the vessels of each state carry of each technology, the state axis
        first: 1 or 0 for a saturating technology, a share for one that only saves.
    times
        Time spent on each step, in days/year.
    raw_demands
        Operational energy demand per energy demand type, the step axis first, in
        GJ/year.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Residual energy per energy demand type, the step axis first and the state
        axis last, in GJ/year.
    """
    times_per_state = times[..., np.newaxis]
    residuals: dict[EnergyDemandID, FloatArray] = {}

    for energy_id, raw_demand in raw_demands.items():
        savings = effects.energy_saving[energy_id]
        powers = effects.external_power[energy_id]

        kept = np.prod(1.0 - carried * savings, axis=-1)
        external_power = np.array([np.dot(state, powers) for state in carried])

        net_demand = raw_demand[..., np.newaxis] * kept
        external_energy = power_to_energy(external_power, times_per_state)
        residuals[energy_id] = np.maximum(net_demand - external_energy, 0.0)

    if not effects.transfer_curves:
        return residuals

    return _subtract_transfers(vessel, effects, carried, times_per_state, residuals)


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
        What the vessels of each state carry of each technology, the state axis
        first: 1 or 0 for a saturating technology, a share for one that only saves.
    times
        Time spent on each step, in days/year, on a last axis of one for the states.
    residuals
        Residual energy before the transfers per energy demand type, the step axis
        first and the state axis last, in GJ/year.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Residual energy after the transfers per energy demand type, the step axis
        first and the state axis last, in GJ/year.
    """
    transferred = {key: np.zeros_like(value) for key, value in residuals.items()}

    for (source_id, sink_id), curves in effects.transfer_curves.items():
        if source_id not in residuals or sink_id not in residuals:
            continue

        residual_power = energy_to_power(residuals[source_id], times)
        load = _calculate_converter_load(vessel, source_id, residual_power)

        # a technology that transfers power saturates, so the vessels of a state
        # carry it or not, and the curve is read at the loads of the states that
        # carry it alone: the others' residuals stay as they are, whatever value
        # the curve takes at their loads
        for technology_idx, curve in curves.items():
            is_carried = carried[:, technology_idx] != 0.0

            if not is_carried.any():
                continue

            power = curve.get(load[..., is_carried])
            transferred[sink_id][..., is_carried] += power_to_energy(power, times)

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
    energies: Mapping[EnergyDemandID, FloatArray],
    state_indices: Sequence[int],
    weights: Sequence[float],
) -> dict[EnergyDemandID, FloatArray]:
    """
    Average the energy of each demand type over states, by their weight.

    Parameters
    ----------
    energies
        Energy per energy demand type, the state axis last, in GJ/year.
    state_indices
        Index of each state averaged; a state may repeat.
    weights
        Weight of each state averaged.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Weighted average energy per energy demand type, in GJ/year.
    """
    averages: dict[EnergyDemandID, FloatArray] = {}

    for energy_id, energy in energies.items():
        averages[energy_id] = _average(energy, state_indices, weights)

    return averages


def _average_each_per_key(
    energies: Mapping[EnergyDemandID, FloatArray],
    state_indices: IntArray,
    weights: FloatArray,
    totals: FloatArray,
) -> dict[EnergyDemandID, FloatArray]:
    """Average the energy of each demand type for each mix (``_average_each``)."""
    averages: dict[EnergyDemandID, FloatArray] = {}

    for energy_id, energy in energies.items():
        averages[energy_id] = _average_each(energy, state_indices, weights, totals)

    return averages


def _average_each(
    values: FloatArray, state_indices: IntArray, weights: FloatArray, totals: FloatArray
) -> FloatArray:
    """
    Average values of states for each mix by their weights, adding them in order.

    The weights are added as ``_average`` adds them, so that a mix averages alike
    here and alone.

    Parameters
    ----------
    values
        Values of every state, the state axis last.
    state_indices
        Index of the state of each combination of each mix, the combination axis
        first.
    weights
        Weight of each combination of each mix, the combination axis first.
    totals
        Sum of the weights of each mix.

    Returns
    -------
    FloatArray
        Weighted average, in the shape of a state's values with a mix axis last.
    """
    total: FloatArray = weights[0] * values[..., state_indices[0]]

    for weight, indices in zip(weights[1:], state_indices[1:], strict=True):
        total = total + weight * values[..., indices]

    return total / totals


def _average(
    values: FloatArray, state_indices: Sequence[int], weights: Sequence[float]
) -> FloatArray:
    """
    Average values of states by their weights, adding them in order.

    A numpy reduction sums in order or pairwise depending on the shape it reduces,
    so an operating point could average differently alone than in a stack; summing
    in order averages it alike in both.

    Parameters
    ----------
    values
        Values of every state, the state axis last.
    state_indices
        Index of each state averaged; a state may repeat.
    weights
        Weight of each state averaged.

    Returns
    -------
    FloatArray
        Weighted average, in the shape of a state's values.
    """
    total = weights[0] * values[..., state_indices[0]]

    for weight, state_idx in zip(weights[1:], state_indices[1:], strict=True):
        total = total + weight * values[..., state_idx]

    return total / float(np.sum(weights))
