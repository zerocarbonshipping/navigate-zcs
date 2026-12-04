# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
The mix of speed bins a vessel type's work takes, from the shares the bunkering moved.

The operating point of a vessel type with speed bins (``SpeedBins``) sails bin k for a
share o_k of its year, and a ship-year of it carries C_0 = \sum_k o_k C_k cargo-miles,
with C_k those of a ship-year at bin k. The bunkering LP moves a share a_k of the work
of a ship-year at the operating point to bin k, where it takes t_k = C_0 / C_k
ship-years (navigate.simulation.bunker), and leaves a_0 = 1 - \sum_k a_k at the
operating point. The work of one ship-year at the operating point so takes

    z_k = a_k t_k + a_0 o_k

ship-years at bin k, s = \sum_k z_k in all, and a ship sailing the mix spends z_k / s
of its year at bin k, carrying C_0 / s cargo-miles.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.util import subtract

if TYPE_CHECKING:
    from collections.abc import Mapping

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.util.types_ import FloatArray


class SpeedMix(NamedTuple):
    """The ship-years the work of a ship-year takes, and the bins a ship sails it at."""

    ship_years: float
    time_shares: FloatArray


def calculate_speed_mix(bins: SpeedBins, shares: FloatArray) -> SpeedMix:
    """
    Calculate the mix of bins the work of a ship-year at the operating point takes.

    The shares are those the bunkering LP moved, which it leaves an exact zero below
    its tolerance and adds up to an exact whole where it leaves none of the work at
    the operating point; the work left is then an exact zero, so a choice of one bin
    is that bin exactly.

    Parameters
    ----------
    bins
        Speed bins the bunkering LP solved with.
    shares
        Share of the work moved to each bin, a, fraction.

    Returns
    -------
    SpeedMix
        Ship-years the work takes, s, and share of the year a ship sailing the mix
        spends at each bin, z / s, fraction.
    """
    o = bins.operating_shares
    cargo_miles = bins.cargo_miles

    t = (cargo_miles @ o) / cargo_miles
    a_0 = float(subtract(1.0, np.sum(shares)))

    z = shares * t + a_0 * o
    s = float(np.sum(z))

    return SpeedMix(s, z / s)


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
