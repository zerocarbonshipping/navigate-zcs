# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The model's time stepping: Simulation steps the nodes of a read deck through its dates.

navigate.driver runs it: initialized once, stepped at each date once the date's events
are applied, and finished into the global results; each node holds its own.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from navigate.core import (
    define_fuel_plants,
    define_producer_fuels,
    define_vessel_fuel_maps,
    define_vessels_in_jurisdiction,
    update_imposed_levies,
)
from navigate.core.enum_ import BunkerScopeID, TimingID
from navigate.core.results import GlobalResults, ResultsContext
from navigate.exceptions import DeckError
from navigate.simulation.bunker import BunkerAlgorithm, DateBlock, select_backend
from navigate.simulation.fleet import (
    apply_speed_decisions,
    assign_vessels_to_fleets,
    book_energy,
    calculate_asset_charter,
    calculate_cargo_charter,
    calculate_fleet_evolution_expectation,
    calculate_fleet_expectations,
    calculate_fuel_type_spare,
    calculate_speed_bins,
    calculate_vessel_shore_power_limits,
    calibrate_ship_year_costs,
    check_fuel_options,
    close_trade_gap,
    complete_fleet_results,
    complete_global_fleet_results,
    complete_vessel_results,
    derive_speed_limits,
    derive_speed_ranges,
    determine_fuel_type,
    initialize_existing_fleet,
    perform_fuel_conversions,
    perform_primary_scrapping,
    perform_technology_installation,
    rebuild_energy_demand,
    record_booking_cap_prices,
    record_fleet_results,
    record_last_plans,
    record_speed_decisions,
    record_vessel_results,
    transfer_technology_charter_rate,
    update_energy_demand,
    update_operations,
    update_ship_year_costs,
    verify_power_capacity,
    verify_speed_limits,
    warn_negative_bookings,
)
from navigate.simulation.fuel import (
    calculate_epc_decay,
    calculate_export_expectations,
    calculate_feed_availability,
    calculate_fuel_markets,
    calculate_fuels_on_sale,
    calculate_order_profiles,
    calculate_plant_logistics_expectations,
    calculate_plant_production_expectations,
    calculate_port_expectations,
    commit_orders,
    complete_global_fuel_results,
    complete_plant_results,
    complete_port_results,
    complete_producer_results,
    initialize_existing_producer,
    perform_decommissioning,
    perform_pipeline_delivery,
    record_plant_results,
    record_port_results,
    record_producer_results,
)
from navigate.simulation.policy import (
    calculate_adjusted_regulation_thresholds,
    calculate_flexibility_markets,
    calculate_individual_remedial_expenses,
    calculate_policy_emission_coefficients,
    calculate_policy_expectations,
    calculate_regulation_bunkering_inputs,
    calculate_regulation_compliance,
    calculate_regulation_measures,
    complete_regulation_results,
    record_regulation_results,
)
from navigate.util import Timings, dates_to_years, step_lengths, timed

if TYPE_CHECKING:
    from pathlib import Path

    from navigate.core.enum_ import SolverBackendID
    from navigate.core.node_registry import GeneralNodes, Nodes
    from navigate.core.nodes.fuel import Fuel
    from navigate.simulation.fleet import SpeedLimits, SpeedRange
    from navigate.util.types_ import DateArray, FloatArray

logger = logging.getLogger(__name__)


def check_runnable(nodes: Nodes) -> None:
    """
    Raise where a read deck defines no Fleet or no Fuel to simulate.

    Parameters
    ----------
    nodes
        The node registry of the read deck.
    """
    # a Fleet requires Vessels, a Vessel a Route, a Route Ports; emissions may be absent
    registries = {"Fleets": nodes.fleets, "Fuels": nodes.fuels}
    missing = [label for label, registry in registries.items() if not registry]
    if missing:
        listed = "".join(f"\t- No {label} are defined.\n" for label in missing)
        raise DeckError(f"Unable to run a simulation:\n{listed}")


class Simulation:
    """
    Step the nodes of a read deck through its dates, from initial conditions to results.

    Parameters
    ----------
    nodes
        Nodes of the deck.
    general_nodes
        General nodes of the deck.
    dateline
        Dates of the timeline the simulation looks ahead over, the start date first.
    reported_dates
        Dates the simulation steps through and reports, the dateline to the end date.
    infeasible_lp_file
        File the bunkering LP writes an infeasible model to, its IIS beside it.
    """

    def __init__(
        self,
        nodes: Nodes,
        general_nodes: GeneralNodes,
        dateline: DateArray,
        reported_dates: DateArray,
        infeasible_lp_file: Path,
    ) -> None:
        check_runnable(nodes)

        self.nodes: Nodes = nodes
        self.general_nodes: GeneralNodes = general_nodes
        self._infeasible_lp_file: Path = infeasible_lp_file

        # the dates the simulation looks ahead over, the elapsed time in years since the
        # start date, and the size in years of the time step ending at each date
        self.dateline: DateArray = dateline
        self.timeline: FloatArray = dates_to_years(self.dateline, self.dateline[0])
        self._step_lengths: FloatArray = step_lengths(self.timeline)

        # the time steps the simulation runs and reports, the timeline to the end date
        self._reported_timeline: FloatArray = self.timeline[: reported_dates.size]

        # the index of the current time step, and its size in years
        self._idx: int = 0
        self._time_step: float

        # the speeds each vessel can sail at in the current time step, by its name:
        # the limits of every vessel, and the range of those that manage their speed
        self._speed_limits: dict[str, SpeedLimits]
        self._speed_ranges: dict[str, SpeedRange]

        self._global_results: GlobalResults = GlobalResults()
        self.timings: Timings[TimingID]

        self._bunker_existing: BunkerAlgorithm
        self._bunker_expected: BunkerAlgorithm

        self._produced_fuels: dict[str, Fuel] = {}

        for name, fuel in nodes.fuels.items():
            if not fuel.liquid_market:
                self._produced_fuels[name] = fuel

    def initialize(self) -> None:
        """Set up the node maps, expectations, results and bunker models."""
        logger.info(
            "Initialize model before start of simulation", extra={"heading": True}
        )

        self._define_node_maps()
        self._initialize_expectations()
        self._initialize_results()
        self.timings = Timings(self._global_results.computational_time)
        self._initialize_bunkers()

    def step(self, inputs_changed: bool) -> None:
        """
        Perform the time step of the next reported date, its events applied.

        Parameters
        ----------
        inputs_changed
            Whether the date's events changed the deck's inputs.
        """
        with self.timings.step(self._idx, TimingID.OTHER):
            self._time_step = self._step_lengths[self._idx]
            self._perform_time_step(inputs_changed)

        self._idx += 1

    def finish(self) -> GlobalResults:
        """
        Post-process the completed time steps into the results of the run.

        Returns
        -------
        GlobalResults
            The model-wide results; each node holds its own.
        """
        logger.info(
            "Post-process model after end of simulation", extra={"heading": True}
        )

        # every vessel on its own, as a vessel may be kept without a fleet
        for vessel in self.nodes.vessels.values():
            complete_vessel_results(vessel)

        for fleet in self.nodes.fleets.values():
            complete_fleet_results(fleet)
            self._global_results.add_vessel_aggregate_results(fleet.results)

        for port in self.nodes.ports.values():
            complete_port_results(port.results)
            self._global_results.add_fuel_infrastructure_results(port.results)

        for producer in self.nodes.producers.values():
            complete_producer_results(producer.results)
            self._global_results.add_plant_aggregate_results(producer.results)

        complete_global_fleet_results(self._global_results)
        complete_global_fuel_results(self._global_results)

        for plant in self.nodes.plants.values():
            complete_plant_results(plant.results)

        for regulation in self.nodes.regulations.values():
            complete_regulation_results(regulation.results)

        return self._global_results

    def _define_node_maps(self) -> None:
        """Write the node maps derived from DSL-defined attributes."""
        define_fuel_plants(self.nodes.fuels, self.nodes.plants)
        define_producer_fuels(self.nodes.producers)
        define_vessel_fuel_maps(self.nodes.vessels, self.nodes.fuels)
        define_vessels_in_jurisdiction(self.nodes.levies, self.nodes.vessels)
        define_vessels_in_jurisdiction(self.nodes.regulations, self.nodes.vessels)

    def _initialize_expectations(self) -> None:
        nodes = self.nodes
        length = self.timeline.size

        for fleet in nodes.fleets.values():
            fleet.initialize_expectation(length)

        for fuel in nodes.fuels.values():
            fuel.initialize_expectation(length)

        for levy in nodes.levies.values():
            levy.initialize_expectation(length, nodes.vessels)

        for plant in nodes.plants.values():
            plant.initialize_expectation(
                length, nodes.emissions, nodes.feedstocks, nodes.ports, nodes.processes
            )

        for port in nodes.ports.values():
            port.initialize_expectation(length, nodes.fuels, nodes.emissions)

        for producer in nodes.producers.values():
            producer.initialize_expectation(
                length, nodes.feedstocks, nodes.fuels, nodes.ports, nodes.processes
            )

        for regulation in nodes.regulations.values():
            regulation.initialize_expectation(length, nodes.routes, nodes.vessels)

        for vessel in nodes.vessels.values():
            vessel.initialize_expectation(length, nodes.emissions)

    def _initialize_results(self) -> None:
        nodes = self.nodes

        context = ResultsContext.from_nodes(
            self._reported_timeline,
            nodes.fuels,
            nodes.emissions,
            self.general_nodes.model_definition.emissions_lifetime,
        )

        feedstock_names = list(nodes.feedstocks.keys())
        levy_names = list(nodes.levies.keys())
        process_names = list(nodes.processes.keys())
        regulation_names = list(nodes.regulations.keys())
        vessel_names = list(nodes.vessels.keys())

        self._global_results.initialize(
            context, feedstock_names, process_names, regulation_names, levy_names
        )

        for fleet in nodes.fleets.values():
            fleet.initialize_results(context, regulation_names, levy_names)

        for levy in nodes.levies.values():
            levy.initialize_results(context)

        for plant in nodes.plants.values():
            plant.initialize_results(context)

        for port in nodes.ports.values():
            port.initialize_results(context)

        for producer in nodes.producers.values():
            producer.initialize_results(context, feedstock_names, process_names)

        for regulation in nodes.regulations.values():
            regulation.initialize_results(context, vessel_names)

        for vessel in nodes.vessels.values():
            vessel.initialize_results(context, regulation_names, levy_names)

    def _initialize_bunkers(self) -> None:
        backend = select_backend(self.general_nodes.bunker_options.solver)

        self._bunker_existing = self._create_bunker(BunkerScopeID.EXISTING, backend)
        self._bunker_expected = self._create_bunker(BunkerScopeID.EXPECTED, backend)

    def _create_bunker(
        self, scope: BunkerScopeID, backend: SolverBackendID
    ) -> BunkerAlgorithm:
        return BunkerAlgorithm(
            self.nodes.emissions,
            self.nodes.fleets,
            self.nodes.fuels,
            self._produced_fuels,
            self.nodes.ports,
            self.nodes.producers,
            self.nodes.regulations,
            self.general_nodes.bunker_options,
            backend,
            scope,
            self.dateline,
            self.timeline,
            self.general_nodes.model_definition.discount_rate,
            infeasible_lp_file=self._infeasible_lp_file,
            timings=self.timings,
        )

    def _perform_time_step(self, inputs_changed: bool) -> None:
        is_first_step = self._idx == 0

        self._check_dynamic_consistency()
        self._update_node_maps()

        # temporal calculators get the current time assigned or their value
        # precalculated, so they can be read through .get() without the time
        # being passed to every method
        self._pre_assign_temporal()

        # the operations clip each condition to its technical speed limit, which
        # must leave the vessel a speed above 0 wherever it sails; the limits and
        # speed ranges are derived once for the whole step
        self._verify_speed_limits()
        self._derive_speed_limits()
        self._derive_speed_ranges(is_first_step)
        self._update_vessel_operations()

        # only events change the deck's inputs, so the derived expectations are
        # recalculated at the first step and when a date's events change the inputs,
        # and otherwise hold the values written then
        if is_first_step or inputs_changed:
            self._recalculate_derived_expectations()

        if is_first_step:
            self._initialize_existing_fleet()
            self._initialize_existing_production()

        # the energy demand follows the operations just rewritten before the
        # bunkering and the fleets' decisions read it
        self._update_energy_demand()
        self._calculate_asset_charter()

        if not is_first_step:
            self._perform_evolution()

            # the evolution rewrote the speeds, technology and fleet the energy
            # demand follows, which is rebuilt with the speed bins around the speeds
            # chosen, and the cost of a ship-year follows the technology charge it
            # left
            self._rebuild_energy_demand()
            self._update_ship_year_costs()

        self._prepare_bunkering(self._bunker_existing)
        self._perform_existing_bunkering()

        if not is_first_step:
            self._record_speed_decisions()

        # the fuel this step's existing bunkering left spare is what the next step's
        # fuel conversions may convert to
        self._calculate_fuel_type_spare()
        self._record_results()

    def _check_dynamic_consistency(self) -> None:
        """Raise where a node's time-varying attributes contradict each other."""
        times = self.timeline[self._idx :]
        dates = self.dateline[self._idx :]

        try:
            for node in self.nodes.all_nodes():
                node.check_dynamic_consistency(times, dates)
        except ValueError as error:
            raise DeckError(str(error)) from None

    def _update_node_maps(self) -> None:
        """Rewrite the node maps that events can change."""
        update_imposed_levies(self.nodes.ports, self.nodes.levies)

    def _pre_assign_temporal(self) -> None:
        """Precalculate forecasts and assign time to timetables."""
        time = self.timeline[self._idx]

        for forecast in self.nodes.forecasts.values():
            forecast.precalculate(time)

        for timetable in self.nodes.timetables.values():
            timetable.current_time = time

    def _verify_speed_limits(self) -> None:
        for fleet in self.nodes.fleets.values():
            verify_speed_limits(fleet.vessels)

    def _derive_speed_limits(self) -> None:
        self._speed_limits = derive_speed_limits(self.nodes.fleets)

    def _derive_speed_ranges(self, is_first_step: bool) -> None:
        # the first step starts every vessel at its route's speeds and chooses none,
        # so it reads no speed range
        if is_first_step:
            self._speed_ranges = {}
        else:
            fleets = self.nodes.fleets
            self._speed_ranges = derive_speed_ranges(fleets, self._speed_limits)

    def _update_vessel_operations(self) -> None:
        update_operations(
            self.nodes.fleets, self._speed_limits, self._speed_ranges, self._idx
        )

    def _update_energy_demand(self) -> None:
        update_energy_demand(self.nodes.fleets, self._idx)

    def _recalculate_derived_expectations(self) -> None:
        """
        Recalculate the expectations derived from the deck's inputs alone.

        They are written from this step to the end of the horizon, or as one value
        where nothing they read varies in time. A calculation belongs here only if it
        reads no simulation state and evaluates every calculator that varies in time
        at an explicit time.
        """
        self._calculate_policy_expectations()
        self._calculate_fleet_expectations()
        self._calculate_port_expectations()
        self._calculate_export_expectations()
        self._calculate_fuels_on_sale()

        # the logistics read the lead times and lifetimes the production writes
        self._calculate_plant_production_expectations()
        self._calculate_plant_logistics_expectations()

        # the coefficients read the levies' rates and the policies' GWPs, the vessels'
        # effective LHVs and TTW factors, the ports' fuel and shore-power WTT, and the
        # plants' production and delivery WTT, all written above
        self._calculate_policy_emission_coefficients()

    def _calculate_policy_expectations(self) -> None:
        emissions_lifetime = self.general_nodes.model_definition.emissions_lifetime

        calculate_policy_expectations(
            self.nodes.regulations,
            self.nodes.levies,
            self.nodes.emissions,
            self.nodes.routes,
            self.nodes.vessels,
            emissions_lifetime,
            self.timeline,
            self._idx,
        )

    def _calculate_fleet_expectations(self) -> None:
        calculate_fleet_expectations(self.nodes.vessels, self.nodes.emissions)

    def _calculate_port_expectations(self) -> None:
        calculate_port_expectations(self.nodes.ports, self.timeline, self._idx)

    def _calculate_export_expectations(self) -> None:
        calculate_export_expectations(
            self.nodes.producers, self.nodes.ports, self.timeline, self._idx
        )

    def _calculate_fuels_on_sale(self) -> None:
        calculate_fuels_on_sale(
            self.nodes.ports, self.nodes.producers, self.nodes.fuels, self._idx
        )

    @timed(TimingID.PLANT_PRODUCTION)
    def _calculate_plant_production_expectations(self) -> None:
        """
        Calculate each plant's production expectations from this step on.

        The feed masses are summed over the plant's process tree into every step from
        this one on, so they are cleared before each recalculation.
        """
        for plant in self.nodes.plants.values():
            plant.expectation.reset_feed_conversion(self._idx)
            calculate_plant_production_expectations(
                plant, self.nodes.emissions, self.timeline, self._idx
            )

    def _calculate_plant_logistics_expectations(self) -> None:
        calculate_plant_logistics_expectations(
            self.nodes.plants,
            self.nodes.ports,
            self.nodes.emissions,
            self.timeline,
            self._idx,
        )

    @timed(TimingID.POLICY)
    def _calculate_policy_emission_coefficients(self) -> None:
        calculate_policy_emission_coefficients(
            self.nodes.regulations,
            self.nodes.levies,
            self.nodes.vessels,
            self.timeline,
            self._idx,
        )

    def _initialize_existing_fleet(self) -> None:
        for vessel in self.nodes.vessels.values():
            determine_fuel_type(vessel)
            check_fuel_options(vessel)

        assign_vessels_to_fleets(self.nodes.fleets.values())

        for fleet in self.nodes.fleets.values():
            initialize_existing_fleet(fleet, self.timeline)

    def _initialize_existing_production(self) -> None:
        discount_rate = self.general_nodes.model_definition.discount_rate

        # the first step orders nothing: its feed gaps only flag plants in place using
        # more feed than is available, and its markets hold the plants in place
        for producer in self.nodes.producers.values():
            initialize_existing_producer(producer, self.timeline, discount_rate)
            calculate_feed_availability(
                producer, self.timeline, self._idx, decommissioning_pending=False
            )

        self._calculate_fuel_markets(evolution_pending=False)

    def _calculate_asset_charter(self) -> None:
        """
        Calculate the asset charter of every fleet's vessels.

        Technology costs are excluded: they enter the cargo charter metrics as the
        fleet-average carried technology charge.
        """
        for fleet in self.nodes.fleets.values():
            for vessel in fleet.vessels:
                calculate_asset_charter(vessel, self.timeline, self._idx)

    def _perform_evolution(self) -> None:
        """
        Evolve the fleets and producers by one time step on the expected bunkering.

        The expected bunkering runs over dates from this step to the horizon first,
        choosing the speeds of the speed-managed vessels with their fuel and the
        plants the producers order; the fleets' technology, speeds and composition
        then evolve on the fuel demand and prices it foresees, and the producers
        commit the plants it ordered at the step.
        """
        # the fleets' expectations, the fuel markets and what the producers can order
        # are calculated before the expected bunkering, so that vessels allowed in the
        # current time step have a non-zero count, the markets hold the plants the
        # step's events leave in place, and each order at a date the LP holds has what
        # its plants run and cost
        self._calculate_fleet_evolution_expectations()
        self._calculate_fuel_markets(evolution_pending=True)
        self._calculate_order_expectations()

        # the speed bins lie around the operating point the step starts at
        self._calculate_speed_bins()
        self._update_ship_year_costs()

        self._prepare_bunkering(self._bunker_expected)
        self._perform_expected_bunkering()

        # the plan is taken from the groups the bunkering ran with, before the
        # technology installation and the evolution change them, and the cap price
        # from the windows it ran with, before the existing booking replaces them
        self._record_last_plans()
        self._record_booking_cap_prices()

        # the calibration prices the bins at the technology the bunkering ran with,
        # and the speeds chosen are applied at the technology installed
        self._calibrate_ship_year_costs()
        self._perform_fleet_technology_installation()
        self._apply_speed_decisions()

        # the freight costs determine the uptake of the vessel types in the
        # fleet evolution
        self._calculate_cargo_charter()
        self._perform_fleet_evolution()
        self._perform_producer_evolution()

    def _calculate_fleet_evolution_expectations(self) -> None:
        for fleet in self.nodes.fleets.values():
            calculate_fleet_evolution_expectation(
                fleet, self.timeline, self._idx, scrapping_pending=True
            )

    @timed(TimingID.SPEED_MANAGEMENT)
    def _calculate_speed_bins(self) -> None:
        calculate_speed_bins(
            self.nodes.fleets, self._speed_ranges, self.timeline, self._idx
        )

    @timed(TimingID.SPEED_MANAGEMENT)
    def _update_ship_year_costs(self) -> None:
        update_ship_year_costs(self.nodes.fleets, self._idx)

    def _record_last_plans(self) -> None:
        record_last_plans(self.nodes.fleets, self.timeline, self._idx)

    def _record_booking_cap_prices(self) -> None:
        for vessel in self.nodes.vessels.values():
            record_booking_cap_prices(vessel, self._idx)

    @timed(TimingID.SPEED_MANAGEMENT)
    def _calibrate_ship_year_costs(self) -> None:
        calibrate_ship_year_costs(
            self.nodes.fleets, self._speed_ranges, self.timeline, self._idx
        )

    @timed(TimingID.SPEED_MANAGEMENT)
    def _apply_speed_decisions(self) -> None:
        apply_speed_decisions(self.nodes.fleets, self._speed_limits, self._idx)

    @timed(TimingID.SPEED_MANAGEMENT)
    def _rebuild_energy_demand(self) -> None:
        rebuild_energy_demand(self.nodes.fleets, self._speed_ranges, self._idx)

    @timed(TimingID.SPEED_MANAGEMENT)
    def _record_speed_decisions(self) -> None:
        record_speed_decisions(self.nodes.fleets, self._speed_ranges, self._idx)

    @timed(TimingID.PRODUCER_EVOLUTION)
    def _calculate_fuel_markets(self, *, evolution_pending: bool) -> None:
        """
        Calculate the markets of the fuels from producers.

        With the step's evolution pending, the supply in place is what the plants in
        service and in the pipeline produce once the step's decommissioning has run,
        and the producers can still order plants from this step on: the expected
        bunkering clears these markets and decides the orders, within the feed gaps,
        which are recalculated first, in the same state. Once the evolution has run,
        the supply holds the plants just committed: the existing bunkering clears
        these markets.
        """
        if evolution_pending:
            for producer in self.nodes.producers.values():
                calculate_feed_availability(
                    producer, self.timeline, self._idx, decommissioning_pending=True
                )

        calculate_fuel_markets(
            self._produced_fuels,
            self.nodes.producers,
            self.nodes.ports,
            self.nodes.emissions,
            self.timeline,
            self._idx,
            evolution_pending=evolution_pending,
        )

    @timed(TimingID.PRODUCER_EVOLUTION)
    def _calculate_order_expectations(self) -> None:
        """
        Calculate the plants the producers can order in the expected bunkering.

        What the plants ordered at each date it holds run and cost, and the decay of
        the EPC sectors that build them, follow from the gap the date stands for.
        """
        held = self._bunker_expected.get_held_dates(self._idx)

        for producer in self.nodes.producers.values():
            calculate_order_profiles(producer, self.timeline, held)
            calculate_epc_decay(producer, held)

    def _prepare_bunkering(self, bunker: BunkerAlgorithm) -> None:
        """
        Calculate the inputs of a bunkering run and verify the vessels it admits.

        The energy each vessel type books, the shore-power potentials and cargo miles
        are rewritten during the step, and the threshold adjustment of a bunkering LP
        rewrites the regulation inputs of its years, so they are recalculated before
        each run. The fuel markets the run clears are not: they change only where the
        producers do. The LP takes energy demands as given, so the demands must fit
        the installed converter power for it to be feasible.
        """
        self._book_energy(bunker)
        self._calculate_vessel_shore_power_limits()
        self._calculate_regulation_measures()
        self._calculate_regulation_bunkering_inputs()

        self._verify_power_capacity(bunker)

    def _book_energy(self, bunker: BunkerAlgorithm) -> None:
        # the booking lays out its operations over a contiguous range of steps, so the
        # expected scope books every date to the horizon, held by its LP or not
        is_existing = bunker.scope == BunkerScopeID.EXISTING
        stop = self._idx + 1 if is_existing else self.timeline.size

        book_energy(self.nodes.fleets, self._speed_limits, range(self._idx, stop))

    def _calculate_vessel_shore_power_limits(self) -> None:
        calculate_vessel_shore_power_limits(self.nodes.fleets, self._idx)

    @timed(TimingID.POLICY)
    def _calculate_regulation_measures(self) -> None:
        calculate_regulation_measures(
            self.nodes.regulations, self.nodes.vessels, self._idx
        )

    @timed(TimingID.POLICY)
    def _calculate_regulation_bunkering_inputs(self) -> None:
        calculate_regulation_bunkering_inputs(
            self.nodes.regulations, self.nodes.vessels, self._idx
        )

    def _verify_power_capacity(self, bunker: BunkerAlgorithm) -> None:
        vessels = bunker.get_admitted_vessels(self._idx)
        verify_power_capacity(vessels, self._idx)

    def _perform_expected_bunkering(self) -> None:
        """Run the expected bunkering from this step on, carried to dates it skips."""
        bunker = self._bunker_expected

        for vessel in self.nodes.vessels.values():
            vessel.expectation.reset_expected_bunkering()

        self._perform_bunkering(bunker)
        self._settle_regulations(bunker)

        # the fleet reads every date from the step, so the dates the LP skipped take
        # the line between the held dates, the expenses settled there included
        bunker.transfer_skipped_dates()

    def _perform_bunkering(self, bunker: BunkerAlgorithm) -> None:
        """
        Build, solve and transfer the bunkering LP of this step, over all its blocks.

        The LP is solved again where the threshold adjustment rewrote the regulation
        inputs of any of its blocks after the first solve.
        """
        bunker.build(self._idx)
        bunker.solve()
        bunker.transfer_regulation_solution()

        adjusted = self._adjust_regulation_thresholds(bunker.blocks)

        if adjusted:
            bunker.set_regulation_thresholds(adjusted)
            bunker.solve()
            bunker.transfer_regulation_solution()

        bunker.transfer()

        # read at the bookings and bins the LP solved with, before the next booking or
        # rebuild of the bins replaces them
        self._warn_negative_bookings(bunker)

    def _warn_negative_bookings(self, bunker: BunkerAlgorithm) -> None:
        dates = {block.idx: block.date for block in bunker.blocks}
        warn_negative_bookings(self.nodes.fleets, dates, bunker.scope, bunker.date)

    @timed(TimingID.POLICY)
    def _adjust_regulation_thresholds(self, blocks: list[DateBlock]) -> list[DateBlock]:
        """Adjust each block's thresholds to its solution; return those adjusted."""
        adjusted: list[DateBlock] = []

        for block in blocks:
            is_adjusted = calculate_adjusted_regulation_thresholds(
                self.nodes.regulations, self.nodes.vessels, block.counts, block.idx
            )

            if is_adjusted:
                adjusted.append(block)

        return adjusted

    @timed(TimingID.POLICY)
    def _settle_regulations(self, bunker: BunkerAlgorithm) -> None:
        """
        Settle the regulations on each block of the bunkering LP just solved.

        The existing scope settles compliance first; both scopes settle the
        individual remedial expenses and the flexibility markets.
        """
        regulations = self.nodes.regulations
        vessels = self.nodes.vessels
        tolerance = self.general_nodes.bunker_options.solution_tolerance
        scope = bunker.scope

        for block in bunker.blocks:
            counts = block.counts
            idx = block.idx

            if scope == BunkerScopeID.EXISTING:
                calculate_regulation_compliance(regulations, vessels, counts, idx)

            calculate_individual_remedial_expenses(
                regulations, vessels, counts, scope, idx
            )
            calculate_flexibility_markets(
                regulations, vessels, counts, tolerance, scope, idx
            )

    @timed(TimingID.TECHNOLOGY_INSTALLATION)
    def _perform_fleet_technology_installation(self) -> None:
        for fleet in self.nodes.fleets.values():
            perform_technology_installation(
                fleet, self._speed_limits, self.timeline, self._time_step, self._idx
            )

    def _calculate_cargo_charter(self) -> None:
        for fleet in self.nodes.fleets.values():
            for vessel in fleet.vessels:
                calculate_cargo_charter(vessel, self.timeline, self._idx)

    @timed(TimingID.FLEET_EVOLUTION)
    def _perform_fleet_evolution(self) -> None:
        """
        Evolve each fleet by one time step and recalculate its evolution expectation.

        Each fleet scraps its oldest vessels, converts vessels to other fuels and
        closes the gap between its trade and the capacity left. The carried technology
        charge of the resulting fleet is then refreshed.
        """
        time = self.timeline[self._idx]

        for fleet in self.nodes.fleets.values():
            perform_primary_scrapping(fleet, time, self._time_step, self._idx)
            perform_fuel_conversions(fleet, self.timeline, self._time_step, self._idx)
            close_trade_gap(fleet, time, self._time_step, self._idx)

            # refresh the fleet-average carried technology charge after evolution, so
            # it reflects this time step's scrapping, conversions and newbuilds (the
            # pre-evolution transfer already served the cargo charter)
            transfer_technology_charter_rate(fleet, self._idx)

            calculate_fleet_evolution_expectation(
                fleet, self.timeline, self._idx, scrapping_pending=False
            )

    @timed(TimingID.PRODUCER_EVOLUTION)
    def _perform_producer_evolution(self) -> None:
        """
        Progress each producer in time and commit the plants it ordered.

        Each producer commits to its pipeline the plants the expected bunkering
        ordered at the step, takes delivery from its pipeline, then decommissions the
        plants past their lifetime. Plants delivered at the step, those just ordered
        among them, are thus in service at once and retired with the rest, as the
        expected bunkering ran them. The fuel markets then follow the plants just
        committed.
        """
        idx = self._idx
        time = self.timeline[idx]
        tolerance = self.general_nodes.bunker_options.solution_tolerance

        for producer in self.nodes.producers.values():
            commit_orders(producer, self.timeline, self._time_step, idx, tolerance)
            perform_pipeline_delivery(producer, time)
            perform_decommissioning(producer, time)

        self._calculate_fuel_markets(evolution_pending=False)

    def _perform_existing_bunkering(self) -> None:
        """Run the existing bunkering of this step and settle its regulations."""
        bunker = self._bunker_existing

        self._perform_bunkering(bunker)
        self._settle_regulations(bunker)

    def _calculate_fuel_type_spare(self) -> None:
        calculate_fuel_type_spare(self.nodes.fleets, self.nodes.fuels, self._idx)

    def _record_results(self) -> None:
        for fleet in self.nodes.fleets.values():
            record_fleet_results(fleet, self.timeline, self._idx)

        for plant in self.nodes.plants.values():
            record_plant_results(plant, self._idx)

        for port in self.nodes.ports.values():
            record_port_results(port, self._idx)

        for producer in self.nodes.producers.values():
            record_producer_results(producer, self.timeline, self._idx)

        for regulation in self.nodes.regulations.values():
            record_regulation_results(regulation, self._idx)

        for vessel in self.nodes.vessels.values():
            record_vessel_results(vessel, self._idx)
