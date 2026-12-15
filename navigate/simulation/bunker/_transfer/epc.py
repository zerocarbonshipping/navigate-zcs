# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the EPC investment and slot price the expected bunkering foresees."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.bunker._year_weights import get_step_dual

if TYPE_CHECKING:
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def transfer_epc_sector(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Transfer each producer's EPC investment and slot price at a year's step.

    Every producer with an EPC sector gets both, an investment of 0 and no price
    where its sector has no columns at the step, so no earlier projection's is left;
    those of the time step's own year are committed (``commit_epc_capacity``). The
    price of the slots an order takes, a share of its capital, is
    \Pi = -\Delta \pi / \Omega, of the dual \pi of the slot row (``_epc``). An
    investment below the solver's tolerance is none. Only the expected scope orders.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    if alg.scope != BunkerScopeID.EXPECTED:
        return

    tolerance = alg.options.solution_tolerance

    for name, producer in alg.producers.items():
        if producer.epc_sector is None:
            continue

        expectation = producer.expectation
        slot = block.epc_slot.get(name)

        if slot is None:
            expectation.epc_investment[block.idx] = 0.0
            expectation.epc_slot_price[block.idx] = np.nan
            continue

        unit = alg.epc_layouts[name].unit
        dual = get_step_dual(alg, block, slot)

        investment = block.epc_investment.get(name)
        value = 0.0 if investment is None else alg.model.value(investment)
        added = 0.0 if value < tolerance else value

        expectation.epc_investment[block.idx] = added * unit
        expectation.epc_slot_price[block.idx] = -block.step_length * dual / unit
