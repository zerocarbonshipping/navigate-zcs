# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
The mix of speed bins a vessel type's work takes, from the shares the bunkering moved.

The bins (``SpeedBins``) are indexed by k from 0. The operating point sails bin k for
a share o_k of its year, and a ship-year of it carries C_op = \sum_k o_k C_k
cargo-miles, with C_k those of a ship-year at bin k. The bunkering LP moves a share
m_k of the work of a ship-year at the operating point to bin k, where it takes
t_k = C_op / C_k ship-years (navigate.simulation.bunker), and leaves r = 1 - \sum_k m_k
at the operating point. The work of one ship-year at the operating point so takes

    z_k = m_k t_k + r o_k

ship-years at bin k, s = \sum_k z_k in all, and a ship sailing the mix spends z_k / s
of its year at bin k, carrying C_op / s cargo-miles.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.util import subtract

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.vessel import Vessel
    from navigate.util.types_ import FloatArray


class SpeedMix(NamedTuple):
    """The bins a ship sails the work of a ship-year at, and the ship-years it takes."""

    bins: SpeedBins
    ship_years: float
    time_shares: FloatArray


def calculate_vessel_mix(vessel: Vessel, idx: int) -> SpeedMix | None:
    """
    Calculate the mix of a vessel type's bins its work takes at a time-step.

    The bins are those on the vessel's expectation, the shares those the latest
    bunkering LP of the time-step moved to them.

    Parameters
    ----------
    vessel
        Vessel type of the work.
    idx
        Time-step of the bunkering LP.

    Returns
    -------
    SpeedMix | None
        The mix; None where the vessel type has no bins.
    """
    expectation = vessel.expectation
    bins = expectation.speed_bins

    if bins is None:
        return None

    return calculate_speed_mix(bins, expectation.moved_work_shares[idx])


def calculate_speed_mix(bins: SpeedBins, m: FloatArray) -> SpeedMix:
    """
    Calculate the mix of bins the work of a ship-year at the operating point takes.

    The bunkering LP leaves a share an exact zero below its tolerance and the shares
    an exact whole where it leaves none of the work at the operating point; r is
    then an exact zero, so a choice of one bin is that bin exactly.

    Parameters
    ----------
    bins
        Speed bins the bunkering LP solved with.
    m
        Share of the work moved to each bin, fraction.

    Returns
    -------
    SpeedMix
        The bins, the ship-years the work takes, s, and the share of the year a ship
        sailing the mix spends at each bin, z / s, fraction.
    """
    o = bins.operating_shares
    t = calculate_ship_years_per_work(bins)
    r = float(subtract(1.0, np.sum(m)))

    z = m * t + r * o
    s = float(np.sum(z))

    return SpeedMix(bins, s, z / s)


def calculate_ship_years(vessel: Vessel, idx: int) -> float:
    """
    Calculate the ship-years the work of a ship-year at the operating point takes.

    Parameters
    ----------
    vessel
        Vessel type of the work.
    idx
        Time-step of the bunkering LP.

    Returns
    -------
    float
        Ship-years the work takes at the bins the latest bunkering LP of the
        time-step moved it to, s; 1 where the vessel type has no bins.
    """
    mix = calculate_vessel_mix(vessel, idx)
    return 1.0 if mix is None else mix.ship_years


def calculate_ship_years_per_work(bins: SpeedBins) -> FloatArray:
    """
    Calculate the ship-years a bin takes per ship-year of the operating point's work.

    Parameters
    ----------
    bins
        Speed bins of the vessel type.

    Returns
    -------
    FloatArray
        t_k = C_op / C_k of each bin, in ship-years per ship-year.
    """
    cargo_miles_op = calculate_operating_cargo_miles(bins)

    t: FloatArray = cargo_miles_op / bins.cargo_miles
    return t


def calculate_operating_cargo_miles(bins: SpeedBins) -> float:
    r"""
    Calculate the cargo-miles of a ship-year at the operating point of a vessel's bins.

    The bunkering LP takes the operating point's cargo-miles by the same definition
    (``_moved_work`` in navigate.simulation.bunker).

    Parameters
    ----------
    bins
        Speed bins of the vessel type.

    Returns
    -------
    float
        C_op = \sum_k o_k C_k, in cargo-miles/year.
    """
    return float(bins.cargo_miles @ bins.operating_shares)


def mix_per_key(
    values: Mapping[EnergyDemandID, FloatArray], time_shares: FloatArray
) -> dict[EnergyDemandID, FloatArray]:
    """
    Mix the values of the bins per energy demand type, by the share of the year at each.

    A share of one takes the bin's values exactly.

    Parameters
    ----------
    values
        Value of each bin per energy demand type, the bins on the last axis.
    time_shares
        Share of the year at each bin, fraction.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Value of the mix per energy demand type.
    """
    return {key: value @ time_shares for key, value in values.items()}


def stack_bins(values: Sequence[FloatArray] | Sequence[float]) -> FloatArray:
    """Stack the values of bins on a last axis."""
    return np.stack(values, axis=-1)


def stack_per_key(
    values: Sequence[Mapping[EnergyDemandID, FloatArray]],
) -> dict[EnergyDemandID, FloatArray]:
    """Stack the values of bins on a last axis, per energy demand type."""
    return {key: stack_bins([value[key] for value in values]) for key in values[0]}
