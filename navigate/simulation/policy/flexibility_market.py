# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The flexibility markets of flexible regulations."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from navigate.core.enum_ import BunkerScopeID, ExpenseID, RegulationSchemeID
from navigate.simulation.policy._policed import calculate_vessel_account, select_policed
from navigate.util import calculate_total_tolerance, divide_nonzero, subtract

if TYPE_CHECKING:
    from navigate.core.nodes.regulation import Regulation
    from navigate.core.nodes.vessel import Vessel


class _Units(NamedTuple):
    """Remedial, flexibility and surplus units of a regulation or one of its vessels."""

    remedial: float
    flexibility: float
    surplus: float


class _Market(NamedTuple):
    """A regulation's flexibility market cleared at one time step."""

    remedial_cost: float
    flexibility_cost: float
    total: _Units
    vessels: dict[str, _Units]


def calculate_flexibility_markets(
    regulations: dict[str, Regulation],
    vessels: dict[str, Vessel],
    counts: dict[str, float],
    tolerance: float,
    scope: BunkerScopeID,
    idx: int,
) -> None:
    """
    Clear the flexibility market of each active FLEXIBLE regulation from the LP results.

    The non-compliance the remedial units leave uncovered is met with flexibility units
    bought from the vessels beyond their allowance, at the shadow price of the pooled
    threshold, scaled down when the surplus exceeds the demand; a heuristic allocates
    the units and their cost between the vessels.

    Parameters
    ----------
    regulations
        All regulations in the simulation.
    vessels
        All vessels in the simulation.
    counts
        Count of each vessel type in the bunkering LP, in the LP's order, which the
        sums over the vessels follow.
    tolerance
        Solution tolerance the bunkering LP was solved to.
    scope
        Scope of the bunkering LP: the existing market goes to the results, the
        expected one to the vessels' expected expenses.
    idx
        Time-step index of the bunkering LP.
    """
    for regulation in regulations.values():
        is_flexible = regulation.scheme == RegulationSchemeID.FLEXIBLE
        if not (regulation.active and is_flexible):
            continue

        market = _clear_flexibility_market(regulation, vessels, counts, tolerance, idx)

        if scope == BunkerScopeID.EXISTING:
            _record_market(regulation, vessels, market, idx)
        else:
            _calculate_expected_expenses(vessels, market, idx)


def _clear_flexibility_market(
    regulation: Regulation,
    vessels: dict[str, Vessel],
    counts: dict[str, float],
    tolerance: float,
    idx: int,
) -> _Market:
    """Clear the flexibility market of one regulation; see the public function."""
    expectation = regulation.expectation
    total_remedial = expectation.pooled_remedial_units[idx]
    remedial_cost = expectation.remedial_cost[idx]
    shadow_price = expectation.pooled_shadow_price[idx]

    policed = select_policed(regulation, counts)

    # per vessel, the units short of (non-compliance) or beyond (surplus) its allowance;
    # no LP makes a vessel's emissions equal its allowance, so an excess below the LP's
    # tolerance is real and adds up over the vessels to what the pool remediates
    balances = {}
    total_non_compliance = 0.0
    total_surplus = 0.0
    non_compliant_tolerance = 0.0
    for vessel_name, count in policed.items():
        account = calculate_vessel_account(regulation, vessels[vessel_name], idx)
        excess = float(subtract(account.emissions, account.allowance))
        non_compliance = max(excess, 0.0)
        surplus = max(-excess, 0.0)

        balances[vessel_name] = (non_compliance, surplus)
        total_non_compliance += count * non_compliance
        total_surplus += count * surplus

        if non_compliance > 0.0:
            non_compliant_tolerance += calculate_total_tolerance(tolerance, count)

    # the pooled row makes the non-compliance equal the remedial units to the LP's
    # noise, in tCO2e/year: twice the tolerance of a non-compliant vessel type's
    # total, as its excess differs from its term in the row by the row defining the
    # term and the LP resolves the term itself, and the tolerance each for the pooled
    # row and the remedial units, dropped below it
    pool_noise = 2.0 * (non_compliant_tolerance + tolerance)

    # the non-compliance not remediated is covered by flexibility units
    uncovered = subtract(total_non_compliance, total_remedial, tolerance=pool_noise)
    total_flexibility = float(uncovered)

    # the share of the non-compliance covered by flexibility units rather than
    # remediated, none where the remedial units cover it all
    share = float(divide_nonzero(total_flexibility, total_non_compliance))
    flexibility_fraction = max(share, 0.0)

    # the surplus may exceed the flexibility units when the surplus-generating fuels
    # pay off without the remuneration (e.g., through subsidies), an over-compliance
    # with the global target; remedial units beyond the non-compliance make the
    # flexibility units negative, which the scaling excludes
    if total_surplus > total_flexibility > 0.0:
        # the cost falls linearly from the threshold to the zero line, ignoring
        # negative emissions
        cost_scaling = float(divide_nonzero(total_flexibility, total_surplus))
        flexibility_cost = shadow_price * cost_scaling
    else:
        flexibility_cost = shadow_price

    # every vessel's non-compliance splits into remedial and flexibility units by the
    # same fraction, so a vessel whose pool remediates it all holds exactly its
    # non-compliance in remedial units, whatever the LP's noise in the pool's
    vessel_units = {}
    for vessel_name, (non_compliance, surplus) in balances.items():
        flexibility = non_compliance * flexibility_fraction
        remedial = non_compliance - flexibility
        vessel_units[vessel_name] = _Units(remedial, flexibility, surplus)

    total = _Units(total_remedial, total_flexibility, total_surplus)
    return _Market(remedial_cost, flexibility_cost, total, vessel_units)


def _record_market(
    regulation: Regulation, vessels: dict[str, Vessel], market: _Market, idx: int
) -> None:
    """Write a cleared flexibility market to the results."""
    results = regulation.results
    total = market.total

    total_remedial_expenses = total.remedial * market.remedial_cost
    total_flexibility_expenses = total.flexibility * market.flexibility_cost
    total_surplus_revenue = total.surplus * market.flexibility_cost

    results.remedial_units[idx] += total.remedial
    results.remedial_expenses[idx] += total_remedial_expenses
    results.flexibility_cost[idx] = market.flexibility_cost
    results.flexibility_units[idx] = total.flexibility
    results.flexibility_expenses[idx] = total_flexibility_expenses
    results.surplus_units[idx] = total.surplus
    results.surplus_revenue[idx] = total_surplus_revenue

    for vessel_name, units in market.vessels.items():
        vessel = vessels[vessel_name]

        remedial_expenses = units.remedial * market.remedial_cost
        flexibility_expenses = units.flexibility * market.flexibility_cost
        surplus_revenue = units.surplus * market.flexibility_cost

        vessel.results.remedial_units[regulation.name][idx] += units.remedial
        vessel.results.remedial_expenses[idx] += remedial_expenses
        vessel.results.flexibility_expenses[idx] += flexibility_expenses
        vessel.results.surplus_revenue[idx] += surplus_revenue


def _calculate_expected_expenses(
    vessels: dict[str, Vessel], market: _Market, idx: int
) -> None:
    """
    Add a cleared market's expenses to the expected expenses of its vessels.

    A vessel's remedial units are valued at the remedial cost, and its net
    flexibility units, flexibility minus surplus units, at the cost the market
    cleared at, which values its surplus revenue at that cost too.
    """
    for vessel_name, units in market.vessels.items():
        expenses = vessels[vessel_name].expectation.expenses
        net_units = units.flexibility - units.surplus

        remedial_expenses = units.remedial * market.remedial_cost
        flexibility_expenses = net_units * market.flexibility_cost

        expenses[ExpenseID.REMEDIAL][idx] += remedial_expenses
        expenses[ExpenseID.FLEXIBILITY][idx] += flexibility_expenses
