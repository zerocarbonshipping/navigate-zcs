# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
The plants the producers order in the expected bunkering LP, and where they run.

In the expected scope, a producer g orders capacity of a plant type u at a held
step h it may build at, \xi_{g,u,h} >= 0 in t/year, a column of the block of step
h. The order stands for the decisions over the block's gap, and its plants are
delivered over the gap one lead time after h. A share \theta_{u,h}(j) of it runs
at held date j, from its delivery until decommissioning retires it
(``PlantExpectation.order_running_share``), as the step's commitment of the order
delivers and retires it. The order's plants make the output \psi_{g,u,h,j} >= 0 of
the block of j, at most

    \psi_{g,u,h,j} - \theta_{u,h}(j) \xi_{g,u,h} <= 0              (output_capacity)

which enters the fuel's balance as a tier of supply does (fuel_balance). An output
costs what a ton of the plants of the order's vintage takes to run and deliver at
the date, \gamma_{g,u,h}(j), so an idle plant costs nothing to run, and an order
its capital,

    \kappa_{u,h} \sum_j \omega_j \theta_{u,h}(j)

with \kappa_{u,h} the levelized capital cost of a plant decided at h and \omega_j
the weight of block j (``_block_weights``): the capital charged on the capacity of
each block it runs in. The plants of a producer's orders running at a date use no
more of a feed \nu than the plants in service and in the pipeline leave of its
limit then, G_{g,\nu}(j) (feed_limit), and where the producer has an EPC sector,
the capital its orders at a step take to build takes the sector's slots over the
gap (epc_slot, ``_epc``).

A plant type may have site tiers, bands of sites at which a plant's capital costs
m_{u,\ell} >= 1 times its own, cheapest first. An order of such a type is split
over them,

    \xi_{g,u,h} - \sum_\ell \zeta_{g,u,h,\ell} = 0                    (site_split)

where \zeta_{g,u,h,\ell} >= 0 in t/year, the part at the sites of tier \ell, is a
column of the block of step h beside the order, and costs the capital its tier
adds, (m_{u,\ell} - 1) times the order's charge. A site stays taken once ordered,
so the orders of every step of the LP take a tier's sites from what the plants
committed before the LP's step leave of it, K_{u,\ell} in t/day,

    \sum_h n_{u,h} \zeta_{g,u,h,\ell} <= K_{u,\ell}                  (site_capacity)

with n_{u,h} the nameplate capacity a plant decided at h has per t/year it
produces. The cheaper sites so go to the orders they save the most capital,
whichever step those are of. A plant type without site tiers has no site orders
and neither row.

These letters are the subscripts of the orders throughout the package: g the
producer, u the plant type, h the step ordered at, j the held date, \nu the feed
and \ell the site tier.

An order's reduced cost so states that a producer orders a plant only where what
its plants earn over the years they run, the market price less their running
cost in each year they run at a profit, pays its capital charge at the factor of
the site tier it takes, the slots its capital takes and the rents of the feed
limits and the sites it takes up.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

if TYPE_CHECKING:
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.producer import Producer
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._solver import Variable
    from navigate.util.types_ import IntArray


class RunningOrder(NamedTuple):
    """An order whose plants run at a date, with the share of its capacity running."""

    producer: Producer
    plant: Plant
    ordered_at: DateBlock
    order: Variable
    share: float

    @property
    def output_key(self) -> tuple[str, str, str]:
        """Return the producer, plant type and date ordered at, which key the output."""
        return (self.producer.name, self.plant.name, self.ordered_at.date)


def is_orderable(producer: Producer, plant: Plant, idx: int, steps: IntArray) -> bool:
    """
    Check whether a producer can order a plant type at a step of the LP.

    It can where it may build the type, its EPC sector has capacity if it has one, a
    plant of the type produces, and the plants ordered run at a step the LP holds:
    an order whose plants run at no block has no use in it. The EPC capacity at a
    step of the LP is that at the LP's step, as no commitment has changed it since.

    Parameters
    ----------
    producer
        The producer.
    plant
        Plant type of the order.
    idx
        Index of the step ordered at.
    steps
        Indices of the dates the LP holds.

    Returns
    -------
    bool
        True if the producer can order the plant type at the step.
    """
    expectation = plant.expectation
    running_at = steps[steps >= idx]

    is_allowed = producer.allow_plants[plant.name]
    has_capacity = producer.expectation.epc_capacity[idx] > 0.0
    produces = expectation.production[idx] > 0.0
    runs = bool(np.any(expectation.order_running_share[idx][running_at] > 0.0))

    return is_allowed and has_capacity and produces and runs


def list_running_orders(
    producers: dict[str, Producer], blocks: list[DateBlock], block: DateBlock
) -> list[RunningOrder]:
    """
    List the orders of a block's step and the steps before whose plants run then.

    Parameters
    ----------
    producers
        All producers in the simulation.
    blocks
        Date blocks whose orders are listed: those built so far, the block's own
        last, as no order of a later step runs at its date.
    block
        The date block.

    Returns
    -------
    list[RunningOrder]
        Each order with a share of its capacity running at the block's date.
    """
    running_orders: list[RunningOrder] = []

    for ordered_at in blocks:
        for producer in producers.values():
            for plant in producer.plants:
                order = ordered_at.order.get((producer.name, plant.name))
                if order is None:
                    continue

                shares = plant.expectation.order_running_share[ordered_at.idx]
                share = float(shares[block.idx])
                if share == 0.0:
                    continue

                running = RunningOrder(producer, plant, ordered_at, order, share)
                running_orders.append(running)

    return running_orders
