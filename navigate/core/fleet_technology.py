# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The effects and the cost flows of a fleet's technologies, held by the Fleet node."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.types_ import CurveInput
    from navigate.util.types_ import FloatArray, IntArray


@dataclass(slots=True, eq=False)
class TechnologyEffects:
    """
    The effects of a fleet's technologies on a vessel that carries them.

    Every array holds one entry per technology, in the fleet's technology order, the
    order of a technology mix. The effects are read off the technologies once and
    hold for the whole run, as a technology's effects can be set in DEFINE only.
    The cost flows are held apart, per amortization horizon, in
    ``TechnologyCostFlows``.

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


@dataclass(slots=True, eq=False)
class TechnologyCostFlows:
    """
    The CAPEX and OPEX cost flows of a fleet's technologies, per amortization horizon.

    An installation is amortized over the years it serves: a vessel's lifetime for a
    newbuild, the remaining lifetime of the vessels at a retrofit cycle for a retrofit.
    The flows are built on demand for the investment decision time, and a new decision
    time starts a new set.

    Parameters
    ----------
    time
        Investment decision time the flows start at, in years.
    by_horizon
        Cost flow of each technology, in the fleet's technology order, per horizon in
        years, in currency/year.
    """

    time: float
    by_horizon: dict[float, list[FloatArray]] = field(default_factory=dict)
