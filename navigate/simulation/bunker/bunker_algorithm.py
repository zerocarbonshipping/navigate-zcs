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
from navigate.simulation.bunker._cleanup import (
    remove_redundant_feed_gaps,
    remove_redundant_fuels_from_ports,
    remove_redundant_moved_work,
    remove_redundant_regulations,
    remove_redundant_shore_power,
    remove_redundant_vessel,
)
from navigate.simulation.bunker._constraints.bunker_below_peak import (
    update_bunker_below_peak_constraints,
)
from navigate.simulation.bunker._constraints.bunkered_equals_spent import (
    update_bunkered_equals_spent_constraints,
)
from navigate.simulation.bunker._constraints.bunkering_limit import (
    update_bunkering_limit_constraints,
)
from navigate.simulation.bunker._constraints.energy_conservation import (
    update_energy_conservation_constraints,
)
from navigate.simulation.bunker._constraints.entry_offer import (
    update_entry_offer_constraints,
)
from navigate.simulation.bunker._constraints.fuel_balance import (
    update_fuel_balance_constraints,
)
from navigate.simulation.bunker._constraints.mass_conservation import (
    update_mass_conservation_constraints,
)
from navigate.simulation.bunker._constraints.mass_sufficient import (
    update_mass_sufficient_constraints,
)
from navigate.simulation.bunker._constraints.moved_work_within_year import (
    update_moved_work_within_year_constraints,
)
from navigate.simulation.bunker._constraints.pilot_fuel import (
    update_pilot_fuel_constraints,
)
from navigate.simulation.bunker._constraints.regulation_threshold_flexibility import (
    update_regulation_rhs_flexibility,
    update_regulation_threshold_flexibility_constraints,
)
from navigate.simulation.bunker._constraints.regulation_threshold_individual import (
    update_regulation_rhs_individual,
    update_regulation_threshold_individual_constraints,
)
from navigate.simulation.bunker._constraints.shore_power_limit import (
    update_shore_power_limit_constraints,
)
from navigate.simulation.bunker._constraints.supply_capacity import (
    update_supply_capacity_constraints,
)
from navigate.simulation.bunker._constraints.tank_capacity import (
    update_tank_capacity_constraints,
)
from navigate.simulation.bunker._costs import calculate_bunker_prices
from navigate.simulation.bunker._indices import get_scope_steps
from navigate.simulation.bunker._objectives import (
    update_market_objectives,
    update_regulation_objectives,
    update_vessel_objectives,
)
from navigate.simulation.bunker._optimize import optimize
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
    update_market_variables,
    update_regulation_variables,
    update_vessel_variables,
)
from navigate.simulation.bunker.solver_backend import create_model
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
    from navigate.simulation.bunker._solver import Constraint, Model, Terms, Variable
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
        Solver backend the LP model is created on, as ``select_backend()`` resolves it.
    scope
        Whether the algorithm bunkers the existing or the expected fleet.
    dateline
        Date of each time step, by which a log line names one.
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
        dateline: DateArray,
        infeasible_lp_file: Path,
        timings: Timings[TimingID],
    ) -> None:

        # global attributes not linked to a specific vessel ----------------------------

        # miscellaneous
        self.scope: BunkerScopeID = scope
        self.dateline: DateArray = dateline
        self.options: BunkerOptions = options
        self.infeasible_lp_file: Path = infeasible_lp_file
        self.timings: Timings[TimingID] = timings

        # time
        self.idx: int

        # global node references
        self.emissions: dict[str, Emission] = emissions
        self.fleets: dict[str, Fleet] = fleets
        self.fuels: dict[str, Fuel] = fuels
        self.produced_fuels: dict[str, Fuel] = produced_fuels
        self.ports: dict[str, Port] = ports
        self.producers: dict[str, Producer] = producers
        self.regulations: dict[str, Regulation] = regulations

        # auxiliary
        self.vessels: dict[str, Vessel] = {}
        self.counts: dict[str, float] = {}

        # dynamic properties updated at every time-step --------------------------------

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

        # primary model attributes -----------------------------------------------------

        self.model: Model = create_model(scope.name.lower(), backend, options)

        # vessel variables
        self.bunker: dict[tuple[str, int, str], Variable] = {}
        self.bunker_peak: dict[tuple[str, str], Variable] = {}
        self.spend_sea: dict[tuple[str, str, str, int, int], Variable] = {}
        self.spend_port: dict[tuple[str, str, str, int], Variable] = {}
        self.mass_tank: dict[tuple[str, int, str], Variable] = {}
        self.shore_power: dict[tuple[str, int], Variable] = {}
        self.moved_work: dict[tuple[str, int], Variable] = {}

        # every row a moved-work variable has had a coefficient set in, so that a
        # coefficient that falls to zero is written and one never set is not
        self.moved_work_rows: dict[Variable, set[Constraint]] = {}

        # fuel-market variables: the supply of each tier of a fuel, and the fuel taken
        # from the entry offer of a producer's plant type
        self.supply: dict[tuple[str, int], Variable] = {}
        self.entry: dict[tuple[str, str], Variable] = {}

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
        self.bunker_below_peak: dict[tuple[str, int, str], Constraint] = {}
        self.moved_work_within_year: dict[str, Constraint] = {}

        # fuel-market constraints
        self.fuel_balance: dict[str, Constraint] = {}
        self.bunkering_limit: dict[tuple[str, str], Constraint] = {}
        self.supply_capacity: dict[tuple[str, int], Constraint] = {}
        self.entry_capacity: dict[tuple[str, str], Constraint] = {}
        self.entry_development: dict[str, Constraint] = {}
        self.entry_feed_gap: dict[tuple[str, str], Constraint] = {}

        # regulation constraints
        self.regulation_threshold_individual: dict[tuple[str, str], Constraint] = {}
        self.regulation_threshold_flexibility: dict[str, Constraint] = {}
        self.pooled_term_definition: dict[tuple[str, str], Constraint] = {}

    @timed(TimingID.LP_BUILD)
    def build(self, idx: int) -> None:
        """
        Build the LP model for a time-step.

        The first call adds every variable and constraint; later calls update them and
        add or remove those whose vessels, fuels, shore power, limits or regulations
        came or went.

        Parameters
        ----------
        idx
            Index of the time-step the LP is built for.
        """
        self.idx = idx

        self._reset_dynamic_properties()
        remove_redundant_fuels_from_ports(self)
        remove_redundant_shore_power(self)
        remove_redundant_moved_work(self)
        remove_redundant_feed_gaps(self)

        for vessel, count in self._vessel_counts(self.idx):
            self._update_vessel(vessel, count)

        update_market_variables(self)
        update_market_objectives(self)
        update_fuel_balance_constraints(self)
        update_bunkering_limit_constraints(self)
        update_supply_capacity_constraints(self)
        update_entry_offer_constraints(self)

        update_regulation_rhs_individual(self)
        update_regulation_rhs_flexibility(self)
        remove_redundant_regulations(self)

        update_regulation_variables(self)
        update_regulation_objectives(self)
        update_regulation_threshold_individual_constraints(self)
        update_regulation_threshold_flexibility_constraints(self)

    @timed(TimingID.LP_BUILD)
    def update_regulation_constraints(self) -> None:
        """Update the regulation constraints to the regulation inputs of the step."""
        update_regulation_rhs_individual(self)
        update_regulation_rhs_flexibility(self)
        update_regulation_threshold_individual_constraints(self)
        update_regulation_threshold_flexibility_constraints(self)

    def solve(self) -> None:
        """Solve the LP and check that the solve ended optimal."""
        optimize(self)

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
        dual solution comes last: it solves the LP again to price the energy of the
        rows without demand, which leaves the model at that solve's solution.
        """
        prices = calculate_bunker_prices(self)

        transfer_bunker(self, prices)
        transfer_fuel_market(self)
        transfer_spend(self)
        transfer_shore_power(self)
        transfer_moved_work_shares(self)
        transfer_dual_solution(self)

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

    def _reset_dynamic_properties(self) -> None:
        """Reset the containers recalculated at every time-step, so none goes stale."""
        self.regulation_rhs_individual = {}
        self.regulation_rhs_flexibility = {}
        self.regulation_emission_terms = {}
        self.regulation_energy_terms = {}
        self.moved_work_energy_terms = {}

        self.active_regulations = {}

        for key, value in self.regulations.items():
            if value.active:
                self.active_regulations[key] = value

    def _update_vessel(self, vessel: Vessel, count: FloatLike) -> None:
        """
        Update a vessel in the LP if its count admits it, or else drop it.

        A zero count, which only existing bunkering gives, drops a vessel that was in
        the model at an earlier time-step.

        Parameters
        ----------
        vessel
            Vessel whose variables, objectives and constraints are updated.
        count
            Number of vessels of the type at the time-step being built.
        """
        v = vessel.name

        if _is_admitted(count):
            self.vessels[v] = vessel
            self.counts[v] = float(count)

            update_vessel_variables(self, vessel)
            update_vessel_objectives(self, vessel)
            self._update_vessel_constraints(vessel)

        elif v in self.vessels:
            remove_redundant_vessel(self, v)

    def _update_vessel_constraints(self, vessel: Vessel) -> None:
        """
        Update all constraints of a vessel.

        Parameters
        ----------
        vessel
            Vessel whose constraints are updated.
        """
        update_energy_conservation_constraints(self, vessel)
        update_pilot_fuel_constraints(self, vessel)
        update_shore_power_limit_constraints(self, vessel)

        update_mass_conservation_constraints(self, vessel)
        update_mass_sufficient_constraints(self, vessel)
        update_tank_capacity_constraints(self, vessel)

        update_bunkered_equals_spent_constraints(self, vessel)
        update_bunker_below_peak_constraints(self, vessel)

        update_moved_work_within_year_constraints(self, vessel)
