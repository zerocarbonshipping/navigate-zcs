# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that dual-fuel converters burn their minimum pilot fuel."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.core.nodes.converter import Converter
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_pilot_fuel_constraints(
    alg: BunkerAlgorithm, block: YearBlock, vessel: Vessel
) -> None:
    r"""
    Add the constraints that dual-fuel converters burn enough pilot fuel.

    For each dual-fuel converter c and leg (i, e), and analogously per port p
    with the port spend y (vessel index omitted):

        (1 - \phi_c) \sum_{f in pilot(c)} \lambda_{c,f} x_{c,f,i,e}
            - \phi_c \sum_{f in main(c)} \lambda_{c,f} x_{c,f,i,e} >= 0

    i.e. the pilot fuels carry at least the fraction \phi of the converter's fuel
    energy, where \phi is the converter's minimum pilot fuel fraction and \lambda
    the effective lower heating value in GJ/t. Dual-fuel combustion needs a
    pilot-fuel share to ignite the main fuel. The propulsion converter gets no
    port rows: it serves no port energy demand.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel whose constraints are added.
    """
    route = vessel.route

    legs = route.get_legs()
    stops = route.get_stops()

    for converter in vessel.get_converters():
        if not converter.is_dual_fuel():
            continue

        c = converter.name
        coefficients = _calculate_pilot_coefficients(vessel, converter)
        _add_sea_rows(alg, block, vessel, c, coefficients, legs)

        # the propulsion converter serves no port energy demand
        if c in vessel.fuels_per_port_converter:
            _add_port_rows(alg, block, vessel, c, coefficients, stops)


def _add_sea_rows(
    alg: BunkerAlgorithm,
    block: YearBlock,
    vessel: Vessel,
    c: str,
    coefficients: dict[str, float],
    legs: tuple[tuple[int, int], ...],
) -> None:
    """
    Add the sea pilot-fuel rows of one converter.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel whose constraints are added.
    c
        Converter name.
    coefficients
        Pilot-fuel coefficient of each fuel name, in GJ/t.
    legs
        Origin and destination stop indices of each leg of the vessel's route.
    """
    v = vessel.name
    route = vessel.route

    rows = block.pilot_fuel_sea
    spend_sea = block.spend_sea
    model = alg.model

    for i, e in legs:
        key = (v, c, i, e)
        constraint = add_constraint(
            alg, block, rows, key, ">=", "pilot_fuel_sea", route
        )

        for f, coefficient in coefficients.items():
            model.set_coefficient(constraint, spend_sea[v, c, f, i, e], coefficient)


def _add_port_rows(
    alg: BunkerAlgorithm,
    block: YearBlock,
    vessel: Vessel,
    c: str,
    coefficients: dict[str, float],
    stops: range,
) -> None:
    """
    Add the port pilot-fuel rows of one converter.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel whose constraints are added.
    c
        Converter name.
    coefficients
        Pilot-fuel coefficient of each fuel name, in GJ/t.
    stops
        Stop indices of the vessel's route.
    """
    v = vessel.name
    route = vessel.route

    rows = block.pilot_fuel_port
    spend_port = block.spend_port
    model = alg.model

    for p in stops:
        key = (v, c, p)
        constraint = add_constraint(
            alg, block, rows, key, ">=", "pilot_fuel_port", route
        )

        for f, coefficient in coefficients.items():
            model.set_coefficient(constraint, spend_port[v, c, f, p], coefficient)


def _calculate_pilot_coefficients(
    vessel: Vessel, converter: Converter
) -> dict[str, float]:
    """
    Calculate the pilot-fuel coefficient of each usable fuel of a converter.

    Parameters
    ----------
    vessel
        Vessel the converter belongs to.
    converter
        Dual-fuel converter whose fuels are weighted.

    Returns
    -------
    dict[str, float]
        Effective lower heating value per fuel name, weighted by 1 - fraction for
        pilot fuels and by -fraction for main fuels, in GJ/t.
    """
    c = converter.name
    fraction = converter.minimum_pilot_fuel.get()
    lhv = vessel.expectation.effective_lhv
    fuels = vessel.fuels_per_converter[c]

    coefficients: dict[str, float] = {}

    for f, fuel in fuels.items():
        is_pilot = fuel.fuel_type in converter.pilot_fuel_types
        weight = 1.0 - fraction if is_pilot else -fraction
        coefficients[f] = weight * lhv[c, f]

    return coefficients
