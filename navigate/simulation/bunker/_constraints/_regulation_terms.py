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
    from navigate.core.expectations.speed_bins import SpeedBins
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
    takes the moved work's terms of the allowance on the left-hand side, with the
    operating point's allowance R_op and bin k's

        R_k = \sum_l (a_l C_{k,l} + a'_l C'_{k,l})

    where a_l and a'_l are the allowance an actual and a nominal cargo-mile on leg
    l earns, read from the regulation's expectation, and C_{k,l} and C'_{k,l} the
    bin's actual and nominal cargo-miles on the leg (_moved_work).

    A regulation that gives the vessel no allowance per cargo-mile takes no terms,
    so that an allowance not earned by the work, as under ABSOLUTE, stays at the
    vessels in service. Whether it gives any is read over every time-step, not
    only the LP's: the expected bunkering reuses its rows at every step ahead, and
    a row whose allowance per cargo-mile falls to zero at a step so has its terms
    set to zero there rather than kept from the step before.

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
    if moved is None or not _earns_allowance_per_cargo_mile(regulation, vessel):
        return

    idx = alg.idx
    allowance = regulation.expectation.vessel_allowance[vessel.name][idx]
    allowance_bins = _calculate_allowance_bins(regulation, vessel, moved.bins, idx)

    set_moved_work_coefficients(alg, constraint, moved, allowance_bins, allowance)


def _earns_allowance_per_cargo_mile(regulation: Regulation, vessel: Vessel) -> bool:
    """
    Check whether a regulation gives a vessel any allowance per cargo-mile.

    Parameters
    ----------
    regulation
        Regulation giving the allowance.
    vessel
        Vessel policed.

    Returns
    -------
    bool
        True if an actual or a nominal cargo-mile on any leg of the vessel's route
        earns it an allowance at any time-step.
    """
    expectation = regulation.expectation
    v = vessel.name

    for leg in vessel.route.get_leg_keys():
        actual = expectation.cargo_mile_allowance[v, leg]
        nominal = expectation.cargo_mile_allowance_nominal[v, leg]

        if np.any(actual) or np.any(nominal):
            return True

    return False


def _calculate_allowance_bins(
    regulation: Regulation, vessel: Vessel, bins: SpeedBins, idx: int
) -> FloatArray:
    """
    Calculate the allowance each speed bin of a vessel earns under a regulation.

    Policy stores what a cargo-mile earns and the fleet the bins' cargo-miles, so
    the bunker, which reads both, derives the bins' allowance (ARCHITECTURE.md,
    Data-flow invariants).

    Parameters
    ----------
    regulation
        Regulation giving the allowance.
    vessel
        Vessel policed.
    bins
        Speed bins of the vessel.
    idx
        Time-step index the allowance per cargo-mile is read at.

    Returns
    -------
    FloatArray
        Allowance of each bin, in tCO2e/year.
    """
    v = vessel.name
    expectation = regulation.expectation

    allowance = np.zeros_like(bins.cargo_miles)

    for leg, key in enumerate(vessel.route.get_leg_keys()):
        actual = expectation.cargo_mile_allowance[v, key][idx]
        nominal = expectation.cargo_mile_allowance_nominal[v, key][idx]

        allowance += actual * bins.cargo_miles_leg[leg]
        allowance += nominal * bins.cargo_miles_leg_nominal[leg]

    return allowance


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
