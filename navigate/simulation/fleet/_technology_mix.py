# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Technology mixes: the effects of their technologies and a vessel type's mixes.

A technology mix is the share of a group of vessels carrying each of the fleet's
technologies, one entry per technology in the fleet's technology order. The
technologies are carried independently of each other. The DSL has no mutually
exclusive technologies, so two that overlap physically are both carried, each
saving on what the other leaves.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from navigate.core import Scalar
from navigate.core.enum_ import EnergyDemandID
from navigate.util import divide_nonzero

if TYPE_CHECKING:
    from collections.abc import Sequence

    from navigate.core.increment import VesselIncrement
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.technology import Technology
    from navigate.core.types_ import CurveInput
    from navigate.util.types_ import FloatArray, IntArray


@dataclass(slots=True, eq=False)
class TechnologyEffects:
    """
    The effects of a fleet's technologies on a vessel that carries them.

    Every array holds one entry per technology, in the fleet's technology order, the
    order of a technology mix.

    Parameters
    ----------
    energy_saving
        Energy-saving fraction of each technology per energy demand type.
    external_power
        External power of each technology per energy demand type, in MW.
    transfer_curves
        Power-transfer curve of each technology that transfers any power, keyed by
        its index, per (source, sink) pair with any transfer.
    shore_power_capacity
        Shore power connection capacity of each technology, in MW.
    saturating
        Indices of the technologies whose effect can saturate: those with external
        power, a power transfer or shore-power capacity, which serve a demand no
        further than it reaches. The others only save a fraction of a demand.
    """

    energy_saving: dict[EnergyDemandID, FloatArray]
    external_power: dict[EnergyDemandID, FloatArray]
    transfer_curves: dict[tuple[EnergyDemandID, EnergyDemandID], dict[int, CurveInput]]
    shore_power_capacity: FloatArray
    saturating: IntArray


def build_technology_effects(technologies: list[Technology]) -> TechnologyEffects:
    """
    Gather the effects of a fleet's technologies, one entry per technology.

    The residual-energy calculation reads these instead of the technologies on every
    call.

    Parameters
    ----------
    technologies
        Technologies of the fleet, in the fleet's technology order.

    Returns
    -------
    TechnologyEffects
        The effects of the technologies.
    """
    energy_savings = [technology.energy_savings for technology in technologies]
    external_powers = [technology.external_power for technology in technologies]
    capacities = [technology.shore_power_capacity.get() for technology in technologies]

    savings = {}
    powers = {}

    for energy_id in EnergyDemandID:
        saved = [saving[energy_id].get() for saving in energy_savings]
        added = [power[energy_id].get() for power in external_powers]

        savings[energy_id] = np.array(saved)
        powers[energy_id] = np.array(added)

    transfer_curves = {}

    for pair in itertools.product(EnergyDemandID, EnergyDemandID):
        curves = {}
        for technology_idx, technology in enumerate(technologies):
            curve = technology.power_transfers[pair]
            if _transfers_power(curve):
                curves[technology_idx] = curve

        if curves:
            transfer_curves[pair] = curves

    shore_power_capacity = np.array(capacities)
    saturates = shore_power_capacity > 0.0

    for external_power in powers.values():
        saturates |= external_power > 0.0

    for curves in transfer_curves.values():
        saturates[list(curves)] = True

    return TechnologyEffects(
        energy_saving=savings,
        external_power=powers,
        transfer_curves=transfer_curves,
        shore_power_capacity=shore_power_capacity,
        saturating=np.flatnonzero(saturates),
    )


def _transfers_power(curve: CurveInput) -> bool:
    """Return whether a power-transfer curve transfers any power."""
    return not (isinstance(curve, Scalar) and curve.get() == 0.0)


def calculate_average_mix(fleet: Fleet, vessel_idx: int) -> FloatArray:
    """
    Calculate the average technology mix of a vessel type's cohorts, by their count.

    Parameters
    ----------
    fleet
        Fleet holding the vessel type.
    vessel_idx
        Index of the vessel type in the fleet.

    Returns
    -------
    FloatArray
        Share of the type's vessels carrying each technology, fraction; zero for a
        type without vessels.
    """
    carrying = np.zeros(len(fleet.technologies))
    count = 0.0

    for increment in fleet.increments[vessel_idx]:
        carrying += increment.count * increment.technology_mix
        count += increment.count

    return divide_nonzero(carrying, count)


def count_vessels_per_mix(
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
