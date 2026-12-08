# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Calculate the regulated terms of a vessel in the regulation threshold constraints."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.simulation.bunker._moved_work import (
    get_moved_work,
    set_moved_work_coefficients,
)

if TYPE_CHECKING:
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.regulation import Regulation
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._solver import Constraint, Terms, Variable
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


class _Weights(NamedTuple):
    """The spend, emission and energy weights of a variable, before its fraction."""

    spend: float
    emission: float
    energy: float


class _Term(NamedTuple):
    """A regulated variable with its jurisdiction fraction and weights."""

    variable: Variable
    fraction: float
    weights: _Weights


def calculate_regulation_terms(
    alg: BunkerAlgorithm, vessel: Vessel, regulation: Regulation
) -> tuple[Terms, Terms, Terms]:
    r"""
    Calculate the three regulated terms of a vessel under a regulation.

    Over every variable the regulation can weigh for the vessel -- port spend and
    shore power at each port, and sea spend on each leg -- the three terms share
    one variable list and differ only in their weights:

        T = \sum_t \phi_t k_t z_t    (constraint term)
        M = \sum_t \phi_t e_t z_t    (emissions)
        Q = \sum_t \phi_t \lambda_t z_t    (energy)

    where z is a spend or shore-power variable, \phi the regulation's jurisdiction
    fraction of its port or leg, e its emission coefficient and k its spend
    coefficient, all read from the regulation's expectation, and \lambda its
    effective lower heating value (1 for shore power, already in GJ/year). T enters
    the threshold constraints and M the regulated-emissions rule (_rules.py); M and
    Q are evaluated at the solution, for the regulation's compliance and
    flexibility market.

    A variable whose fraction is 0 stays in the list at weight 0, so between
    builds the list changes only as the vessel's variables do: it grows with them,
    and loses a shore-power variable removed from the LP (_cleanup.py).

    Parameters
    ----------
    alg
        The algorithm instance.
    vessel
        Vessel for which regulatory impact is calculated.
    regulation
        Regulation being considered.

    Returns
    -------
    tuple[Terms, Terms, Terms]
        T as each variable with its weight, a variable appearing once as each is
        keyed by a distinct converter, fuel and port or leg; then M and Q.
    """
    v = vessel.name
    idx = alg.idx
    route = vessel.route
    ports = route.ports
    expectation = regulation.expectation

    fuels_per_port_converter = vessel.fuels_per_port_converter
    fuels_per_converter = vessel.fuels_per_converter

    port_weights = _calculate_weights(vessel, regulation, fuels_per_port_converter, idx)
    sea_weights = _calculate_weights(vessel, regulation, fuels_per_converter, idx)
    port_fractions = [expectation.port_fraction[port.name][idx] for port in ports]

    terms: list[_Term] = []

    # in ports
    for p, fraction in enumerate(port_fractions):
        for (c, f), weights in port_weights.items():
            terms.append(_Term(alg.spend_port[v, c, f, p], fraction, weights))

    # at sea
    for (i, e), leg in zip(route.get_legs(), route.get_leg_keys(), strict=True):
        fraction = expectation.leg_fraction[leg][idx]

        for (c, f), weights in sea_weights.items():
            terms.append(_Term(alg.spend_sea[v, c, f, i, e], fraction, weights))

    # shore power, at each port where the vessel has the variable
    for p, (port, fraction) in enumerate(zip(ports, port_fractions, strict=True)):
        if (v, p) not in alg.shore_power:
            continue

        spend = expectation.shore_power_spend_coefficient[v, port.name][idx]
        emission = expectation.shore_power_emission_coefficient[port.name][idx]
        weights = _Weights(spend, emission, 1.0)

        terms.append(_Term(alg.shore_power[v, p], fraction, weights))

    variables = [term.variable for term in terms]
    spends = [term.fraction * term.weights.spend for term in terms]
    emissions = [term.fraction * term.weights.emission for term in terms]
    energies = [term.fraction * term.weights.energy for term in terms]

    constraint_terms = list(zip(variables, spends, strict=True))
    emission_terms = list(zip(variables, emissions, strict=True))
    energy_terms = list(zip(variables, energies, strict=True))

    return constraint_terms, emission_terms, energy_terms


def set_moved_allowance_coefficients(
    alg: BunkerAlgorithm,
    constraint: Constraint,
    vessel: Vessel,
    regulation: Regulation,
) -> None:
    r"""
    Set the moved work's coefficients of a vessel's allowance in a row of its term.

    A regulation whose measure counts cargo-miles gives a vessel the allowance its
    cargo-miles on each leg earn, and a speed bin has other cargo-miles on its legs
    than the operating point where the route's sailing conditions differ in
    utilization. A vessel type that can move work to its bins is so held to the
    allowance of the mix of its operating point and its bins: the row of its term
    takes the moved work's terms of the allowance on the left-hand side
    (_moved_work), with the allowance of the cargo-miles of the operating point,
    R_op, and of bin k,

        R_k = \sum_l (a_l C_{k,l} + a'_l C'_{k,l})

    where a_l and a'_l are the allowance an actual and a nominal cargo-mile on leg
    l earns, read from the regulation's expectation, and C_{k,l} and C'_{k,l} the
    bin's actual and nominal cargo-miles on the leg.

    Every regulation sets the terms, at every build, so that a row the LP keeps
    between builds never holds those of an allowance per cargo-mile no longer
    given. R_op is the allowance of the operating point's cargo-miles, not the
    vessel's allowance: under ABSOLUTE and INTENSITY every a is zero, so every
    coefficient is an exact zero and an allowance not earned by the work stays at
    the vessels in service; under a transport measure the two agree to rounding.

    Parameters
    ----------
    alg
        The algorithm instance.
    constraint
        Row holding the vessel's term against its allowance.
    vessel
        Vessel whose allowance the row holds.
    regulation
        Regulation giving the allowance.
    """
    moved = get_moved_work(alg, vessel)
    if moved is None:
        return

    idx = alg.idx
    bins = moved.bins
    operating_point = vessel.expectation
    a, a_nominal = _get_allowance_per_cargo_mile(vessel, regulation, idx)

    cargo_miles = np.array(operating_point.cargo_miles_leg.at[idx])
    cargo_miles_nominal = np.array(operating_point.cargo_miles_leg_nominal.at[idx])

    allowance = a @ cargo_miles + a_nominal @ cargo_miles_nominal
    allowance_bins = a @ bins.cargo_miles_leg + a_nominal @ bins.cargo_miles_leg_nominal

    set_moved_work_coefficients(alg, constraint, moved, allowance_bins, allowance)


def _get_allowance_per_cargo_mile(
    vessel: Vessel, regulation: Regulation, idx: int
) -> tuple[FloatArray, FloatArray]:
    """
    Return the allowance a cargo-mile on each of a vessel's legs earns it.

    Policy stores what a cargo-mile earns and the fleet the cargo-miles, so the
    bunker, which reads both, derives the allowance (ARCHITECTURE.md, Data-flow
    invariants).

    Parameters
    ----------
    vessel
        Vessel policed.
    regulation
        Regulation giving the allowance.
    idx
        Time-step index the allowance is read at.

    Returns
    -------
    tuple[FloatArray, FloatArray]
        Allowance an actual cargo-mile on each leg earns, in the order of
        ``Route.get_legs``, in tCO2e/cargo-mile; then that of a nominal cargo-mile.
    """
    v = vessel.name
    expectation = regulation.expectation
    per_actual = expectation.allowance_per_cargo_mile
    per_nominal = expectation.allowance_per_cargo_mile_nominal

    keys = [(v, leg) for leg in vessel.route.get_leg_keys()]
    actual = np.array([per_actual[key][idx] for key in keys])
    nominal = np.array([per_nominal[key][idx] for key in keys])

    return actual, nominal


def _calculate_weights(
    vessel: Vessel,
    regulation: Regulation,
    fuels_per_converter: dict[str, dict[str, Fuel]],
    idx: int,
) -> dict[tuple[str, str], _Weights]:
    """
    Calculate the weights of each fuel of the given converters of a vessel.

    Parameters
    ----------
    vessel
        Vessel whose fuels are weighted.
    regulation
        Regulation whose coefficients weigh the fuels.
    fuels_per_converter
        The fuels to weigh per converter name.
    idx
        Time index the coefficients are read at.

    Returns
    -------
    dict[tuple[str, str], _Weights]
        Spend and emission coefficient and effective lower heating value, in
        GJ/t, per converter and fuel name.
    """
    v = vessel.name
    expectation = regulation.expectation
    lhv = vessel.expectation.effective_lhv

    weights: dict[tuple[str, str], _Weights] = {}

    for c, fuels in fuels_per_converter.items():
        for f in fuels:
            spend = expectation.spend_coefficient[v, c, f][idx]
            emission = expectation.emission_coefficient[v, c, f][idx]
            weights[c, f] = _Weights(spend, emission, lhv[c, f])

    return weights
