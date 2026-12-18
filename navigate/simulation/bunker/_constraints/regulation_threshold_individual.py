# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the threshold constraints of each vessel type under INDIVIDUAL regulations."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import RegulationSchemeID
from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._constraints._regulation_terms import (
    calculate_regulation_terms,
    set_moved_allowance_coefficients,
)

if TYPE_CHECKING:
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_regulation_threshold_individual_constraints(
    alg: BunkerAlgorithm, block: DateBlock
) -> None:
    r"""
    Add the constraints that hold each policed vessel to its INDIVIDUAL threshold.

    For each regulation r and policed vessel type v:

        T_{r,v} - w_{r,v} <= n_v R_{r,v}

    where T is the term of calculate_regulation_terms, the fuel spend and shore
    power of the type's vessels weighted by regulation coefficients and jurisdiction
    fractions (for an intensity measure the coefficients fold in the threshold), w
    the remedial units bought for them, n the type's count and R the
    threshold-derived bound of a vessel, the allowance of its operating point
    (calculate_regulation_rhs_individual). Each vessel is held to its own allowance,
    as each spends alike. The remedial variable keeps the model feasible when the
    cap cannot be met; its objective cost prices non-compliance.

    A vessel type that can move work to speed bins takes the moved work's terms of
    its allowance on the left-hand side, zero unless the regulation's measure counts
    its cargo-miles, so that it is held to the allowance of the work at the speeds
    it sails (set_moved_allowance_coefficients).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    rows = block.regulation_threshold_individual

    for key in block.regulation_rhs_individual:
        add_constraint(alg, block, rows, key, "<=", "regulation_threshold_individual")

    set_regulation_threshold_individual_rows(alg, block)


def set_regulation_threshold_individual_rows(
    alg: BunkerAlgorithm, block: DateBlock
) -> None:
    """
    Set the right-hand side and coefficients of each INDIVIDUAL threshold row.

    They follow the regulation inputs, which the threshold adjustment rewrites
    between two solves (navigate.simulation.policy).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    rows = block.regulation_threshold_individual
    remedial_factor_individual = block.remedial_factor_individual
    model = alg.model

    for key, rhs in block.regulation_rhs_individual.items():
        r, v = key
        vessel = block.vessels[v]
        regulation = alg.regulations[r]
        constraint = rows[key]

        terms, emissions, energy = calculate_regulation_terms(block, vessel, regulation)

        # kept for the transfer of the regulation solution
        block.regulation_emission_terms[key] = emissions
        block.regulation_energy_terms[key] = energy

        model.set_rhs(constraint, rhs)

        for variable, weight in terms:
            model.set_coefficient(constraint, variable, weight)

        model.set_coefficient(constraint, remedial_factor_individual[key], -1.0)
        set_moved_allowance_coefficients(
            alg.model, block, constraint, vessel, regulation
        )


def calculate_regulation_rhs_individual(
    alg: BunkerAlgorithm, block: DateBlock
) -> dict[tuple[str, str], float]:
    """
    Calculate the right-hand side of each vessel type under INDIVIDUAL regulations.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.

    Returns
    -------
    dict[tuple[str, str], float]
        The allowance of the vessels of each policed type in the block, a vessel's
        times their count, per regulation and vessel name.
    """
    rhs: dict[tuple[str, str], float] = {}

    for r, regulation in alg.active_regulations.items():
        if regulation.scheme != RegulationSchemeID.INDIVIDUAL:
            continue

        for v in block.vessels:
            if not regulation.vessel_is_policed(v):
                continue

            allowance = regulation.expectation.vessel_allowance[v][block.idx]
            rhs[r, v] = allowance * block.counts[v]

    return rhs
