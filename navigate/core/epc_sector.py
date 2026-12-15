# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
A producer's EPC sector: the inputs that give it one, and its idle bands.

A producer with a finite, positive EpcCapacity has an EPC sector; with an EpcCapacity
of 0 it has none, and may order no plant. ``Producer.apply_defaults`` builds the
sector before ``check_requirements`` and ``check_consistency`` run, so an input may
still be unassigned there: the sector is then None, and ``check_requirements``
reports the input. The parser, the fuel domain and the bunkering LP read it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from navigate.util import is_negligible

if TYPE_CHECKING:
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray


@dataclass(frozen=True)
class EpcSector:
    """A producer's EPC inputs, where its EpcCapacity is finite and positive."""

    margin: float
    normal_utilization: float
    tiers: int
    maximum_growth: float
    decay: float
    idle_shares: tuple[float, ...]
    idle_decays: tuple[float, ...]

    @property
    def normal_idle(self) -> float:
        """Return the share of capacity idle at the normal utilization."""
        return 1.0 - self.normal_utilization

    @property
    def idle_edges(self) -> FloatArray:
        """Return the edges of the idle bands, shares of capacity from 0 to 1."""
        edges: FloatArray = np.cumsum((0.0, *self.idle_shares))
        return edges

    @property
    def full_idle_loss(self) -> float:
        """Return the share of capacity a fully idle year loses beyond the decay."""
        return float(np.dot(self.idle_decays, self.split_idle(1.0)))

    def split_idle(self, idle: float) -> FloatArray:
        """Split an idle share of capacity into the idle bands, each up to its share."""
        shares = np.array(self.idle_shares)
        split: FloatArray = np.clip(idle - self.idle_edges[:-1], 0.0, shares)
        return split

    def find_idle_band(self, idle: float) -> int:
        """Return the idle band holding an idle share, the lower one on an edge."""
        upper_edges = self.idle_edges[1:]
        return int(np.searchsorted(upper_edges, idle))

    def is_on_idle_edge(self, idle: float) -> bool:
        """Check whether an idle share lies on an edge of the idle bands."""
        return bool(np.any(is_negligible(self.idle_edges - idle, 1.0)))

    def is_free_to_keep(self, discount_rate: float) -> bool:
        """
        Check whether a unit of the sector's capacity would cost nothing to keep.

        A unit of capacity costs what its rents earn over the life it keeps, which
        has no end and no discount where the DiscountRate, the EpcDecay and the
        EpcIdleDecay of the band holding the share idle at the normal utilization are
        all 0: it then has no cost, and a sector that can grow grows without bound.

        Parameters
        ----------
        discount_rate
            Rate per year the expected bunkering discounts later years at.

        Returns
        -------
        bool
            Whether the rate, the decay and the normal band's idle decay are all 0.
        """
        band = self.find_idle_band(self.normal_idle)
        rates = (discount_rate, self.decay, self.idle_decays[band])
        return all(rate == 0.0 for rate in rates)


def has_epc_sector(capacity: float) -> bool:
    """Check whether an EpcCapacity gives a producer an EPC sector: finite, positive."""
    return 0.0 < capacity < math.inf


def build_epc_sector(producer: Producer) -> EpcSector | None:
    """Return a producer's EPC inputs, None without a sector or an input unassigned."""
    if not has_epc_sector(producer.epc_capacity):
        return None

    margin = producer.epc_margin
    utilization = producer.epc_normal_utilization
    tiers = producer.epc_tiers
    growth = producer.epc_maximum_growth
    decay = producer.epc_decay
    shares = producer.epc_idle_share
    decays = producer.epc_idle_decay

    if (
        margin is None
        or utilization is None
        or tiers is None
        or growth is None
        or decay is None
        or shares is None
        or decays is None
    ):
        return None

    return EpcSector(
        margin=margin,
        normal_utilization=utilization,
        tiers=tiers,
        maximum_growth=growth,
        decay=decay,
        idle_shares=tuple(shares),
        idle_decays=tuple(decays),
    )
