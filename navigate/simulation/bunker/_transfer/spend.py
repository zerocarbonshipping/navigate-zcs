# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the fuel spend at sea and in port to the vessel expectations and results."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.bunker._vessel_totals import get_vessel_value

if TYPE_CHECKING:
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def reset_spend_energy(alg: BunkerAlgorithm) -> None:
    """
    Start the spent energy of every fleet vessel from zero, also one out of the LP.

    Only the existing scope transfers spend, of the step's year, which is its one
    year block.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    if alg.scope != BunkerScopeID.EXISTING:
        return

    for fleet in alg.fleets.values():
        for vessel in fleet.vessels:
            vessel.expectation.reset_spend_energy()


def transfer_spend(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Transfer the fuel spend at sea and in port to the vessel expectations and results.

    The spent energy adds to what ``reset_spend_energy`` started from zero. A vessel
    spends its share of its type's fuel (``get_vessel_value``).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    if alg.scope != BunkerScopeID.EXISTING:
        return

    for (v, c, f, _, _), spend_sea in block.spend_sea.items():
        spend = get_vessel_value(alg, block, v, spend_sea)
        _transfer_spend(alg, block, v, c, f, spend)

    for (v, c, f, _), spend_port in block.spend_port.items():
        spend = get_vessel_value(alg, block, v, spend_port)
        _transfer_spend(alg, block, v, c, f, spend)


def _transfer_spend(
    alg: BunkerAlgorithm, block: YearBlock, v: str, c: str, f: str, spend: float
) -> None:
    """Transfer a vessel's spend of one entry to its expectation and results."""
    if spend == 0.0:
        return

    vessel = block.vessels[v]
    expectation = vessel.expectation

    # the effective LHV accounts for slip
    spend_energy = spend * expectation.effective_lhv[c, f]
    expectation.spend_energy[c] += spend_energy

    # the recorded emissions always count the slip, whatever a policy counts
    for emission_name in alg.emissions:
        ttw_consumption = expectation.ttw_consumption[c, f, emission_name]
        ttw_slip = expectation.ttw_slip[c, f, emission_name]

        ttw_emissions = (ttw_consumption + ttw_slip) * spend
        vessel.results.ttw[emission_name][block.idx] += ttw_emissions
