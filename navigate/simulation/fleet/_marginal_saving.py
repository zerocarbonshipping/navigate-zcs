# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Marginal cost saving of a technology or a speed change."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.fleet._residual_energy import calculate_mix_energy
from navigate.simulation.fleet._trip import sum_energy_per_leg
from navigate.simulation.fleet.shore_power import calculate_shore_power_limit

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._technology_mix import TechnologyEffects
    from navigate.simulation.fleet._trip import ConditionLegs
    from navigate.util.types_ import FloatArray, FloatLike


def calculate_marginal_technology_saving(
    vessel: Vessel,
    condition_legs: ConditionLegs,
    effects: TechnologyEffects,
    mix: FloatArray,
    technology_idx: int,
    idx: slice,
) -> FloatArray:
    """
    Calculate the marginal cost saving of a technology on vessels carrying a mix.

    The saving is what the mix costs less with the technology on every vessel than
    with it on none, so the technology saves on what the others of the mix leave.
    The change is valued by each input of the bunkering LP it moves, at that input's
    shadow price in the expected bunkering solve. The change of the residual energy
    is valued at the energy prices, summed at sea and in port. The change of the
    shore-power limit in each port (``calculate_shore_power_limit``) is valued at the
    price of the vessel's limit there.

    The shadow prices hold at the energy and limits the expected bunkering was solved
    with, those of the vessel type's own mix: the further a mix lies from it, the less
    the prices say about the saving. Shore-power capacity is undervalued where the
    vessel's limit already covers its whole electrical demand in a port, which takes
    an availability of 1 and enough capacity on every vessel of the type: a GJ more
    of limit then saves nothing, and its price is zero.

    Parameters
    ----------
    vessel
        Vessel on which the technology is evaluated.
    condition_legs
        Leg of each sailing condition of the vessel's route.
    effects
        Effects of the fleet's technologies.
    mix
        Share of the vessels carrying each technology, fraction; the share of the
        technology evaluated plays no part.
    technology_idx
        Index of the technology in the fleet's technology order.
    idx
        Time-steps of the evaluation.

    Returns
    -------
    FloatArray
        Marginal cost saving at each of the time-steps, in currency/year.
    """
    expectation = vessel.expectation

    mix_off = mix.copy()
    mix_on = mix.copy()

    mix_off[technology_idx] = 0.0
    mix_on[technology_idx] = 1.0

    inputs_off = _calculate_lp_inputs(vessel, condition_legs, effects, mix_off, idx)
    inputs_on = _calculate_lp_inputs(vessel, condition_legs, effects, mix_on, idx)

    sea_off, port_off, limit_off = inputs_off
    sea_on, port_on, limit_on = inputs_on

    price_sea = expectation.energy_conservation_pi_sea.at[idx]
    price_port = expectation.energy_conservation_pi_port.at[idx]
    price_limit = expectation.shore_power_limit_pi_port.at[idx]

    saving_sea = _sum_energy_savings(sea_on, sea_off, price_sea)
    saving_port = _sum_energy_savings(port_on, port_off, price_port)
    saving_limit = _sum_limit_savings(limit_on, limit_off, price_limit)

    # a slice of time-steps always yields an array
    return np.asarray(saving_sea + saving_port + saving_limit)


def _calculate_lp_inputs(
    vessel: Vessel,
    condition_legs: ConditionLegs,
    effects: TechnologyEffects,
    mix: FloatArray,
    idx: slice,
) -> tuple[
    dict[EnergyDemandID, FloatArray],
    dict[EnergyDemandID, FloatArray],
    list[FloatArray],
]:
    """
    Calculate the inputs of the bunkering LP that a technology mix sets.

    Parameters
    ----------
    vessel
        Vessel on which the mix is evaluated.
    condition_legs
        Leg of each sailing condition of the vessel's route.
    effects
        Effects of the fleet's technologies.
    mix
        Share of the vessels carrying each technology, fraction.
    idx
        Time-steps of the evaluation.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Residual energy at sea per energy demand type, the leg axis first, in
        GJ/year.
    dict[EnergyDemandID, FloatArray]
        Residual energy in port per energy demand type, the port axis first, in
        GJ/year.
    list[FloatArray]
        Shore-power limit per port, in GJ/year.
    """
    expectation = vessel.expectation

    demand_sea = _stack_steps(expectation.operational_energy_sea_condition.at[idx])
    demand_port = _stack_steps(expectation.operational_energy_port.at[idx])

    times_sea = np.asarray(expectation.time_sea_condition.at[idx], dtype=float)
    times_port = np.asarray(expectation.time_port.at[idx], dtype=float)

    sea, port, potential = calculate_mix_energy(
        vessel,
        effects,
        [mix],
        [1.0],
        demand_sea,
        demand_port,
        times_sea,
        times_port,
    )

    sea_leg = sum_energy_per_leg(condition_legs, sea)
    limit = calculate_shore_power_limit(vessel, potential, idx)

    return sea_leg, port, limit


def _stack_steps(
    energies: Mapping[EnergyDemandID, Sequence[FloatArray]],
) -> dict[EnergyDemandID, FloatArray]:
    """Stack the energy of each step into one array per type, the step axis first."""
    return {key: np.asarray(value, dtype=float) for key, value in energies.items()}


def calculate_marginal_speed_saving(
    vessel: Vessel,
    condition_legs: ConditionLegs,
    residual_sea: Mapping[EnergyDemandID, Sequence[FloatLike]],
    residual_port: Mapping[EnergyDemandID, Sequence[FloatLike]],
    idx: int,
) -> float:
    """
    Calculate the marginal cost saving of a speed change.

    The change from the energy of the expected bunkering solve, the optimal
    polytope's reference, to the residual energy at the new speed is valued at that
    solve's energy shadow prices, summed at sea and in port. The residual energies
    must include the effect of the current technology uptake to match the reference.

    Parameters
    ----------
    vessel
        Vessel whose speed changes.
    condition_legs
        Leg of each sailing condition of the vessel's route.
    residual_sea
        Residual energy at sea per energy demand type and condition, in GJ/year.
    residual_port
        Residual energy in port per energy demand type and port, in GJ/year.
    idx
        Current time-step index.

    Returns
    -------
    float
        Marginal cost saving, in currency/year.
    """
    expectation = vessel.expectation

    residual_sea_leg = sum_energy_per_leg(condition_legs, residual_sea)

    baseline_sea = expectation.energy_conservation_rhs_sea.at[idx]
    baseline_port = expectation.energy_conservation_rhs_port.at[idx]

    price_sea = expectation.energy_conservation_pi_sea.at[idx]
    price_port = expectation.energy_conservation_pi_port.at[idx]

    saving_sea = _sum_energy_savings(residual_sea_leg, baseline_sea, price_sea)
    saving_port = _sum_energy_savings(residual_port, baseline_port, price_port)

    return float(saving_sea + saving_port)


def _sum_energy_savings(
    residual_energy: Mapping[EnergyDemandID, FloatArray | Sequence[FloatLike]],
    baseline_energy: Mapping[EnergyDemandID, FloatArray | Sequence[FloatLike]],
    shadow_prices: Mapping[EnergyDemandID, Sequence[FloatLike]],
) -> FloatLike:
    """
    Sum the cost saved by moving each step's energy from the baseline to the residual.

    A step is a leg at sea or a port. The saving of a step is negative where its
    residual exceeds its baseline, as at a higher speed.

    Parameters
    ----------
    residual_energy
        Residual energy per energy demand type and step, in GJ/year.
    baseline_energy
        Baseline energy per energy demand type and step, in GJ/year.
    shadow_prices
        Shadow price per energy demand type and step, in currency/GJ.

    Returns
    -------
    FloatLike
        Cost saved, in currency/year.
    """
    saving: FloatLike = 0.0

    for energy_id, residuals in residual_energy.items():
        baselines = baseline_energy[energy_id]
        prices = shadow_prices[energy_id]
        for residual, baseline, price in zip(residuals, baselines, prices, strict=True):
            saving += price * (baseline - residual)

    return saving


def _sum_limit_savings(
    limits: Sequence[FloatArray],
    baselines: Sequence[FloatArray],
    prices: Sequence[FloatArray],
) -> FloatLike:
    """
    Sum the cost saved by moving each port's shore-power limit from its baseline.

    The price of a limit is its shadow price in the expected bunkering solve, a
    change of the cost per GJ the limit rises by, zero or negative, so a limit saves
    the negative of its price per GJ.

    Parameters
    ----------
    limits
        Shore-power limit per port, in GJ/year.
    baselines
        Baseline shore-power limit per port, in GJ/year.
    prices
        Price of the shore-power limit per port, in currency/GJ.

    Returns
    -------
    FloatLike
        Cost saved, in currency/year.
    """
    saving: FloatLike = 0.0

    for limit, baseline, price in zip(limits, baselines, prices, strict=True):
        saving -= price * (limit - baseline)

    return saving
