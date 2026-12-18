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
    from navigate.core.nodes.converter import Converter
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._moved_work import MovedWork
    from navigate.simulation.bunker._solver import Constraint, Model
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_energy_conservation_constraints(
    alg: BunkerAlgorithm, block: DateBlock, vessel: Vessel
) -> None:
    r"""
    Add the constraints that converter fuel spend covers each energy demand.

    Each energy demand is served by its own converter c: propulsion, electrical,
    and heat at sea; electrical and heat in port. For each demand d and leg (i, e)
    or port p (vessel index omitted):

        n Q_{d,i,e} <= \eta_c \sum_{f in fuels(c)} \lambda_{c,f} x_{c,f,i,e}
                    <= n (Q_{d,i,e} + H_{d,i,e})
        n Q_{d,p} <= \eta_c \sum_{f in fuels(c)} \lambda_{c,f} y_{c,f,p}
                     + s_p [d = electrical] <= n (Q_{d,p} + H_{d,p})

    where n is the vessel type's count, \eta the converter efficiency, \lambda the
    effective lower heating value in GJ/t, x and y the fuel mass the type spends at
    sea and in port in tons/year, s the shore power it draws in GJ/year
    (``_vessel_totals``), Q the energy a vessel needs and H the window above it up to
    which a vessel may burn, in GJ/year, as the fleet books them on the vessel's
    expectation (``book_energy`` in navigate.simulation.fleet). Converts fuel mass
    to delivered energy and bounds it by the booking, a row without a window an
    equality; shore power substitutes fuel for the electrical demand in port, up to
    its limit (shore_power_limit).

    A vessel type that can move work to speed bins takes the moved work's terms on
    the left-hand side, from the energy booked at its operating point and its bins
    (_moved_work), so that the bounds hold the energy of the mix of the two. The
    terms of each row are kept for the energy it delivered (dual_solution).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    vessel
        Vessel whose constraints are added.
    """
    route = vessel.route

    legs = route.get_legs()
    stops = route.get_stops()

    for demand_type in EnergyDemandID:
        _add_sea_rows(alg, block, vessel, demand_type, legs)

    for demand_type in PORT_ENERGY_DEMANDS:
        _add_port_rows(alg, block, vessel, demand_type, stops)

    moved = get_moved_work(block, vessel)

    if moved is not None:
        _set_moved_work_terms(alg, block, vessel, moved)


def _add_sea_rows(
    alg: BunkerAlgorithm,
    block: DateBlock,
    vessel: Vessel,
    demand_type: EnergyDemandID,
    legs: tuple[tuple[int, int], ...],
) -> None:
    """
    Add the sea energy-conservation rows of one energy demand.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    vessel
        Vessel whose constraints are added.
    demand_type
        Energy demand the rows conserve.
    legs
        Origin and destination stop indices of each leg of the vessel's route.
    """
    v = vessel.name
    route = vessel.route
    converter = vessel.get_converter(demand_type)
    c = converter.name
    energy_per_ton = _calculate_energy_per_ton(vessel, converter)

    expectation = vessel.expectation
    count = block.counts[v]
    needs = expectation.energy_need_sea[demand_type].at[block.idx]
    windows = expectation.energy_window_sea[demand_type].at[block.idx]

    rows = block.energy_conservation_sea
    spend_sea = block.spend_sea
    model = alg.model

    for leg, (i, e) in enumerate(legs):
        key = (v, i, e, demand_type)
        constraint = add_constraint(
            alg, block, rows, key, "==", "energy_conservation_sea", route
        )
        _set_bounds(model, constraint, count * needs[leg], count * windows[leg])

        for f, coefficient in energy_per_ton.items():
            model.set_coefficient(constraint, spend_sea[v, c, f, i, e], coefficient)


def _add_port_rows(
    alg: BunkerAlgorithm,
    block: DateBlock,
    vessel: Vessel,
    demand_type: EnergyDemandID,
    stops: range,
) -> None:
    """
    Add the port energy-conservation rows of one energy demand.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    vessel
        Vessel whose constraints are added.
    demand_type
        Energy demand the rows conserve.
    stops
        Stop indices of the vessel's route.
    """
    v = vessel.name
    route = vessel.route
    converter = vessel.get_converter(demand_type)
    c = converter.name
    energy_per_ton = _calculate_energy_per_ton(vessel, converter)

    expectation = vessel.expectation
    count = block.counts[v]
    needs = expectation.energy_need_port[demand_type].at[block.idx]
    windows = expectation.energy_window_port[demand_type].at[block.idx]

    rows = block.energy_conservation_port
    spend_port = block.spend_port
    shore_power = block.shore_power
    model = alg.model

    for p in stops:
        key = (v, p, demand_type)
        constraint = add_constraint(
            alg, block, rows, key, "==", "energy_conservation_port", route
        )
        _set_bounds(model, constraint, count * needs[p], count * windows[p])

        for f, coefficient in energy_per_ton.items():
            model.set_coefficient(constraint, spend_port[v, c, f, p], coefficient)

        if demand_type == EnergyDemandID.ELECTRICAL and (v, p) in shore_power:
            model.set_coefficient(constraint, shore_power[v, p], 1.0)


def _set_bounds(
    model: Model, constraint: Constraint, need: float, window: float
) -> None:
    """
    Set the bounds of an energy-conservation row: its need, and its window above.

    Parameters
    ----------
    model
        The LP the row belongs to.
    constraint
        The energy-conservation row, an equality as added.
    need
        Energy the row needs, its right-hand side, in GJ/year.
    window
        Window above the need up to which the row may burn, in GJ/year.
    """
    model.set_rhs(constraint, need)

    # the solver takes a width above zero only: a row without a window stays an
    # equality
    if window > 0.0:
        model.set_width(constraint, window)


def _set_moved_work_terms(
    alg: BunkerAlgorithm, block: DateBlock, vessel: Vessel, moved: MovedWork
) -> None:
    """
    Set the moved work's terms in a vessel type's energy-conservation rows.

    The terms take the energy booked for a vessel at the operating point and at the
    bins.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    vessel
        Vessel whose rows the terms are set in.
    moved
        Moved work of the vessel type.
    """
    v = vessel.name
    route = vessel.route
    expectation = vessel.expectation

    booked_sea = expectation.booked_energy_sea_leg.at[block.idx]
    booked_port = expectation.booked_energy_port.at[block.idx]

    rows_sea = block.energy_conservation_sea
    rows_port = block.energy_conservation_port
    terms = block.moved_work_energy_terms
    model = alg.model

    for demand_type, energy in booked_sea.items():
        energy_bins = moved.bins.booked_energy_sea_leg[demand_type]

        for leg, (i, e) in enumerate(route.get_legs()):
            row = rows_sea[v, i, e, demand_type]
            terms[row] = set_moved_work_coefficients(
                model, row, moved, energy_bins[leg], energy[leg]
            )

    for demand_type, energy in booked_port.items():
        energy_bins = moved.bins.booked_energy_port[demand_type]

        for p in route.get_stops():
            row = rows_port[v, p, demand_type]
            terms[row] = set_moved_work_coefficients(
                model, row, moved, energy_bins[p], energy[p]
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
