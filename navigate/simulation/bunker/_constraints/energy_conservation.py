# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that fuel spend and shore power cover each energy demand."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import PORT_ENERGY_DEMANDS, EnergyDemandID
from navigate.simulation.bunker._build import add_constraint
from navigate.simulation.bunker._moved_work import (
    get_moved_work,
    set_moved_work_coefficients,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from navigate.core.nodes.converter import Converter
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._moved_work import MovedWork
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_energy_conservation_constraints(
    alg: BunkerAlgorithm, block: YearBlock, vessel: Vessel
) -> None:
    r"""
    Add the constraints that converter fuel spend covers each energy demand.

    Each energy demand is served by its own converter c: propulsion, electrical,
    and heat at sea; electrical and heat in port. For each demand d and leg (i, e)
    or port p (vessel index omitted):

        \eta_c \sum_{f in fuels(c)} \lambda_{c,f} x_{c,f,i,e} = E_{d,i,e}
        \eta_c \sum_{f in fuels(c)} \lambda_{c,f} y_{c,f,p}
        + s_p [d = electrical] = E_{d,p}

    where \eta is the converter efficiency, \lambda the effective lower heating
    value in GJ/t, x and y the fuel mass spent at sea and in port in tons/year, s
    the shore power in GJ/year, and E the energy demand in GJ/year. Converts fuel
    mass to delivered energy and pins it to the demand; shore power substitutes
    fuel for the electrical demand in port, up to its limit (shore_power_limit).

    A vessel type that can move work to speed bins takes the moved work's terms on
    the left-hand side, so that the energy delivered is the demand of the mix of
    its operating point and its bins; E stays the operating point's (_moved_work).
    The terms of each row are kept for the energy it delivered (dual_solution).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel whose constraints are added.
    """
    expectation = vessel.expectation
    route = vessel.route

    legs = route.get_legs()
    stops = route.get_stops()

    demands_sea = expectation.energy_sea_leg.at[block.idx]
    demands_port = expectation.energy_port.at[block.idx]

    for demand_type in EnergyDemandID:
        _add_sea_rows(alg, block, vessel, demand_type, demands_sea[demand_type], legs)

    for demand_type in PORT_ENERGY_DEMANDS:
        _add_port_rows(
            alg, block, vessel, demand_type, demands_port[demand_type], stops
        )

    moved = get_moved_work(block, vessel)

    if moved is not None:
        _set_moved_work_terms(alg, block, vessel, moved, demands_sea, demands_port)


def _add_sea_rows(
    alg: BunkerAlgorithm,
    block: YearBlock,
    vessel: Vessel,
    demand_type: EnergyDemandID,
    demand: list[float],
    legs: tuple[tuple[int, int], ...],
) -> None:
    """
    Add the sea energy-conservation rows of one energy demand.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel whose constraints are added.
    demand_type
        Energy demand the rows conserve.
    demand
        Sea energy demand per leg, in GJ/year.
    legs
        Origin and destination stop indices of each leg of the vessel's route.
    """
    v = vessel.name
    route = vessel.route
    converter = vessel.get_converter(demand_type)
    c = converter.name
    energy_per_ton = _calculate_energy_per_ton(vessel, converter)

    rows = block.energy_conservation_sea
    spend_sea = block.spend_sea
    model = alg.model

    for leg, (i, e) in enumerate(legs):
        key = (v, i, e, demand_type)
        constraint = add_constraint(
            alg, block, rows, key, "==", "energy_conservation_sea", route
        )
        model.set_rhs(constraint, demand[leg])

        for f, coefficient in energy_per_ton.items():
            model.set_coefficient(constraint, spend_sea[v, c, f, i, e], coefficient)


def _add_port_rows(
    alg: BunkerAlgorithm,
    block: YearBlock,
    vessel: Vessel,
    demand_type: EnergyDemandID,
    demand: list[float],
    stops: range,
) -> None:
    """
    Add the port energy-conservation rows of one energy demand.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel whose constraints are added.
    demand_type
        Energy demand the rows conserve.
    demand
        Port energy demand per stop, in GJ/year.
    stops
        Stop indices of the vessel's route.
    """
    v = vessel.name
    route = vessel.route
    converter = vessel.get_converter(demand_type)
    c = converter.name
    energy_per_ton = _calculate_energy_per_ton(vessel, converter)

    rows = block.energy_conservation_port
    spend_port = block.spend_port
    shore_power = block.shore_power
    model = alg.model

    for p in stops:
        key = (v, p, demand_type)
        constraint = add_constraint(
            alg, block, rows, key, "==", "energy_conservation_port", route
        )
        model.set_rhs(constraint, demand[p])

        for f, coefficient in energy_per_ton.items():
            model.set_coefficient(constraint, spend_port[v, c, f, p], coefficient)

        if demand_type == EnergyDemandID.ELECTRICAL and (v, p) in shore_power:
            model.set_coefficient(constraint, shore_power[v, p], 1.0)


def _set_moved_work_terms(
    alg: BunkerAlgorithm,
    block: YearBlock,
    vessel: Vessel,
    moved: MovedWork,
    demands_sea: Mapping[EnergyDemandID, list[float]],
    demands_port: Mapping[EnergyDemandID, list[float]],
) -> None:
    """
    Set the moved work's terms in a vessel's energy-conservation rows.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel whose rows the terms are set in.
    moved
        Moved work of the vessel type.
    demands_sea
        Sea energy demand of the operating point per energy demand type and leg, in
        GJ/year.
    demands_port
        Port energy demand of the operating point per energy demand type and stop,
        in GJ/year.
    """
    v = vessel.name
    route = vessel.route

    rows_sea = block.energy_conservation_sea
    rows_port = block.energy_conservation_port
    terms = block.moved_work_energy_terms
    model = alg.model

    for demand_type, demand in demands_sea.items():
        demand_bins = moved.bins.energy_sea_leg[demand_type]

        for leg, (i, e) in enumerate(route.get_legs()):
            row = rows_sea[v, i, e, demand_type]
            terms[row] = set_moved_work_coefficients(
                model, row, moved, demand_bins[leg], demand[leg]
            )

    for demand_type, demand in demands_port.items():
        demand_bins = moved.bins.energy_port[demand_type]

        for p in route.get_stops():
            row = rows_port[v, p, demand_type]
            terms[row] = set_moved_work_coefficients(
                model, row, moved, demand_bins[p], demand[p]
            )


def _calculate_energy_per_ton(vessel: Vessel, converter: Converter) -> dict[str, float]:
    """
    Calculate the energy a converter delivers per ton of each of its fuels.

    Parameters
    ----------
    vessel
        Vessel the converter belongs to.
    converter
        Converter whose fuels are converted.

    Returns
    -------
    dict[str, float]
        Efficiency times effective lower heating value per fuel name, in GJ/t.
    """
    c = converter.name
    efficiency = converter.efficiency.get()
    lhv = vessel.expectation.effective_lhv
    fuels = vessel.fuels_per_converter[c]

    return {f: efficiency * lhv[c, f] for f in fuels}
