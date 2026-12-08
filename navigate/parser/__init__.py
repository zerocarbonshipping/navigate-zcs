# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The deck reader: the Parser reads a deck (.nav) and its include files (.inc)."""

from __future__ import annotations

from navigate.parser._library_check import LibraryCheck, check_library
from navigate.parser.parser import Parser
