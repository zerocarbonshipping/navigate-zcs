# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Attribute coverage: one deck that touches the whole registered DSL surface.

The static checks hold the deck to the deck_attribute and deck_command marks
on the node classes, and to the ID values a deck can write: an attribute, command or ID
value added to the model without a use in the deck would otherwise ship without
ever being parsed or executed by a test. The deck exercises both DEFINE and
EVENTS, so every SECTION_BOTH attribute and command is set at startup and updated
at runtime, and one run takes it through the full simulation pipeline. Its run
writes every result the results file page documents, so a result no run produces
shows here, and readers of the file, Lantern among them, test on one run that has
them all. Nothing asserts the values; it answers "does every input still run, and
every output still come out".
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from helpers.deck_surface import (
    GENERAL_NODE_ATTRIBUTE_SECTIONS,
    NODE_ATTRIBUTE_SECTIONS,
    NODE_COMMAND_SECTIONS,
)
from helpers.reference_manual import results_tables
from helpers.simulation import check_invariants, run_simulation
from navigate.core import enum_
from navigate.core.dsl import SECTION_BOTH
from navigate.core.enum_ import (
    PORT_ENERGY_DEMANDS,
    EnergyDemandID,
    FuelTypeID,
    NodeTypeID,
)
from navigate.core.node_registry import GENERAL_NODE_CLASS, NODE_CLASS
from navigate.output import write_results
from navigate.parser._syntax import (
    Assignment,
    Command,
    GeneralNodeDeclaration,
    IncludeDirective,
    NodeDeclaration,
    parse_deck_content,
    parse_include_content,
)
from navigate.util import attribute_to_setter

DECK_DIR = Path(__file__).resolve().parent / "simulations" / "attribute_coverage"

ATTRIBUTES = NODE_ATTRIBUTE_SECTIONS | GENERAL_NODE_ATTRIBUTE_SECTIONS

# the commands whose leading arguments take an ID, with the members each
# accepts; the value argument that follows them is not listed
ENUM_COMMAND_ARGUMENTS: dict[str, tuple[type[Enum] | tuple[Enum, ...], ...]] = {
    "set_slip": (FuelTypeID,),
    "set_ttw": (FuelTypeID,),
    "set_operational_saving_sea": (EnergyDemandID,),
    "set_operational_saving_port": (PORT_ENERGY_DEMANDS,),
    "set_energy_saving": (EnergyDemandID,),
    "set_external_power": (EnergyDemandID,),
    "set_power_transfer": (EnergyDemandID, EnergyDemandID),
}

# ID values the deck cannot write: a deck holds a single BunkerOptions, so it
# names one solver and one method, and the coverage deck keeps AUTOMATIC so it
# runs with or without a Gurobi licence
EXCLUDED_IDS = {
    (NodeTypeID.BUNKER_OPTIONS, "Solver", "GUROBI"),
    (NodeTypeID.BUNKER_OPTIONS, "Solver", "HIGHS"),
    (NodeTypeID.BUNKER_OPTIONS, "SolverMethod", "AUTOMATIC"),
    (NodeTypeID.BUNKER_OPTIONS, "SolverMethod", "NON_DETERMINISTIC"),
}

# SECTION_BOTH attributes the deck cannot update in EVENTS: every attribute that
# takes a Surface is DEFINE-only, so the parser pins every Surface and rejects
# an EVENTS assignment to it
EXCLUDED_EVENTS_ATTRIBUTES = {
    (NodeTypeID.SURFACE, "Table"),
    (NodeTypeID.SURFACE, "Addition"),
    (NodeTypeID.SURFACE, "Multiplier"),
    (NodeTypeID.SURFACE, "LowerBound"),
    (NodeTypeID.SURFACE, "UpperBound"),
}

# results the deck does not write yet, (kind, attribute): gaps in the deck to
# close, listed so that every other result is held to being written
UNWRITTEN_RESULTS = {
    # both ports offer shore power, but the bunkering LP draws none
    *(
        (kind, attribute)
        for kind in ("global", "fleet", "vessel")
        for attribute in (
            "shore_power_energy",
            "shore_power_emission",
            "shore_power_expenses",
            "shore_power_levy_expenses",
        )
    ),
    # no propulsion load caps a vessel's speed, and an infinite maximum is no
    # result the file holds
    ("fleet", "maximum_speed"),
    ("vessel", "maximum_speed"),
    # no plant ties up capital
    ("global", "plant_tied_capital"),
    ("producer", "plant_tied_capital"),
    # no plant costs anything to build, so no order takes an EPC slot
    ("producer", "epc_investment"),
    ("producer", "epc_slot_price"),
    ("producer", "epc_utilization"),
    # no row burns above its need, as no energy price is negative
    *((kind, "overburned_energy") for kind in ("global", "fleet", "vessel")),
    ("vessel", "booking_cap_price"),
}

# a value no enum member is named, so a setter that rejects it as an unknown ID
# takes an ID
_NOT_AN_ID = "NOT_AN_ID"

_ID_NAMES = sorted(
    {
        member.name
        for enum in vars(enum_).values()
        if isinstance(enum, type) and issubclass(enum, Enum) and enum is not Enum
        for member in enum
    }
)


class _DeckUse:
    """Every assignment and command the deck's includes make, with its section."""

    def __init__(self) -> None:
        self.assignments: list[tuple[NodeTypeID, str, object, bool]] = []
        self.commands: list[tuple[NodeTypeID, str, list[object], bool]] = []

        nav_file = DECK_DIR / f"{DECK_DIR.name}.nav"
        deck = parse_deck_content(nav_file.read_text(encoding="utf-8"))
        for directives, in_events in ((deck.define, False), (deck.events, True)):
            for directive in directives:
                # the deck is self-contained: a Load would hide uses from this scan
                assert isinstance(directive, IncludeDirective), directive
                self._scan(DECK_DIR / directive.path, in_events)

    def _scan(self, path: Path, in_events: bool) -> None:
        for statement in parse_include_content(path.read_text(encoding="utf-8")):
            if not isinstance(statement, NodeDeclaration | GeneralNodeDeclaration):
                continue

            for item in statement.body:
                if isinstance(item, Assignment):
                    self.assignments.append(
                        (statement.node_type, item.attribute, item.value, in_events)
                    )
                elif isinstance(item, Command):
                    self.commands.append(
                        (statement.node_type, item.name, item.args, in_events)
                    )

    def attributes(self, *, events_only: bool = False) -> set[tuple[NodeTypeID, str]]:
        return {
            (node_type, attribute)
            for node_type, attribute, _, in_events in self.assignments
            if in_events or not events_only
        }

    def command_names(
        self, *, events_only: bool = False
    ) -> set[tuple[NodeTypeID, str]]:
        return {
            (node_type, name)
            for node_type, name, _, in_events in self.commands
            if in_events or not events_only
        }


USE = _DeckUse()


def _probe(node_type: NodeTypeID, attribute: str, value: str) -> str | None:
    """Assign a value to a fresh node; return the error message, or None."""
    cls = NODE_CLASS.get(node_type) or GENERAL_NODE_CLASS[node_type]
    node = cls("probe") if node_type in NODE_CLASS else cls()

    # a setter reached only with a parsed value, such as a Table, may fail on a
    # bare string with any error type; only the message matters here
    try:
        getattr(node, attribute_to_setter(attribute))(value)
    except Exception as e:
        return str(e)

    return None


def _id_attributes() -> dict[tuple[NodeTypeID, str], set[str]]:
    """Map every attribute that takes an ID to the names its setter accepts."""
    domains = {}

    for node_type, attributes in ATTRIBUTES.items():
        for attribute in attributes:
            error = _probe(node_type, attribute, _NOT_AN_ID)
            if error is None or "does not accept ID" not in error:
                continue

            domains[(node_type, attribute)] = {
                name for name in _ID_NAMES if _probe(node_type, attribute, name) is None
            }

    return domains


def _id_command_arguments() -> dict[tuple[str, int], set[str]]:
    """Map every (command, argument index) that takes an ID to the names it accepts."""
    return {
        (command, index): {member.name for member in domain}
        for command, arguments in ENUM_COMMAND_ARGUMENTS.items()
        for index, domain in enumerate(arguments)
    }


def _id_values_used() -> dict[frozenset[str], set[str]]:
    """Group the ID values the deck writes by the set of values their site accepts."""
    used: dict[frozenset[str], set[str]] = {}

    for (node_type, attribute), domain in ID_ATTRIBUTES.items():
        values = used.setdefault(frozenset(domain), set())
        for used_type, used_attribute, value, _ in USE.assignments:
            if (used_type, used_attribute) == (node_type, attribute):
                values.update(value if isinstance(value, list) else [value])

    for (command, index), domain in ID_COMMAND_ARGUMENTS.items():
        values = used.setdefault(frozenset(domain), set())
        for _, used_command, arguments, _ in USE.commands:
            if used_command == command and index < len(arguments):
                values.add(arguments[index])

    return used


ID_ATTRIBUTES = _id_attributes()
ID_COMMAND_ARGUMENTS = _id_command_arguments()
ID_VALUES_USED = _id_values_used()
DOCUMENTED_RESULTS = {
    (kind, attribute)
    for kind, attributes in results_tables().items()
    for attribute in attributes
}


def test_deck_uses_every_registered_attribute_and_command():
    registered_attributes = {
        (node_type, name) for node_type, names in ATTRIBUTES.items() for name in names
    }
    registered_commands = {
        (node_type, name)
        for node_type, names in NODE_COMMAND_SECTIONS.items()
        for name in names
    }

    assert not registered_attributes - USE.attributes(), (
        "registered attributes the coverage deck never assigns: "
        f"{sorted(registered_attributes - USE.attributes(), key=str)}"
    )
    assert not registered_commands - USE.command_names(), (
        "registered commands the coverage deck never calls: "
        f"{sorted(registered_commands - USE.command_names(), key=str)}"
    )


def test_deck_updates_every_events_attribute_and_command_in_events():
    both_attributes = {
        (node_type, name)
        for node_type, names in ATTRIBUTES.items()
        for name, sections in names.items()
        if sections == SECTION_BOTH
    }
    both_commands = {
        (node_type, name)
        for node_type, names in NODE_COMMAND_SECTIONS.items()
        for name, sections in names.items()
        if sections == SECTION_BOTH
    }

    missing_attributes = (
        both_attributes - USE.attributes(events_only=True) - EXCLUDED_EVENTS_ATTRIBUTES
    )
    missing_commands = both_commands - USE.command_names(events_only=True)

    assert not missing_attributes, (
        f"attributes allowed in EVENTS the deck never updates there: "
        f"{sorted(missing_attributes, key=str)}"
    )
    assert not missing_commands, (
        f"commands allowed in EVENTS the deck never calls there: "
        f"{sorted(missing_commands, key=str)}"
    )


def test_probe_finds_the_id_attributes():
    # the probe must find at least the attributes the parser knows take an enum;
    # an empty map would make the value check below pass vacuously
    assert (NodeTypeID.REGULATION, "Measure") in ID_ATTRIBUTES
    assert ID_ATTRIBUTES[(NodeTypeID.FUEL, "FuelType")] == {
        member.name for member in enum_.FuelTypeID
    }


@pytest.mark.parametrize(
    "site",
    sorted(ID_ATTRIBUTES, key=str) + sorted(ID_COMMAND_ARGUMENTS),
    ids=str,
)
def test_deck_uses_every_id_value(site):
    # a site's values count as used wherever the deck writes them at any site
    # accepting the same set, so FuelType need not be spelled out on every node
    domain = ID_ATTRIBUTES.get(site) or ID_COMMAND_ARGUMENTS[site]
    used = ID_VALUES_USED[frozenset(domain)]
    excluded = {value for (*key, value) in EXCLUDED_IDS if tuple(key) == site}

    assert not domain - used - excluded, (
        f"{site} accepts IDs the coverage deck never writes: "
        f"{sorted(domain - used - excluded)}"
    )


def test_exclusions_are_live():
    # a stale exclusion would hide a value or an update the deck could now make
    for node_type, attribute, value in EXCLUDED_IDS:
        domain = ID_ATTRIBUTES[(node_type, attribute)]
        assert value in domain
        assert value not in ID_VALUES_USED[frozenset(domain)]

    for node_type, attribute in EXCLUDED_EVENTS_ATTRIBUTES:
        assert ATTRIBUTES[node_type][attribute] == SECTION_BOTH
        assert (node_type, attribute) not in USE.attributes(events_only=True)


def test_invariants():
    check_invariants(run_simulation(DECK_DIR))


@pytest.fixture(scope="module")
def written_results(tmp_path_factory):
    """Run the deck and return the results its results file holds, (kind, attribute)."""
    path = tmp_path_factory.mktemp("results") / f"{DECK_DIR.name}.parquet"
    write_results(run_simulation(DECK_DIR), path, DECK_DIR.name, {})
    table = pq.read_table(path, columns=["kind", "attribute"])
    kinds, attributes = (table[column].to_pylist() for column in table.column_names)

    return set(zip(kinds, attributes, strict=True))


def test_deck_writes_every_documented_result(written_results):
    unwritten = DOCUMENTED_RESULTS - written_results - UNWRITTEN_RESULTS

    assert not unwritten, (
        "results the results file page documents that the coverage deck never "
        f"writes: {sorted(unwritten)}"
    )


def test_unwritten_results_are_live(written_results):
    # a stale entry would hide the result again once the deck stopped writing it
    undocumented = UNWRITTEN_RESULTS - DOCUMENTED_RESULTS

    assert not undocumented, (
        f"listed results the page does not document: {sorted(undocumented)}"
    )
    assert not UNWRITTEN_RESULTS & written_results, (
        "listed results the coverage deck now writes, to remove from "
        f"UNWRITTEN_RESULTS: {sorted(UNWRITTEN_RESULTS & written_results)}"
    )
