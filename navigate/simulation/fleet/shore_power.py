# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Shore-power potential of a technology mix, and the limit a port holds it to."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import EnergyDemandID
from navigate.util import power_to_energy

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._technology_mix import TechnologyEffects
    from navigate.util.types_ import FloatArray


def calculate_vessel_shore_power_limits(fleets: dict[str, Fleet], idx: int) -> None:
    """
    Calculate the most shore-power energy every vessel can take in each of its ports.

    A vessel's limit follows from its shore-power potential, the average over the
    vessels of its cohorts (``calculate_shore_power_limit``). The limits are in
    GJ/year.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    idx
        Current time-step index.
    """
    forward = np.s_[idx:]

    for fleet in fleets.values():
        for vessel in fleet.vessels:
            expectation = vessel.expectation

            potential = expectation.shore_power_potential_port.at[forward]
            limit = calculate_shore_power_limit(vessel, potential, forward)

            expectation.shore_power_limit_port.at[forward] = limit


def calculate_shore_power_potential(
    effects: TechnologyEffects,
    carried: FloatArray,
    times_port: FloatArray,
    residual_port: Mapping[EnergyDemandID, FloatArray],
) -> FloatArray:
    """
    Calculate the shore-power potential in each port of vessels carrying technologies.

    The potential is the most electrical energy the vessels can take from shore were
    they connected the whole time in port: the lesser of what their shore-power
    capacity delivers over that time and their electrical demand in port. Each
    state's capacity is its own dot product, as a stacked product sums in another
    order than the dot of one state alone.

    Parameters
    ----------
    effects
        Effects of the fleet's technologies.
    carried
        What the vessels of each state carry of each technology, the state axis
        first: 1 or 0 for a technology with shore-power capacity.
    times_port
        Time spent in each port, in days/year.
    residual_port
        Residual energy of the vessels in port per energy demand type, the port axis
        first and the state axis last, in GJ/year.

    Returns
    -------
    FloatArray
        Shore-power potential, the port axis first and the state axis last, in
        GJ/year.
    """
    capacities = effects.shore_power_capacity
    capacity = np.array([np.dot(state, capacities) for state in carried])

    deliverable = power_to_energy(capacity, times_port[..., np.newaxis])
    electrical = residual_port[EnergyDemandID.ELECTRICAL]

    return np.minimum(deliverable, electrical)


def calculate_shore_power_limit(
    vessel: Vessel, potential: Sequence[FloatArray] | FloatArray, idx: int | slice
) -> list[FloatArray]:
    """
    Calculate the shore-power limit a potential gives in each port of a vessel.

    Shore power covers the share of the time in port it is available, so the limit
    in a port is the port's availability times the potential there.

    Parameters
    ----------
    vessel
        Vessel calling at the ports.
    potential
        Shore-power potential at the time-step or at each of the time-steps, or of
        each of a stack of operating points, the port axis first, in GJ/year.
    idx
        Time-step or time-steps of the evaluation.

    Returns
    -------
    list[FloatArray]
        Shore-power limit in the shape of the potential, the port axis first, in
        GJ/year.
    """
    limit = []

    for p, port in enumerate(vessel.route.ports):
        availability = port.expectation.shore_power_availability[idx]
        limit.append(availability * potential[p])

    return limit
