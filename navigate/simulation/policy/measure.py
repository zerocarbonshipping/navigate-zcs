# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
The measure of a policed vessel, which turns its threshold into its allowance.

Under ABSOLUTE the measure is 1, and under INTENSITY the vessel's energy, which only
the bunkering determines. Under TRANSPORT and TRANSPORT_NOMINAL it is the vessel's
cargo-miles in the regulation's jurisdiction, actual or at full capacity
utilization:

    M = \rho \sum_l \phi_l C_l / G

with C_l the cargo-miles on leg l, \phi_l the jurisdiction fraction of the leg,
\rho the vessel's capacity ratio (RegulationExpectation), and G the grams in a
ton, which turn a threshold in grams per cargo-mile into tons. M is linear in the
cargo-miles on each leg, which differ between the speeds a vessel can sail where
its route's sailing conditions differ in utilization. M gives the measure of the
operating point, which the allowance the bunkering LP starts from holds, and of the
work the LP sailed, on which the regulation is settled (``_calculate_measure``).
Beside it stands its derivative per cargo-mile on leg l,

    \rho \phi_l / G

from which the LP derives the allowance of the work it moves to a speed bin
(``calculate_measure_per_cargo_mile``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core.enum_ import RegulationMeasureID
from navigate.util import TON_TO_GRAM, TON_TO_KG

if TYPE_CHECKING:
    from collections.abc import Sequence

    from navigate.core.nodes.regulation import Regulation
    from navigate.core.nodes.vessel import Vessel
    from navigate.util.types_ import FloatLike


class _CargoMiles(NamedTuple):
    """A vessel's cargo-miles on each leg, actual and at full capacity utilization."""

    actual: Sequence[FloatLike]
    nominal: Sequence[FloatLike]


def calculate_regulation_measures(
    regulations: dict[str, Regulation], vessels: dict[str, Vessel], idx: int
) -> None:
    """
    Calculate the measure of every policed vessel under each active regulation.

    The measure is that of the vessel's operating point, over the remaining
    timeline. Multiplied by the vessel's threshold, it gives the vessel's allowance.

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

        for vessel_name, vessel in vessels.items():
            if not regulation.vessel_is_policed(vessel_name):
                continue

            expectation = vessel.expectation
            cargo_miles = _CargoMiles(
                expectation.cargo_miles_leg.at[forward],
                expectation.cargo_miles_leg_nominal.at[forward],
            )

            measure = _calculate_measure(regulation, vessel, cargo_miles, forward)
            regulation.expectation.vessel_measure[vessel_name][forward] = measure


def calculate_measure_per_cargo_mile(
    regulation: Regulation, vessel: Vessel, idx: int | slice
) -> tuple[list[FloatLike], list[FloatLike]] | None:
    r"""
    Calculate the measure a cargo-mile on each leg adds to a policed vessel's.

    The measure is linear in the cargo-miles on each leg: a cargo-mile of the kind a
    transport measure counts adds \rho \phi_l / G on leg l (module docstring), one of
    the other kind nothing. ABSOLUTE and INTENSITY count no cargo-miles.

    Parameters
    ----------
    regulation
        Regulation policing the vessel.
    vessel
        Vessel whose measure is calculated.
    idx
        Time-step index, or the slice of the steps, the measure is calculated at.

    Returns
    -------
    tuple[list[FloatLike], list[FloatLike]] | None
        Measure an actual cargo-mile on each leg adds, in the order of
        ``Route.get_legs``; then that of a nominal cargo-mile. None where the
        measure counts no cargo-miles.
    """
    transport = (RegulationMeasureID.TRANSPORT, RegulationMeasureID.TRANSPORT_NOMINAL)
    if regulation.measure not in transport:
        return None

    legs = vessel.route.get_leg_keys()
    nothing: list[FloatLike] = [0.0] * len(legs)

    expectation = regulation.expectation
    capacity_ratio = expectation.vessel_capacity_ratio[vessel.name][idx]

    counted: list[FloatLike] = []

    for leg in legs:
        fraction = expectation.leg_fraction[leg][idx]
        counted.append(fraction * capacity_ratio / TON_TO_GRAM)

    if regulation.measure == RegulationMeasureID.TRANSPORT:
        return counted, nothing

    return nothing, counted


def calculate_achieved_measure(
    regulation: Regulation, vessel: Vessel, idx: int
) -> float:
    """
    Calculate a policed vessel's measure in the bunkering LP of a time step.

    Under any measure but INTENSITY, it is the measure of the cargo-miles on each
    leg of the work the LP sailed, which the bunkering writes on the vessel's
    expectation. Where the LP moved no work, they are the operating point's, and
    the measure is the vessel's, exactly.

    Parameters
    ----------
    regulation
        Regulation policing the vessel.
    vessel
        Vessel in the bunkering LP.
    idx
        Time-step index of the bunkering LP.

    Returns
    -------
    float
        Measure of the vessel, which turns its threshold into its allowance.
    """
    # the energy, and with it the measure, of an intensity regulation is a result of
    # the bunkering
    if regulation.measure == RegulationMeasureID.INTENSITY:
        energy: float = regulation.expectation.vessel_energy[vessel.name][idx]
        return energy / TON_TO_KG

    expectation = vessel.expectation
    cargo_miles = _CargoMiles(
        expectation.cargo_miles_leg_sailed.at[idx],
        expectation.cargo_miles_leg_nominal_sailed.at[idx],
    )

    return float(_calculate_measure(regulation, vessel, cargo_miles, idx))


def _calculate_measure(
    regulation: Regulation, vessel: Vessel, cargo_miles: _CargoMiles, idx: int | slice
) -> FloatLike:
    """
    Calculate a policed vessel's measure of the given cargo-miles.

    Parameters
    ----------
    regulation
        Regulation whose measure is calculated.
    vessel
        Vessel whose measure is calculated.
    cargo_miles
        Cargo-miles on each leg, in the order of ``Route.get_legs``, at the steps of
        `idx`.
    idx
        Time-step index, or the slice of the steps, the jurisdiction fractions and
        the capacity ratio are read at.

    Returns
    -------
    FloatLike
        1 for ABSOLUTE, 0 for INTENSITY, and M of the module docstring for the
        transport measures, in units that turn a threshold in grams per cargo-mile
        into tons.
    """
    if regulation.measure == RegulationMeasureID.ABSOLUTE:
        return 1.0

    if regulation.measure == RegulationMeasureID.INTENSITY:
        # an intensity regulation measures emissions per unit of energy, which only
        # the bunkering determines, so it has no fixed measure
        return 0.0

    if regulation.measure == RegulationMeasureID.TRANSPORT:
        counted = cargo_miles.actual
    else:
        counted = cargo_miles.nominal

    expectation = regulation.expectation
    legs = vessel.route.get_leg_keys()

    regulated_cargo_miles = 0.0
    for leg, cargo_miles_leg in zip(legs, counted, strict=True):
        fraction = expectation.leg_fraction[leg][idx]
        regulated_cargo_miles += fraction * cargo_miles_leg

    capacity_ratio = expectation.vessel_capacity_ratio[vessel.name][idx]

    return regulated_cargo_miles * capacity_ratio / TON_TO_GRAM
