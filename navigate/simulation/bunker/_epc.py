# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
A producer's EPC sector in the expected bunkering LP: its capacity, slots and price.

A producer g with an EPC sector has, in the LP of step t, columns at each held
date h from t to the last it can order a plant at, H_g. Each is a rate a year over
the gap of h, \Delta_h years (``HeldDates`` in navigate.util), as the orders of h
stand for that gap. Its capacity E_{g,h}, the capital of the plants it can deliver
a year, is a column from the held date after t on; at t it is the capacity the
commitments so far leave, \bar{E}_{g,t}, which the rows hold on their right-hand
sides. The plants ordered at h take their capital to build as slots over the gap,
which the sector delivers in J tiers of utilization q, U_{g,h,q} >= 0 a year,

    \sum_u (B_{u,h} / P_{u,h}) \xi_{g,u,h} - \Delta_h \sum_q U_{g,h,q} = 0   (epc_slot)
    U_{g,h,q} - E_{g,h} / J <= 0                                         (epc_tier)

with \xi_{g,u,h} the order (``_orders``), B_{u,h} the capital to build a plant of
type u decided at h, at a site of factor 1, whatever site tier the order takes, and
P_{u,h} its production. A slot of tier q costs Y q / J of the capital it builds,
with Y the tier slope. The slot row is an equality, so the sector cannot leave slots
unsold to keep its capacity from idling.

Before H_g, the sector splits the capacity it leaves idle into idle bands \sigma,
V_{g,h,\sigma} >= 0, invests I_{g,h} >= 0 a year where it can grow, and carries its
capacity to the held date after h, h^+:

    E_{g,h} - \sum_q U_{g,h,q} - \sum_\sigma V_{g,h,\sigma} <= 0        (epc_idle_split)
    V_{g,h,\sigma} - X_\sigma E_{g,h} <= 0                               (epc_idle_band)
    I_{g,h} - \chi E_{g,h} <= 0                                          (epc_growth)
    E_{g,h^+} - \beta_h E_{g,h} + \sum_\sigma \Lambda_{h,\sigma} V_{g,h,\sigma}
        - \Delta_h I_{g,h} = 0                                  (epc_capacity_change)

with X_\sigma the band's share of capacity, \chi the growth limit, \beta_h the share
of capacity the gap of h keeps with nothing idle and \Lambda_{h,\sigma} what a unit
of band \sigma held idle over it costs of the next capacity (``fuel/epc``), each
written for the gap of each held date. The capacity-change row belongs to the block
of h and holds the capacity column of the block of h^+, the one EPC row linking
blocks. The capacity at H_g serves no later order, so that step has slots alone
(``EpcLayout.carries_on``).

The split row is an inequality: the idle bands hold at least the capacity the slots
leave, and they hold exactly that, the true split, only where capacity is worth
keeping. Where the next capacity is worth nothing to the LP, as at a margin of 0,
the bands may hold more and the LP's own next capacity lie below the one the step's
commitment writes (``commit_epc_capacity``), which is the sector's state: the LP
then sheds only capacity it has no use for.

Investment costs Z a unit and a slot its adder, both a year over the gap, so both
weigh by the gap's weight \Omega_h (``_block_weights``). The slot row's dual
\pi_{g,h} is then the price of the slots, a share of the capital an order at h takes,

    \Pi_{g,h} = -\Delta_h \pi_{g,h} / \Omega_h

paid at the date's discount per year. An order's reduced cost so adds to its capital
charge, the feed rents and the site charges the slots its capital takes at that
price: a producer orders a plant only where what its plants earn pays for those too.
Below the normal utilization the price falls with the decay an order saves the idle
capacity, below zero where most of it would idle; where every tier is full, a
scarcity rent comes on top.

In currency, a sector's columns would lie orders of magnitude from the LP's others,
so they and its rows are in the producer's own unit F_g: the largest capital to
build per t/year among the plant types it can order in the LP. The slot row's order
coefficients then lie in (0, 1] and its costs within the orders' range. Nothing in
that unit leaves the package.

These letters add to the subscripts of the orders throughout the package: t the
step the LP is built at, h^+ the held date after h, q the utilization tier and
\sigma the idle band. A producer has no EPC columns or rows in an LP where it can
order no plant, or only plants that take no capital to build.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.bunker._orders import is_orderable

if TYPE_CHECKING:
    from collections.abc import Iterator

    from navigate.core.epc_sector import EpcSector
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.producer import Producer
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._solver import Terms
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


class EpcLayout(NamedTuple):
    """Where a producer's EPC sector sits in an LP: its inputs, unit and last step."""

    sector: EpcSector
    unit: float
    last_idx: int

    def carries_on(self, idx: int) -> bool:
        """
        Whether the sector carries its capacity on from a held date to the next.

        The capacity at the last step serves no later order, so that step has slots
        alone: no idle bands, investment or capacity change.

        Parameters
        ----------
        idx
            Index of the step.

        Returns
        -------
        bool
            Whether the step comes before the sector's last step.
        """
        return idx < self.last_idx


def lay_out_epc_sectors(alg: BunkerAlgorithm) -> dict[str, EpcLayout]:
    """
    Return, per producer with a sector and a slot to take, the unit and last step.

    Only the expected scope orders, so only its LP holds EPC sectors.

    Parameters
    ----------
    alg
        The algorithm instance, its held dates set.

    Returns
    -------
    dict[str, EpcLayout]
        The layout of each producer's EPC sector, by producer name.
    """
    layouts: dict[str, EpcLayout] = {}

    if alg.scope != BunkerScopeID.EXPECTED:
        return layouts

    steps = alg.held.steps

    for producer in alg.producers.values():
        if producer.epc_sector is None:
            continue

        unit = 0.0
        last_idx = None

        for h in steps.tolist():
            for plant in producer.plants:
                if is_orderable(producer, plant, h, steps):
                    unit = max(unit, calculate_capital_intensity(plant, h))
                    last_idx = h

        if last_idx is not None and unit > 0.0:
            layouts[producer.name] = EpcLayout(producer.epc_sector, unit, last_idx)

    return layouts


def iterate_epc_sectors(
    alg: BunkerAlgorithm, block: DateBlock
) -> Iterator[tuple[Producer, EpcLayout]]:
    """
    Walk each producer whose EPC sector has columns at a block's step, with its layout.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.

    Yields
    ------
    tuple[Producer, EpcLayout]
        The producer and the layout of its sector.
    """
    for name, layout in alg.epc_layouts.items():
        if block.idx <= layout.last_idx:
            yield alg.producers[name], layout


def calculate_capital_intensity(plant: Plant, idx: int) -> float:
    """
    Calculate the capital to build a plant decided at a step per t/year it produces.

    Parameters
    ----------
    plant
        The plant type, producing at the step.
    idx
        Index of the step the plant is decided at.

    Returns
    -------
    float
        Capital to build per production, in currency/(t/year).
    """
    expectation = plant.expectation
    return float(expectation.capital_to_build[idx] / expectation.production[idx])


def list_capacity_terms(
    block: DateBlock, producer: Producer, layout: EpcLayout, coefficient: float
) -> tuple[Terms, float]:
    """
    List a coefficient times a producer's EPC capacity at a block's step, as row terms.

    The capacity at the LP's own step has no column but is held, so there the term
    moves to the right-hand side.

    Parameters
    ----------
    block
        The date block.
    producer
        The producer.
    layout
        The layout of the producer's sector.
    coefficient
        Coefficient of the capacity on the row's left-hand side.

    Returns
    -------
    tuple[Terms, float]
        The terms the row holds, and the right-hand side the capacity leaves it, in
        the sector's unit.
    """
    capacity = block.epc_capacity.get(producer.name)

    if capacity is None:
        held = producer.expectation.epc_capacity[block.idx] / layout.unit
        return [], -coefficient * held

    return [(capacity, coefficient)], 0.0
