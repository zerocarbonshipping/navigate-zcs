# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Bunkering LP of one scope, built, solved and transferred at every time-step.

``Simulation`` runs one instance for existing and one for expected bunkering;
the other modules of the package build, solve and transfer through it.
"""

from __future__ import annotations

import logging
from itertools import pairwise
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import BunkerScopeID, TimingID
from navigate.simulation.bunker._block_weights import (
    calculate_gap_weights,
    calculate_period_weights,
)
from navigate.simulation.bunker._constraints.bunkered_equals_spent import (
    add_bunkered_equals_spent_constraints,
)
from navigate.simulation.bunker._constraints.bunkering_limit import (
    add_bunkering_limit_constraints,
)
from navigate.simulation.bunker._constraints.energy_conservation import (
    add_energy_conservation_constraints,
)
from navigate.simulation.bunker._constraints.epc_capacity_change import (
    add_epc_capacity_change_constraints,
)
from navigate.simulation.bunker._constraints.epc_growth import (
    add_epc_growth_constraints,
)
from navigate.simulation.bunker._constraints.epc_idle import (
    add_epc_idle_constraints,
)
from navigate.simulation.bunker._constraints.epc_slot import (
    add_epc_slot_constraints,
)
from navigate.simulation.bunker._constraints.epc_tier import (
    add_epc_tier_constraints,
)
from navigate.simulation.bunker._constraints.feed_limit import (
    add_feed_limit_constraints,
)
from navigate.simulation.bunker._constraints.fuel_balance import (
    add_fuel_balance_constraints,
)
from navigate.simulation.bunker._constraints.mass_conservation import (
    add_mass_conservation_constraints,
)
from navigate.simulation.bunker._constraints.mass_sufficient import (
    add_mass_sufficient_constraints,
)
from navigate.simulation.bunker._constraints.moved_work_within_year import (
    add_moved_work_within_year_constraints,
)
from navigate.simulation.bunker._constraints.output_capacity import (
    add_output_capacity_constraints,
)
from navigate.simulation.bunker._constraints.pilot_fuel import (
    add_pilot_fuel_constraints,
)
from navigate.simulation.bunker._constraints.regulation_threshold_flexibility import (
    add_regulation_threshold_flexibility_constraints,
    calculate_regulation_rhs_flexibility,
    set_regulation_threshold_flexibility_rows,
)
from navigate.simulation.bunker._constraints.regulation_threshold_individual import (
    add_regulation_threshold_individual_constraints,
    calculate_regulation_rhs_individual,
    set_regulation_threshold_individual_rows,
)
from navigate.simulation.bunker._constraints.shore_power_limit import (
    add_shore_power_limit_constraints,
)
from navigate.simulation.bunker._constraints.site_capacity import (
    add_site_capacity_constraints,
)
from navigate.simulation.bunker._constraints.site_split import (
    add_site_split_constraints,
)
from navigate.simulation.bunker._constraints.speed_change import (
    add_speed_change_constraints,
)
from navigate.simulation.bunker._constraints.supply_capacity import (
    add_supply_capacity_constraints,
)
from navigate.simulation.bunker._constraints.tank_capacity import (
    add_tank_capacity_constraints,
)
from navigate.simulation.bunker._costs import calculate_bunker_prices
from navigate.simulation.bunker._date_block import DateBlock
from navigate.simulation.bunker._energy_without_demand import (
    find_rows_without_demand,
    transfer_energy_prices_without_demand,
)
from navigate.simulation.bunker._epc import lay_out_epc_sectors
from navigate.simulation.bunker._objectives import (
    set_epc_objectives,
    set_market_objectives,
    set_order_objectives,
    set_regulation_objectives,
    set_vessel_objectives,
)
from navigate.simulation.bunker._optimize import check_solve_status, solve_lp
from navigate.simulation.bunker._transfer.bunker import transfer_bunker
from navigate.simulation.bunker._transfer.cargo_miles import transfer_cargo_miles
from navigate.simulation.bunker._transfer.dual_solution import (
    calculate_row_solutions,
    transfer_dual_solution,
    transfer_overburned_energy,
)
from navigate.simulation.bunker._transfer.epc import transfer_epc_sector
from navigate.simulation.bunker._transfer.fuel_market import transfer_fuel_market
from navigate.simulation.bunker._transfer.moved_work_shares import (
    transfer_moved_work_shares,
)
from navigate.simulation.bunker._transfer.orders import transfer_orders
from navigate.simulation.bunker._transfer.regulation_solution import (
    transfer_regulation_solution,
)
from navigate.simulation.bunker._transfer.shore_power import transfer_shore_power
from navigate.simulation.bunker._transfer.skipped_dates import transfer_skipped_dates
from navigate.simulation.bunker._transfer.spend import (
    reset_spend_energy,
    transfer_spend,
)
from navigate.simulation.bunker._variables import (
    add_epc_variables,
    add_market_variables,
    add_regulation_variables,
    add_vessel_variables,
)
from navigate.simulation.bunker.solver_backend import create_solver
from navigate.util import (
    HeldDates,
    calculate_held_dates,
    lay_out_held_dates,
    step_lengths,
    timed,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from navigate.core.enum_ import SolverBackendID
    from navigate.core.general_nodes.bunker_options import BunkerOptions
    from navigate.core.nodes.emission import Emission
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.port import Port
    from navigate.core.nodes.producer import Producer
    from navigate.core.nodes.regulation import Regulation
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._epc import EpcLayout
    from navigate.simulation.bunker._solver import (
        Model,
        Solver,
    )
    from navigate.simulation.bunker._transfer.dual_solution import EnergyRow
    from navigate.util import Timings
    from navigate.util.types_ import DateArray, FloatArray, FloatLike, IntArray

logger = logging.getLogger(__name__)


def _is_admitted(count: FloatLike) -> bool:
    """
    Check whether the count of a vessel type admits it into a block of a bunkering LP.

    A vessel type enters a block only with a positive count there. The test is exact,
    as the fleet writes an exact zero for a vessel type not in service, one whose
    count is negligible against its fleet's total. Expected bunkering needs a
    solution for every vessel type allowed as a newbuild, as its results feed the
    uptake metrics of the vessel; such a type not in service therefore carries a low
    count in the expected scope, so it enters every block of the expected LP, while
    existing bunkering drops it.

    Parameters
    ----------
    count
        Number of vessels of the type at one time-step or over several.

    Returns
    -------
    bool
        True if the count is positive at any of the steps.
    """
    return bool(np.max(count) > 0.0)


def _format_date(date: np.datetime64) -> str:
    """Return a date as ``2031-01-01``."""
    return str(np.datetime_as_string(date, unit="D"))


class BunkerAlgorithm:
    """
    Build, solve and transfer the bunkering LP of one scope at every time-step.

    The LP of a time-step holds a date block per held date (``HeldDates`` in
    navigate.util, ``ARCHITECTURE.md``): the existing scope the step's own date, the
    expected scope dates from the step to the last (``get_held_dates``), each
    weighted by its discount to the step (``_block_weights``).

    Parameters
    ----------
    emissions
        All emissions in the simulation.
    fleets
        All fleets in the simulation.
    fuels
        All fuels in the simulation.
    produced_fuels
        All fuels in the simulation not traded on a liquid market.
    ports
        All ports in the simulation.
    producers
        All producers in the simulation.
    regulations
        All regulations in the simulation.
    options
        Settings of the bunker algorithm.
    backend
        Solver backend the LP models are created on, as ``select_backend()`` resolves
        it.
    scope
        Whether the algorithm bunkers the existing or the expected fleet.
    dates
        Dates of the timeline, which name the LP's rows and columns.
    timeline
        The dates in years from the first, which the blocks' weights are counted in.
    discount_rate
        Rate per year the expected scope discounts its later years at.
    infeasible_lp_file
        File an infeasible model is written to, in LP format; its IIS is written
        beside it with the '.ilp' extension.
    timings
        Timings the build, solve and transfer are booked to.
    """

    def __init__(
        self,
        emissions: dict[str, Emission],
        fleets: dict[str, Fleet],
        fuels: dict[str, Fuel],
        produced_fuels: dict[str, Fuel],
        ports: dict[str, Port],
        producers: dict[str, Producer],
        regulations: dict[str, Regulation],
        options: BunkerOptions,
        backend: SolverBackendID,
        scope: BunkerScopeID,
        dates: DateArray,
        timeline: FloatArray,
        discount_rate: float,
        infeasible_lp_file: Path,
        timings: Timings[TimingID],
    ) -> None:

        # the scope, its settings and the nodes it bunkers -----------------------------

        # miscellaneous
        self.scope: BunkerScopeID = scope
        self.options: BunkerOptions = options
        self.solver: Solver = create_solver(backend, options)
        self.dates: DateArray = dates
        self.timeline: FloatArray = timeline
        self.discount_rate: float = discount_rate
        self.infeasible_lp_file: Path = infeasible_lp_file
        self.timings: Timings[TimingID] = timings

        # global node references
        self.emissions: dict[str, Emission] = emissions
        self.fleets: dict[str, Fleet] = fleets
        self.fuels: dict[str, Fuel] = fuels
        self.produced_fuels: dict[str, Fuel] = produced_fuels
        self.ports: dict[str, Port] = ports
        self.producers: dict[str, Producer] = producers
        self.regulations: dict[str, Regulation] = regulations

        # the LP of the last build -----------------------------------------------------

        # the model, the date of its time-step, the regulations in force then, the
        # dates it holds, their blocks and where each producer's EPC sector sits in it
        self.model: Model
        self.date: str
        self.active_regulations: dict[str, Regulation]
        self.held: HeldDates
        self.blocks: list[DateBlock]
        self.epc_layouts: dict[str, EpcLayout]

    @timed(TimingID.LP_BUILD)
    def build(self, idx: int) -> None:
        """
        Build the LP of a time-step, on a model of its own, a block per held date.

        Its size is logged once it is built.

        Parameters
        ----------
        idx
            Index of the time-step the LP is built for.
        """
        self.model = self.solver.create_model(self.scope.name.lower())
        self.date = _format_date(self.dates[idx])

        self.active_regulations = {}

        for key, value in self.regulations.items():
            if value.active:
                self.active_regulations[key] = value

        self.held = self.get_held_dates(idx)
        self.epc_layouts = lay_out_epc_sectors(self)

        self.blocks = []

        # a block holds the output of the orders of its step and the steps before,
        # so it joins the blocks before it is built
        for block in self._create_blocks(self.held):
            self.blocks.append(block)
            self._build_block(block)

        for previous, block in pairwise(self.blocks):
            add_speed_change_constraints(self, previous, block)
            add_epc_capacity_change_constraints(self, previous, block)

        add_site_capacity_constraints(self)
        set_order_objectives(self)

        size = self.model.size

        logger.info(
            "Built the %s bunkering LP at %s: %d rows, %d columns, %d nonzeros.",
            self.scope.name.lower(),
            self.date,
            size.rows,
            size.columns,
            size.nonzeros,
        )

    @timed(TimingID.LP_BUILD)
    def set_regulation_thresholds(self, blocks: list[DateBlock]) -> None:
        """
        Set the regulation thresholds of blocks to their regulation inputs.

        Only the rows of those blocks are rewritten.

        Parameters
        ----------
        blocks
            Date blocks whose regulation inputs changed since the build.
        """
        for block in blocks:
            self._calculate_regulation_rhs(block)
            set_regulation_threshold_individual_rows(self, block)
            set_regulation_threshold_flexibility_rows(self, block)

    def solve(self) -> None:
        """Solve the LP and check that the solve ended optimal."""
        status = solve_lp(self)
        check_solve_status(self, status)

    @timed(TimingID.LP_TRANSFER)
    def transfer_regulation_solution(self) -> None:
        """
        Transfer what the regulations are adjusted and settled on, after each solve.

        On each vessel type, the cargo-miles on each leg of the work it sailed, of
        which a transport measure takes the vessel's achieved measure; on each
        regulation, the regulated emissions and energy and the remedial units, each
        at the date of its block. The two transfers read nothing of each other's, so
        their order is free.
        """
        for block in self.blocks:
            transfer_cargo_miles(self, block)
            transfer_regulation_solution(self, block)

    @timed(TimingID.LP_TRANSFER)
    def transfer(self) -> None:
        """
        Transfer the rest of the LP solution to the expectations and results.

        What the regulations are settled on is transferred after each solve
        (``transfer_regulation_solution``), and so is not transferred again. The
        energy of the rows without demand is priced after it, by a solve of its own
        over every block.
        """
        reset_spend_energy(self)
        rows_without_demand: dict[str, list[EnergyRow]] = {}

        for block in self.blocks:
            prices = calculate_bunker_prices(self, block)
            solutions = calculate_row_solutions(self, block)

            transfer_bunker(self, block, prices)
            transfer_fuel_market(self, block)
            transfer_spend(self, block)
            transfer_shore_power(self, block)
            transfer_moved_work_shares(self, block)
            transfer_dual_solution(self, block, solutions)
            transfer_overburned_energy(self, block, solutions)
            transfer_orders(self, block)
            transfer_epc_sector(self, block)

            rows_without_demand[block.date] = find_rows_without_demand(self, solutions)

        # last, as its solve leaves the model at another solution
        transfer_energy_prices_without_demand(self, rows_without_demand)

    @timed(TimingID.LP_TRANSFER)
    def transfer_skipped_dates(self) -> None:
        """
        Transfer the solution to the dates the expected scope skipped.

        Each vessel type's rates, prices and shares there lie on the line between the
        held dates that held the type (``_transfer/skipped_dates``). Run once the
        regulations are settled on the solution, after ``transfer``.
        """
        transfer_skipped_dates(self)

    def get_admitted_vessels(self, current_idx: int) -> list[Vessel]:
        """
        Return the vessels that enter at least one block of the LP of a time-step.

        Parameters
        ----------
        current_idx
            Index of the time-step the LP is built for.

        Returns
        -------
        list[Vessel]
            Vessels of every fleet with a positive count at a date the LP holds.
        """
        held = self.get_held_dates(current_idx)
        admitted: list[Vessel] = []

        for vessel, count in self._vessel_counts(held.steps):
            if _is_admitted(count):
                admitted.append(vessel)

        return admitted

    def get_held_dates(self, idx: int) -> HeldDates:
        """
        Return the dates the LP of a time-step holds, with their gaps and periods.

        The existing scope realises the step's own date alone, at its rates of a
        year. The expected scope holds every date from the step to the last, or,
        where the options set the anticipation's annual years and period, the dates
        of its first years and one date per calendar period after them
        (``lay_out_held_dates`` in navigate.util).

        Parameters
        ----------
        idx
            Index of the time-step the LP is built for.

        Returns
        -------
        HeldDates
            The dates held, the time-step's first, with the gap and period of each.
        """
        if self.scope == BunkerScopeID.EXISTING:
            steps = np.array([idx])
            gaps = step_lengths(self.timeline)[steps]
            return HeldDates(steps, gaps, periods=np.ones(1))

        annual_years = self.options.annual_anticipation
        period_years = self.options.anticipation_period

        if annual_years is None or period_years is None:
            steps = np.arange(idx, self.dates.size)
        else:
            steps = lay_out_held_dates(self.dates, idx, annual_years, period_years)

        return calculate_held_dates(self.timeline, steps)

    def _create_blocks(self, held: HeldDates) -> Iterator[DateBlock]:
        """
        Create the empty block of each held date of the LP, with its weights.

        Parameters
        ----------
        held
            The dates the LP holds.

        Yields
        ------
        DateBlock
            The block of each held date, in order.
        """
        period_weights = calculate_period_weights(
            self.timeline, held, self.discount_rate
        )
        gap_weights = calculate_gap_weights(period_weights, held)

        steps = held.steps.tolist()
        inputs = zip(steps, held.gaps, period_weights, gap_weights, strict=True)

        for step, gap, period_weight, gap_weight in inputs:
            date = _format_date(self.dates[step])
            yield DateBlock(step, date, gap, period_weight, gap_weight)

    def _vessel_counts(
        self, steps: int | IntArray
    ) -> Iterator[tuple[Vessel, FloatLike]]:
        """
        Walk every vessel of the fleets with its count in this scope.

        Parameters
        ----------
        steps
            Time-step index, or indices, the counts are read at.

        Yields
        ------
        tuple[Vessel, FloatLike]
            Vessel and the number of vessels of its type at the steps.
        """
        for fleet in self.fleets.values():
            expectation = fleet.expectation

            for vessel in fleet.vessels:
                count = expectation.count[vessel.name, self.scope][steps]
                yield vessel, count

    def _build_block(self, block: DateBlock) -> None:
        """
        Add the rows and columns of a held date to the LP.

        Parameters
        ----------
        block
            Date block the rows and columns are added to, empty.
        """
        for vessel, count in self._vessel_counts(block.idx):
            if _is_admitted(count):
                self._add_vessel(block, vessel, count)

        add_market_variables(self, block)
        set_market_objectives(self, block)
        add_fuel_balance_constraints(self, block)
        add_bunkering_limit_constraints(self, block)
        add_supply_capacity_constraints(self, block)
        add_output_capacity_constraints(self, block)
        add_site_split_constraints(self, block)
        add_feed_limit_constraints(self, block)

        add_epc_variables(self, block)
        set_epc_objectives(self, block)
        add_epc_slot_constraints(self, block)
        add_epc_tier_constraints(self, block)
        add_epc_growth_constraints(self, block)
        add_epc_idle_constraints(self, block)

        self._calculate_regulation_rhs(block)

        add_regulation_variables(self, block)
        set_regulation_objectives(self, block)
        add_regulation_threshold_individual_constraints(self, block)
        add_regulation_threshold_flexibility_constraints(self, block)

    def _calculate_regulation_rhs(self, block: DateBlock) -> None:
        """Calculate the regulation right-hand sides of a block from its inputs."""
        rhs_individual = calculate_regulation_rhs_individual(self, block)
        rhs_flexibility = calculate_regulation_rhs_flexibility(self, block)

        block.regulation_rhs_individual = rhs_individual
        block.regulation_rhs_flexibility = rhs_flexibility

    def _add_vessel(self, block: DateBlock, vessel: Vessel, count: FloatLike) -> None:
        """
        Add a vessel admitted by its count to a block of the LP.

        Parameters
        ----------
        block
            Date block the vessel is added to.
        vessel
            Vessel whose variables, objectives and constraints are added.
        count
            Number of vessels of the type at the block's time-step.
        """
        block.vessels[vessel.name] = vessel
        block.counts[vessel.name] = float(count)

        add_vessel_variables(self, block, vessel)
        set_vessel_objectives(self, block, vessel)

        add_energy_conservation_constraints(self, block, vessel)
        add_pilot_fuel_constraints(self, block, vessel)
        add_shore_power_limit_constraints(self, block, vessel)

        add_mass_conservation_constraints(self, block, vessel)
        add_mass_sufficient_constraints(self, block, vessel)
        add_tank_capacity_constraints(self, block, vessel)

        add_bunkered_equals_spent_constraints(self, block, vessel)

        add_moved_work_within_year_constraints(self, block, vessel)
