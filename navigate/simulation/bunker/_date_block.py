# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The rows and columns of a held date of the bunkering LP, with their inputs."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._orders import RunningOrder
    from navigate.simulation.bunker._solver import Constraint, Terms, Variable


class DateBlock:
    """
    The rows and columns of one held date of the bunkering LP.

    A row of the block holds columns of the block alone, but for four kinds of row.
    The rows that hold the plants of the orders running at the date hold the order
    columns of the blocks they were ordered in, the block's own and earlier ones
    (``_orders``). The rows that hold a vessel type's speed within its limit of the
    block before hold the moved-work columns of the block before too
    (``speed_change``). The rows that hold the orders of a plant type to the sites
    left in a tier belong to the first block alone and hold the site-order columns of
    every block (``site_capacity``). The rows that carry a producer's EPC capacity to
    the next held date hold the capacity column of the next block too
    (``epc_capacity_change``). Each record keys an element of the LP by its key
    within its family.

    Parameters
    ----------
    idx
        Index of the time step of the held date.
    date
        The held date, as ``2031-01-01``, which ends the name of each of the block's
        rows and columns.
    gap
        The gap of the held date (``HeldDates`` in navigate.util), in years, which
        the block's EPC quantities stand for (``_epc``).
    period_weight
        Weight of the block's annual costs in the objective, the discount of its
        period to the time step the LP is built for (``_block_weights``), in
        discounted years.
    gap_weight
        Weight of a cost a year over the gap, the date's discount per year times the
        gap's length (``_block_weights``), in discounted years.
    """

    def __init__(
        self, idx: int, date: str, gap: float, period_weight: float, gap_weight: float
    ) -> None:
        self.idx: int = idx
        self.date: str = date
        self.gap: float = gap
        self.period_weight: float = period_weight
        self.gap_weight: float = gap_weight

        # the vessels in the block, each with its number of vessels
        self.vessels: dict[str, Vessel] = {}
        self.counts: dict[str, float] = {}

        # the right-hand sides of the regulation thresholds
        self.regulation_rhs_individual: dict[tuple[str, str], float] = {}
        self.regulation_rhs_flexibility: dict[str, float] = {}

        # regulation emission and energy terms per (regulation, vessel), for the
        # regulation solution
        self.regulation_emission_terms: dict[tuple[str, str], Terms] = {}
        self.regulation_energy_terms: dict[tuple[str, str], Terms] = {}

        # the moved-work terms of each energy-conservation row of a vessel type that
        # can move work, for the energy the row delivered
        self.moved_work_energy_terms: dict[Constraint, Terms] = {}

        # the orders of the block's step and earlier ones whose plants run at the date
        self.running_orders: list[RunningOrder] = []

        # vessel variables, each a total of the vessels of its type
        self.bunker: dict[tuple[str, int, str], Variable] = {}
        self.spend_sea: dict[tuple[str, str, str, int, int], Variable] = {}
        self.spend_port: dict[tuple[str, str, str, int], Variable] = {}
        self.mass_tank: dict[tuple[str, int, str], Variable] = {}
        self.shore_power: dict[tuple[str, int], Variable] = {}
        self.moved_work: dict[tuple[str, int], Variable] = {}

        # fuel-market variables: the supply of each tier of a fuel, the capacity of a
        # plant type a producer orders at the block's step and the part of it at the
        # sites of each site tier, and the output at the date of the plants of an
        # order, keyed by the date of the order's step
        self.supply: dict[tuple[str, int], Variable] = {}
        self.order: dict[tuple[str, str], Variable] = {}
        self.site_order: dict[tuple[str, str, int], Variable] = {}
        self.output: dict[tuple[str, str, str], Variable] = {}

        # EPC variables, per producer with an EPC sector: its capacity at the block's
        # step, the capacity it adds a year over the gap, and the slots it delivers
        # a year in each utilization tier and the capacity it leaves idle in each
        # idle band, in the sector's unit
        self.epc_capacity: dict[str, Variable] = {}
        self.epc_investment: dict[str, Variable] = {}
        self.epc_slots: dict[tuple[str, int], Variable] = {}
        self.epc_idle: dict[tuple[str, int], Variable] = {}

        # regulation variables
        self.remedial_factor_individual: dict[tuple[str, str], Variable] = {}
        self.remedial_factor_flexibility: dict[str, Variable] = {}
        self.pooled_term: dict[tuple[str, str], Variable] = {}

        # vessel constraints
        self.energy_conservation_sea: dict[
            tuple[str, int, int, EnergyDemandID], Constraint
        ] = {}
        self.energy_conservation_port: dict[
            tuple[str, int, EnergyDemandID], Constraint
        ] = {}
        self.pilot_fuel_sea: dict[tuple[str, str, int, int], Constraint] = {}
        self.pilot_fuel_port: dict[tuple[str, str, int], Constraint] = {}
        self.shore_power_limit: dict[tuple[str, int], Constraint] = {}
        self.mass_conservation: dict[tuple[str, int, str], Constraint] = {}
        self.mass_sufficient: dict[tuple[str, int, str], Constraint] = {}
        self.tank_capacity: dict[tuple[str, int, str], Constraint] = {}
        self.bunkered_equals_spent: dict[tuple[str, str], Constraint] = {}
        self.moved_work_within_year: dict[str, Constraint] = {}
        self.speed_rise: dict[str, Constraint] = {}
        self.speed_fall: dict[str, Constraint] = {}

        # fuel-market constraints
        self.fuel_balance: dict[str, Constraint] = {}
        self.bunkering_limit: dict[tuple[str, str], Constraint] = {}
        self.supply_capacity: dict[tuple[str, int], Constraint] = {}
        self.output_capacity: dict[tuple[str, str, str], Constraint] = {}
        self.feed_limit: dict[tuple[str, str], Constraint] = {}
        self.site_split: dict[tuple[str, str], Constraint] = {}
        self.site_capacity: dict[tuple[str, str, int], Constraint] = {}

        # EPC constraints
        self.epc_slot: dict[str, Constraint] = {}
        self.epc_tier: dict[tuple[str, int], Constraint] = {}
        self.epc_growth: dict[str, Constraint] = {}
        self.epc_idle_split: dict[str, Constraint] = {}
        self.epc_idle_band: dict[tuple[str, int], Constraint] = {}
        self.epc_capacity_change: dict[str, Constraint] = {}

        # regulation constraints
        self.regulation_threshold_individual: dict[tuple[str, str], Constraint] = {}
        self.regulation_threshold_flexibility: dict[str, Constraint] = {}
        self.pooled_term_definition: dict[tuple[str, str], Constraint] = {}
