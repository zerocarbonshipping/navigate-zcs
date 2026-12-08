# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Bunkering LP of one scope, built, solved and transferred at every time-step.

``Simulation`` runs one instance for existing and one for expected bunkering;
the other modules of the package build, solve and transfer through it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import BunkerScopeID, TimingID
from navigate.simulation.bunker._constraints.bunkered_equals_spent import (
    add_bunkered_equals_spent_constraints,
)
from navigate.simulation.bunker._constraints.bunkering_limit import (
    add_bunkering_limit_constraints,
)
from navigate.simulation.bunker._constraints.energy_conservation import (
    add_energy_conservation_constraints,
)
from navigate.simulation.bunker._constraints.entry_offer import (
    add_entry_offer_constraints,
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
from navigate.simulation.bunker._constraints.pilot_fuel import (
    add_pilot_fuel_constraints,
)
from navigate.simulation.bunker._constraints.regulation_threshold_flexibility import (
    add_regulation_threshold_flexibility_constraints,
    set_regulation_threshold_flexibility_rows,
    update_regulation_rhs_flexibility,
)
from navigate.simulation.bunker._constraints.regulation_threshold_individual import (
    add_regulation_threshold_individual_constraints,
    set_regulation_threshold_individual_rows,
    update_regulation_rhs_individual,
)
from navigate.simulation.bunker._constraints.shore_power_limit import (
    add_shore_power_limit_constraints,
)
from navigate.simulation.bunker._constraints.supply_capacity import (
    add_supply_capacity_constraints,
)
from navigate.simulation.bunker._constraints.tank_capacity import (
    add_tank_capacity_constraints,
)
from navigate.simulation.bunker._costs import calculate_bunker_prices
from navigate.simulation.bunker._energy_without_demand import (
    update_energy_prices_without_demand,
)
from navigate.simulation.bunker._indices import get_scope_steps
from navigate.simulation.bunker._objectives import (
    set_market_objectives,
    set_regulation_objectives,
    set_vessel_objectives,
)
from navigate.simulation.bunker._optimize import check_solve_status, solve_lp
from navigate.simulation.bunker._transfer.bunker import transfer_bunker
from navigate.simulation.bunker._transfer.cargo_miles import transfer_cargo_miles
from navigate.simulation.bunker._transfer.dual_solution import transfer_dual_solution
from navigate.simulation.bunker._transfer.fuel_market import transfer_fuel_market
from navigate.simulation.bunker._transfer.moved_work_shares import (
    transfer_moved_work_shares,
)
from navigate.simulation.bunker._transfer.regulation_solution import (
    transfer_regulation_solution,
)
from navigate.simulation.bunker._transfer.shore_power import transfer_shore_power
from navigate.simulation.bunker._transfer.spend import transfer_spend
from navigate.simulation.bunker._variables import (
    add_market_variables,
    add_regulation_variables,
    add_vessel_variables,
)
from navigate.simulation.bunker.solver_backend import create_solver
from navigate.util import timed

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from navigate.core.enum_ import EnergyDemandID, SolverBackendID
    from navigate.core.general_nodes.bunker_options import BunkerOptions
    from navigate.core.nodes.emission import Emission
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.port import Port
    from navigate.core.nodes.producer import Producer
    from navigate.core.nodes.regulation import Regulation
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._indices import ScopeSteps
    from navigate.simulation.bunker._solver import (
        Constraint,
        Model,
        Solver,
        Terms,
        Variable,
    )
    from navigate.util import Timings
    from navigate.util.types_ import DateArray, FloatLike


def _is_admitted(count: FloatLike) -> bool:
    """
    Check whether the count of a vessel type admits it into a bunkering LP.

    A vessel type enters the LP of its step only with a positive count. The test is
    exact, as the fleet writes an exact zero for a vessel type not in service, one
    whose count is negligible against its fleet's total. Expected bunkering needs a
    solution for every vessel type allowed as a newbuild, as its results feed the
    uptake metrics of the vessel; such a type not in service therefore carries a low
    count in the expected scope, so it enters the expected LPs, while existing
    bunkering drops it.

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


class BunkerAlgorithm:
    """
    Build, solve and transfer the bunkering LP of one scope at every time-step.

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
        infeasible_lp_file: Path,
        timings: Timings[TimingID],
    ) -> None:

        # global attributes not linked to a specific vessel ----------------------------

        # miscellaneous
        self.scope: BunkerScopeID = scope
        self.options: BunkerOptions = options
        self.solver: Solver = create_solver(backend, options)
        self.dates: DateArray = dates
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

        # the model, and the time-step it is built for, by its index and its date
        self.model: Model
        self.idx: int
        self.date: str

        # auxiliary
        self.vessels: dict[str, Vessel]
        self.counts: dict[str, float]

        # policies
        self.active_regulations: dict[str, Regulation]
        self.regulation_rhs_individual: dict[tuple[str, str], float]
        self.regulation_rhs_flexibility: dict[str, float]

        # regulation emission and energy terms per (regulation, vessel), for the
        # regulation solution
        self.regulation_emission_terms: dict[tuple[str, str], Terms]
        self.regulation_energy_terms: dict[tuple[str, str], Terms]

        # the moved-work terms of each energy-conservation row of a vessel type that
        # can move work, for the energy the row delivered
        self.moved_work_energy_terms: dict[Constraint, Terms]

        # vessel variables
        self.bunker: dict[tuple[str, int, str], Variable]
        self.spend_sea: dict[tuple[str, str, str, int, int], Variable]
        self.spend_port: dict[tuple[str, str, str, int], Variable]
        self.mass_tank: dict[tuple[str, int, str], Variable]
        self.shore_power: dict[tuple[str, int], Variable]
        self.moved_work: dict[tuple[str, int], Variable]

        # fuel-market variables: the supply of each tier of a fuel, and the fuel taken
        # from the entry offer of a producer's plant type
        self.supply: dict[tuple[str, int], Variable]
        self.entry: dict[tuple[str, str], Variable]

        # regulation variables
        self.remedial_factor_individual: dict[tuple[str, str], Variable]
        self.remedial_factor_flexibility: dict[str, Variable]
        self.pooled_term: dict[tuple[str, str], Variable]

        # vessel constraints
        self.energy_conservation_sea: dict[
            tuple[str, int, int, EnergyDemandID], Constraint
        ]
        self.energy_conservation_port: dict[tuple[str, int, EnergyDemandID], Constraint]
        self.pilot_fuel_sea: dict[tuple[str, str, int, int], Constraint]
        self.pilot_fuel_port: dict[tuple[str, str, int], Constraint]
        self.shore_power_limit: dict[tuple[str, int], Constraint]
        self.mass_conservation: dict[tuple[str, int, str], Constraint]
        self.mass_sufficient: dict[tuple[str, int, str], Constraint]
        self.tank_capacity: dict[tuple[str, int, str], Constraint]
        self.bunkered_equals_spent: dict[tuple[str, str], Constraint]
        self.moved_work_within_year: dict[str, Constraint]

        # fuel-market constraints
        self.fuel_balance: dict[str, Constraint]
        self.bunkering_limit: dict[tuple[str, str], Constraint]
        self.supply_capacity: dict[tuple[str, int], Constraint]
        self.entry_capacity: dict[tuple[str, str], Constraint]
        self.entry_development: dict[str, Constraint]
        self.entry_feed_gap: dict[tuple[str, str], Constraint]

        # regulation constraints
        self.regulation_threshold_individual: dict[tuple[str, str], Constraint]
        self.regulation_threshold_flexibility: dict[str, Constraint]
        self.pooled_term_definition: dict[tuple[str, str], Constraint]

    @timed(TimingID.LP_BUILD)
    def build(self, idx: int) -> None:
        """
        Build the LP model for a time-step, on a model of its own.

        Parameters
        ----------
        idx
            Index of the time-step the LP is built for.
        """
        self.model = self.solver.create_model(self.scope.name.lower())
        self.idx = idx
        self.date = str(np.datetime_as_string(self.dates[idx], unit="D"))

        self._clear_records()

        for vessel, count in self._vessel_counts(self.idx):
            if _is_admitted(count):
                self._add_vessel(vessel, count)

        add_market_variables(self)
        set_market_objectives(self)
        add_fuel_balance_constraints(self)
        add_bunkering_limit_constraints(self)
        add_supply_capacity_constraints(self)
        add_entry_offer_constraints(self)

        update_regulation_rhs_individual(self)
        update_regulation_rhs_flexibility(self)

        add_regulation_variables(self)
        set_regulation_objectives(self)
        add_regulation_threshold_individual_constraints(self)
        add_regulation_threshold_flexibility_constraints(self)

    @timed(TimingID.LP_BUILD)
    def update_regulation_constraints(self) -> None:
        """Update the regulation constraints to the regulation inputs of the step."""
        update_regulation_rhs_individual(self)
        update_regulation_rhs_flexibility(self)
        set_regulation_threshold_individual_rows(self)
        set_regulation_threshold_flexibility_rows(self)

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
        regulation, the regulated emissions and energy and the remedial units. The
        two transfers read nothing of each other's, so their order is free.
        """
        transfer_cargo_miles(self)
        transfer_regulation_solution(self)

    @timed(TimingID.LP_TRANSFER)
    def transfer(self) -> None:
        """
        Transfer the rest of the LP solution to the expectations and results.

        What the regulations are settled on is transferred after each solve
        (``transfer_regulation_solution``), and so is not transferred again. The
        energy of the rows without demand is priced after it, by a solve of its own.
        """
        prices = calculate_bunker_prices(self)

        transfer_bunker(self, prices)
        transfer_fuel_market(self)
        transfer_spend(self)
        transfer_shore_power(self)
        transfer_moved_work_shares(self)
        transfer_dual_solution(self)

        # last, as its solve leaves the model at another solution
        update_energy_prices_without_demand(self)

    def get_admitted_vessels(self, current_idx: int) -> list[Vessel]:
        """
        Return the vessels that enter at least one LP built from a time-step.

        Existing bunkering builds one LP, at the time-step itself; expected bunkering
        builds one for every step of the remaining horizon.

        Parameters
        ----------
        current_idx
            Time-step index at which current or forward bunkering is initiated.

        Returns
        -------
        list[Vessel]
            Vessels of every fleet with a positive count in a built LP.
        """
        steps = get_scope_steps(current_idx, self.scope)
        admitted: list[Vessel] = []

        for vessel, count in self._vessel_counts(steps):
            if _is_admitted(count):
                admitted.append(vessel)

        return admitted

    def _vessel_counts(self, steps: ScopeSteps) -> Iterator[tuple[Vessel, FloatLike]]:
        """
        Walk every vessel of the fleets with its count in this scope.

        Parameters
        ----------
        steps
            Time-step index, or slice of indices, the counts are read at.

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

    def _clear_records(self) -> None:
        """Start the records of the LP's inputs, rows and columns empty, for a build."""
        self.vessels = {}
        self.counts = {}

        self.active_regulations = {}

        for key, value in self.regulations.items():
            if value.active:
                self.active_regulations[key] = value

        self.regulation_rhs_individual = {}
        self.regulation_rhs_flexibility = {}
        self.regulation_emission_terms = {}
        self.regulation_energy_terms = {}
        self.moved_work_energy_terms = {}

        self.bunker = {}
        self.spend_sea = {}
        self.spend_port = {}
        self.mass_tank = {}
        self.shore_power = {}
        self.moved_work = {}
        self.supply = {}
        self.entry = {}
        self.remedial_factor_individual = {}
        self.remedial_factor_flexibility = {}
        self.pooled_term = {}

        self.energy_conservation_sea = {}
        self.energy_conservation_port = {}
        self.pilot_fuel_sea = {}
        self.pilot_fuel_port = {}
        self.shore_power_limit = {}
        self.mass_conservation = {}
        self.mass_sufficient = {}
        self.tank_capacity = {}
        self.bunkered_equals_spent = {}
        self.moved_work_within_year = {}
        self.fuel_balance = {}
        self.bunkering_limit = {}
        self.supply_capacity = {}
        self.entry_capacity = {}
        self.entry_development = {}
        self.entry_feed_gap = {}
        self.regulation_threshold_individual = {}
        self.regulation_threshold_flexibility = {}
        self.pooled_term_definition = {}

    def _add_vessel(self, vessel: Vessel, count: FloatLike) -> None:
        """
        Add a vessel admitted by its count to the LP.

        Parameters
        ----------
        vessel
            Vessel whose variables, objectives and constraints are added.
        count
            Number of vessels of the type at the time-step being built.
        """
        self.vessels[vessel.name] = vessel
        self.counts[vessel.name] = float(count)

        add_vessel_variables(self, vessel)
        set_vessel_objectives(self, vessel)

        add_energy_conservation_constraints(self, vessel)
        add_pilot_fuel_constraints(self, vessel)
        add_shore_power_limit_constraints(self, vessel)

        add_mass_conservation_constraints(self, vessel)
        add_mass_sufficient_constraints(self, vessel)
        add_tank_capacity_constraints(self, vessel)

        add_bunkered_equals_spent_constraints(self, vessel)

        add_moved_work_within_year_constraints(self, vessel)
