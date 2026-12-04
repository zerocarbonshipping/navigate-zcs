# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Remove LP elements of vessels, fuels, shore power, limits and regulations gone."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._constraints.bunkering_limit import is_limited
from navigate.simulation.bunker._constraints.entry_offer import is_feed_limited
from navigate.simulation.bunker._constraints.regulation_threshold_flexibility import (
    is_pooled,
)
from navigate.simulation.bunker._constraints.shore_power_limit import (
    can_draw_shore_power,
)
from navigate.simulation.bunker._moved_work import get_moved_bins
from navigate.simulation.bunker._variables import can_bunker

if TYPE_CHECKING:
    from collections.abc import Callable

    from navigate.simulation.bunker._build import VesselKey
    from navigate.simulation.bunker._solver import Constraint, Variable
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def remove_redundant_vessel(alg: BunkerAlgorithm, v: str) -> None:
    """
    Remove a vessel, its count and its LP variables and constraints.

    Parameters
    ----------
    alg
        The algorithm instance.
    v
        Name of vessel being removed from the model.
    """
    del alg.vessels[v]
    del alg.counts[v]

    model = alg.model

    _remove_vessel_elements(v, alg.bunker, model.remove_variable)
    _remove_vessel_elements(v, alg.bunker_peak, model.remove_variable)
    _remove_vessel_elements(v, alg.spend_sea, model.remove_variable)
    _remove_vessel_elements(v, alg.spend_port, model.remove_variable)
    _remove_vessel_elements(v, alg.mass_tank, model.remove_variable)
    _remove_vessel_elements(v, alg.shore_power, model.remove_variable)
    _remove_vessel_elements(v, alg.moved_work, model.remove_variable)

    _remove_vessel_elements(v, alg.energy_conservation_sea, model.remove_constraint)
    _remove_vessel_elements(v, alg.energy_conservation_port, model.remove_constraint)
    _remove_vessel_elements(v, alg.pilot_fuel_sea, model.remove_constraint)
    _remove_vessel_elements(v, alg.pilot_fuel_port, model.remove_constraint)
    _remove_vessel_elements(v, alg.shore_power_limit, model.remove_constraint)
    _remove_vessel_elements(v, alg.mass_conservation, model.remove_constraint)
    _remove_vessel_elements(v, alg.mass_sufficient, model.remove_constraint)
    _remove_vessel_elements(v, alg.tank_capacity, model.remove_constraint)
    _remove_vessel_elements(v, alg.bunkered_equals_spent, model.remove_constraint)
    _remove_vessel_elements(v, alg.bunker_below_peak, model.remove_constraint)

    if v in alg.moved_work_within_year:
        model.remove_constraint(alg.moved_work_within_year.pop(v))


def remove_redundant_fuels_from_ports(alg: BunkerAlgorithm) -> None:
    """
    Remove the LP elements of fuels ports stop selling, and of limits gone.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    for v, p, f in list(alg.bunker):
        if not can_bunker(alg.vessels[v], p, f, alg.idx):
            alg.model.remove_variable(alg.bunker.pop((v, p, f)))
            alg.model.remove_constraint(alg.bunker_below_peak.pop((v, p, f)))

    still_bunkerable = {(v, f) for v, _, f in alg.bunker}

    for key in list(alg.bunker_peak):
        if key not in still_bunkerable:
            alg.model.remove_variable(alg.bunker_peak.pop(key))

    for port_name, f in list(alg.bunkering_limit):
        if not is_limited(alg.ports[port_name], f, alg.idx):
            alg.model.remove_constraint(alg.bunkering_limit.pop((port_name, f)))


def remove_redundant_feed_gaps(alg: BunkerAlgorithm) -> None:
    """
    Remove the feed-gap constraints of entry offers whose feed gap is unlimited.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    for key in list(alg.entry_feed_gap):
        if not is_feed_limited(alg, *key):
            alg.model.remove_constraint(alg.entry_feed_gap.pop(key))


def remove_redundant_shore_power(alg: BunkerAlgorithm) -> None:
    """
    Remove the shore power, with its limit, that vessels can no longer draw at a port.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    for v, p in list(alg.shore_power):
        if not can_draw_shore_power(alg.vessels[v], p, alg.idx):
            alg.model.remove_variable(alg.shore_power.pop((v, p)))
            alg.model.remove_constraint(alg.shore_power_limit.pop((v, p)))


def remove_redundant_moved_work(alg: BunkerAlgorithm) -> None:
    """
    Remove the moved work to bins a vessel type no longer has, with its coefficients.

    A bin is gone where the type has fewer bins, its operating point moved to the
    bin, or its fleet no longer manages its speed. The variable leaves every row it
    stood in at zero before it is removed, as the removed column stays in the model
    and a coefficient left on it would still count in the selection's test of which
    rows bind (_selection.py, Precision). A vessel type left without moved work
    loses its row of the year's work.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    for v, k in list(alg.moved_work):
        bins = alg.vessels[v].expectation.speed_bins
        if bins is not None and k in get_moved_bins(bins):
            continue

        variable = alg.moved_work.pop((v, k))

        for constraint in _get_moved_work_rows(alg, v):
            alg.model.set_coefficient(constraint, variable, 0.0)

        alg.model.remove_variable(variable)

    still_moving = {v for v, _ in alg.moved_work}

    for v in list(alg.moved_work_within_year):
        if v not in still_moving:
            alg.model.remove_constraint(alg.moved_work_within_year.pop(v))


def _get_moved_work_rows(alg: BunkerAlgorithm, v: str) -> list[Constraint]:
    """Return every row of a vessel type its moved work can stand in."""
    rows = [
        *_get_vessel_elements(v, alg.energy_conservation_sea),
        *_get_vessel_elements(v, alg.energy_conservation_port),
        *_get_vessel_elements(v, alg.shore_power_limit),
        *_get_vessel_elements(v, alg.tank_capacity),
    ]

    if v in alg.moved_work_within_year:
        rows.append(alg.moved_work_within_year[v])

    return rows


def remove_redundant_regulations(alg: BunkerAlgorithm) -> None:
    """
    Remove the variables and constraints of regulations and of pooled vessels gone.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    for key in list(alg.remedial_factor_individual):
        if key not in alg.regulation_rhs_individual:
            alg.model.remove_variable(alg.remedial_factor_individual.pop(key))
            alg.model.remove_constraint(alg.regulation_threshold_individual.pop(key))

    for key in list(alg.remedial_factor_flexibility):
        if key not in alg.regulation_rhs_flexibility:
            alg.model.remove_variable(alg.remedial_factor_flexibility.pop(key))
            alg.model.remove_constraint(alg.regulation_threshold_flexibility.pop(key))

    for r, v in list(alg.pooled_term):
        if not is_pooled(alg, r, v):
            alg.model.remove_variable(alg.pooled_term.pop((r, v)))
            alg.model.remove_constraint(alg.pooled_term_definition.pop((r, v)))


def _remove_vessel_elements[K: VesselKey, E: (Variable, Constraint)](
    v: str, container: dict[K, E], remove: Callable[[E], None]
) -> None:
    """
    Remove a vessel's variables or constraints from the LP model and their dict.

    Parameters
    ----------
    v
        Name of the vessel, the first element of the keys removed.
    container
        Variable or constraint dict of one family on the algorithm.
    remove
        The model's remover of the family's element kind.
    """
    for key in list(container):
        if key[0] == v:
            remove(container.pop(key))


def _get_vessel_elements[K: VesselKey, E: (Variable, Constraint)](
    v: str, container: dict[K, E]
) -> list[E]:
    """Return a vessel's variables or constraints of one family."""
    return [element for key, element in container.items() if key[0] == v]
