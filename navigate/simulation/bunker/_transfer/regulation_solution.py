# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the regulation results of the bunkering LP to the expectations."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._block_weights import get_period_dual
from navigate.simulation.bunker._solver import evaluate
from navigate.simulation.bunker._vessel_totals import get_vessel_value

if TYPE_CHECKING:
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def transfer_regulation_solution(alg: BunkerAlgorithm, block: DateBlock) -> None:
    """
    Transfer the LP solution of each active regulation to its expectation.

    Per policed vessel the regulated emissions and energy, its type's over the count,
    and under INDIVIDUAL its remedial units, its share of its type's
    (``get_vessel_value``); per FLEXIBLE regulation the pooled remedial units and the
    shadow price of the pooled threshold: the cost of a unit of emissions, set by the
    remedial cost or by the cheapest compliant fuel available at scale.

    Remedial units below their tolerance are written as none, as the other transfers
    drop a mass or an energy below it: of two solutions of one LP, one holds them at
    zero and another at a rounding residual, and the policy takes a regulation with
    any remedial units as not complied with.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    idx = block.idx

    for r, v in block.regulation_emission_terms:
        expectation = alg.regulations[r].expectation
        count = block.counts[v]
        emissions = evaluate(alg.model, block.regulation_emission_terms[r, v])
        energy = evaluate(alg.model, block.regulation_energy_terms[r, v])

        expectation.vessel_emissions[v][idx] = emissions / count
        expectation.vessel_energy[v][idx] = energy / count

    for (r, v), remedial_factor in block.remedial_factor_individual.items():
        expectation = alg.regulations[r].expectation
        units = get_vessel_value(alg, block, v, remedial_factor)

        expectation.vessel_remedial_units[v][idx] = units

    for r, remedial_factor in block.remedial_factor_flexibility.items():
        expectation = alg.regulations[r].expectation
        constraint = block.regulation_threshold_flexibility[r]
        units = alg.model.value(remedial_factor)

        is_residual = units < alg.options.solution_tolerance
        expectation.pooled_remedial_units[idx] = 0.0 if is_residual else units
        expectation.pooled_shadow_price[idx] = -get_period_dual(alg, block, constraint)
