# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the fleet-pooled threshold constraints of FLEXIBLE-scheme regulations."""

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


def add_regulation_threshold_flexibility_constraints(
    alg: BunkerAlgorithm, block: DateBlock
) -> None:
    r"""
    Add the constraints that hold the policed vessels to a FLEXIBLE pooled threshold.

    For each regulation r:

        \sum_{v policed} T_{r,v} - w_r <= \sum_{v policed} n_v R_{r,v}

    where T is a vessel type's term of calculate_regulation_terms, w the remedial
    units bought for the pool, n a type's count and R the threshold-derived bound of
    a vessel, as in regulation_threshold_individual, so that the right-hand side is
    the pool's allowance (calculate_regulation_rhs_flexibility). Vessels over their
    individual target are balanced by vessels under it; only the pooled excess is
    priced through the remedial variable.

    T is a variable of its own here, free and defined by a constraint per policed
    vessel type:

        \sum_t \phi_t k_t z_t - T_{r,v} = 0

    so that the dual of that row prices the allowance the vessels earn
    (dual_solution).

    A vessel type that can move work to speed bins takes the moved work's terms of
    its allowance on the left-hand side of its definition, zero unless the
    regulation's measure counts its cargo-miles (set_moved_allowance_coefficients):
    its term is then its emissions net of the allowance its moved work adds, and the
    right-hand side, which sums the allowances of the operating points, holds the
    pool to the allowance of the work at the speeds sailed.

    The flexibility market reads the pooled non-compliance against w within a noise
    bound derived from the form of these rows (flexibility_market.py); a change to
    their form changes that bound.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    rows = block.regulation_threshold_flexibility
    definitions = block.pooled_term_definition

    for r in block.regulation_rhs_flexibility:
        add_constraint(alg, block, rows, r, "<=", "regulation_threshold_flexibility")

    for key in block.pooled_term:
        add_constraint(alg, block, definitions, key, "==", "pooled_term_definition")

    set_regulation_threshold_flexibility_rows(alg, block)


def set_regulation_threshold_flexibility_rows(
    alg: BunkerAlgorithm, block: DateBlock
) -> None:
    """
    Set the right-hand side and coefficients of each FLEXIBLE pool's rows.

    They follow the regulation inputs, which the threshold adjustment rewrites
    between two solves (navigate.simulation.policy).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    rows = block.regulation_threshold_flexibility
    definitions = block.pooled_term_definition
    model = alg.model

    for r, rhs in block.regulation_rhs_flexibility.items():
        model.set_rhs(rows[r], rhs)
        model.set_coefficient(rows[r], block.remedial_factor_flexibility[r], -1.0)

    for key, pooled_term in block.pooled_term.items():
        r, v = key
        vessel = block.vessels[v]
        regulation = alg.regulations[r]
        definition = definitions[key]

        terms, emissions, energy = calculate_regulation_terms(block, vessel, regulation)

        # kept for the transfer of the regulation solution
        block.regulation_emission_terms[key] = emissions
        block.regulation_energy_terms[key] = energy

        for variable, weight in terms:
            model.set_coefficient(definition, variable, weight)

        model.set_coefficient(definition, pooled_term, -1.0)
        set_moved_allowance_coefficients(
            alg.model, block, definition, vessel, regulation
        )

        model.set_coefficient(rows[r], pooled_term, 1.0)


def is_pooled(
    alg: BunkerAlgorithm, block: DateBlock, regulation_name: str, vessel_name: str
) -> bool:
    """
    Check whether a regulation pools a vessel in a year of the LP.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    regulation_name
        Name of the regulation.
    vessel_name
        Name of the vessel.

    Returns
    -------
    bool
        True if the regulation is active and FLEXIBLE, the vessel is in the block and
        the regulation polices it.
    """
    if regulation_name not in block.regulation_rhs_flexibility:
        return False

    if vessel_name not in block.vessels:
        return False

    return alg.regulations[regulation_name].vessel_is_policed(vessel_name)


def calculate_regulation_rhs_flexibility(
    alg: BunkerAlgorithm, block: DateBlock
) -> dict[str, float]:
    """
    Calculate the pooled right-hand sides of FLEXIBLE regulations in a year.

    The pool sums the allowance of each policed vessel type, a vessel's times the
    type's count.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.

    Returns
    -------
    dict[str, float]
        The pooled allowance per regulation name.
    """
    pools: dict[str, float] = {}

    for r, regulation in alg.active_regulations.items():
        if regulation.scheme != RegulationSchemeID.FLEXIBLE:
            continue

        rhs = 0.0
        for v in block.vessels:
            if not regulation.vessel_is_policed(v):
                continue

            allowance = regulation.expectation.vessel_allowance[v][block.idx]
            rhs += allowance * block.counts[v]

        pools[r] = rhs

    return pools
