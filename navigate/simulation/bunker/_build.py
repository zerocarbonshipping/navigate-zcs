# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the variables and constraints of the LP, each under its key and its name."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from navigate.core.enum_ import EnergyDemandID

if TYPE_CHECKING:
    from collections.abc import Sequence

    from navigate.core.nodes.route import Route
    from navigate.simulation.bunker._solver import Constraint, Sense, Variable
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm

# a part of an LP element's key: a node name, a stop or tier index or an energy demand
# type
type _KeyPart = str | int | EnergyDemandID

# the key of an LP element within its family: a single name, or the parts the element
# spans, led by the vessel name where the element is a vessel's
type _ElementKey = str | tuple[_KeyPart, ...]
type VesselKey = tuple[str, *tuple[_KeyPart, ...]]


class ElementName(NamedTuple):
    """
    The name of an LP element, as ``bunker("vessel","port",0,"fuel")@2030-01-01``.

    Distinct elements get distinct names, as the error message of an infeasible LP
    names the limiting constraints by them. A node name is therefore quoted: it may
    hold any character but a double quote, also the one that separates the parts.
    The date of the year the element belongs to ends the name, as the LP of a time
    step holds a block of rows and columns for each year it bunkers.

    A stop is named by its port and call number (``Route.get_stop_labels``), which a
    deck author can find on the route, not by its index. An integer in the key of an
    element without a route, such as the tier of a fuel's supply, is named by itself.

    The name is formatted only where it is read, into a file or an error message,
    so that a build does not pay for the names of every element.
    """

    family: str
    key: _ElementKey
    route: Route | None
    date: str

    def __str__(self) -> str:
        key = self.key if isinstance(self.key, tuple) else (self.key,)

        stop_labels = None if self.route is None else self.route.get_stop_labels()
        parts = ",".join(_format_key_part(part, stop_labels) for part in key)

        return f"{self.family}({parts})@{self.date}"


def add_variable[K: _ElementKey](
    alg: BunkerAlgorithm,
    block: YearBlock,
    container: dict[K, Variable],
    key: K,
    family: str,
    route: Route | None = None,
    *,
    free: bool = False,
) -> None:
    """
    Add a continuous variable to the LP under a key of its family.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    block
        Year block the variable belongs to.
    container
        Variable dict of the family on the block (e.g. ``block.bunker``).
    key
        Key of the variable within the family.
    family
        Name of the variable family, which with the key names the variable.
    route
        Route whose stops the integers in the key index; None for a key that holds
        no stop.
    free
        Whether the variable has no bound either way; it is non-negative otherwise.
    """
    name = ElementName(family, key, route, block.date)
    container[key] = alg.model.add_variable(name, free=free)


def add_constraint[K: _ElementKey](
    alg: BunkerAlgorithm,
    block: YearBlock,
    container: dict[K, Constraint],
    key: K,
    sense: Sense,
    family: str,
    route: Route | None = None,
) -> Constraint:
    """
    Add an empty constraint, ``0 <sense> 0``, to the LP under a key of its family.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    block
        Year block the constraint belongs to.
    container
        Constraint dict of the family on the block (e.g. ``block.tank_capacity``).
    key
        Key of the constraint within the family.
    sense
        One of "==", "<=", ">=".
    family
        Name of the constraint family, which with the key names the constraint.
    route
        Route whose stops the integers in the key index; None for a key that holds
        no stop.

    Returns
    -------
    Constraint
        The new constraint.
    """
    name = ElementName(family, key, route, block.date)
    constraint = alg.model.add_constraint(sense, name)
    container[key] = constraint
    return constraint


def _format_key_part(
    part: _KeyPart, stop_labels: Sequence[tuple[str, int]] | None
) -> str:
    """
    Return a key part as it stands in a name.

    A node name is quoted and an energy demand type bare. A stop index is two parts,
    the port name and the call number of its label in ``stop_labels``; any other
    index, where there are no stop labels, is bare.
    """
    if isinstance(part, str):
        return f'"{part}"'

    if isinstance(part, EnergyDemandID):
        return part.name

    if stop_labels is None:
        return str(part)

    port_name, call = stop_labels[part]

    return f'"{port_name}",{call}'
