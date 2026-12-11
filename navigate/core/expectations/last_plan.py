# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The last plan of a vessel type: what the latest expected bunkering held it at.

The fleet writes it on the vessel's expectation right after each expected bunkering,
and books the energy of the vessel type in the bunkering LPs that follow at it
(``booking`` in navigate.simulation.fleet).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from navigate.util.types_ import FloatArray


@dataclass(frozen=True, kw_only=True)
class LastPlan:
    """
    The mix groups and the operation of a vessel type in the latest expected bunkering.

    A mix group is the vessels of the type whose cohorts carry one technology mix.
    The operation keeps the bins the bunkering sailed in some year, as their speeds,
    so that it can be sailed again on the route as it stands when it is read.

    Attributes
    ----------
    mixes
        Share of the vessels of each group carrying each technology, fraction.
    counts
        Vessels in each group.
    speeds_condition
        Speed in each sailing condition of each bin sailed, the bins on the last
        axis, in knots.
    time_shares
        Share of each year a ship sails at each bin, indexed by time-step on the
        first axis, fraction: zero before the time-step of the bunkering, and in a
        year from it on that the bunkering did not hold the vessel type, the shares
        of the year it held nearest by date.
    """

    mixes: tuple[FloatArray, ...]
    counts: tuple[float, ...]
    speeds_condition: FloatArray
    time_shares: FloatArray
