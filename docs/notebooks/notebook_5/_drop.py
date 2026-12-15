# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Take fuel plants or ship designs out of a case, with every line only they used.

    python docs/notebooks/notebook_5/_drop.py NAME [NAME ...]

NAME is a fuel the case's plants make (methanol_bio, ammonia_electro, ...), a
region its plants sit in (europe, americas, ...) or a ship design of its fleet
(methane, ammonia, ...); with no NAME, it lists them.

A ship design: the fleet is written out from the library's Fleet file (a
library line naming the design would stop the run), its Vessels and the lists
that follow them (InitialSplit, InitialAgeDistribution, Orderbooks) without the
design, the case's own settings kept; InitialSplit is scaled to sum to 1.

A plant: it takes out of simulations/user/my_simulation/ the plants that make that fuel
or sit in that region, and what no plant left uses: their fuels, processes,
feedstocks, transports, power sources and regions, wherever a line, a block or
a list names them; the plant blocks whose wildcard no plant matches any more;
the producers left with no plant; the variables and forecasts nothing names
any more; and Load DefaultSource and Load DefaultTransport, when the plants
left do not use what they make (the sources still used are then imported). A
library region kept (Import Region) is written out with only its lines the
plants left use.

It then checks the deck with _check_deck.py. Change the fleet's class in
fleet.inc first; after _drop.py, change a file it edited only from its content
as _drop.py left it.
"""

from __future__ import annotations

import re
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASE = ROOT / "simulations" / "user" / "my_simulation"
LIBRARY = ROOT / "assumptions" / "defaults"
MODULES = ROOT / "assumptions" / "modules"

QUOTED = re.compile(r'"([^"]+)"')
HEADER = re.compile(r'^(\w+)\s+"([^"]+)"\s*\{\s*$')
REFERENCE = re.compile(r'\b(Process|Feedstock|Transport|Fuel)\("([^"]+)"\)')
ELEMENT = re.compile(r'\s*\w+\("[^"]+"\)\s*')
DEFINED = ("Variable", "Forecast", "Timetable")


def code(line: str) -> str:
    return line.split("#", 1)[0]


def depth(text: str) -> int:
    text = code(text)
    return sum(text.count(c) for c in "([<") - sum(text.count(c) for c in ")]>")


def units(lines: list[str]) -> list[dict]:
    """A file's top-level units: a block (header, statements, closing line) or one statement; comments and blank lines in between."""
    out, i, pending = [], 0, []
    while i < len(lines):
        line = lines[i]
        if not code(line).strip():
            if line.strip():
                pending.append(line)  # a comment, kept with the unit below it
            else:
                out.append({"kind": "glue", "lines": pending + [line]})
                pending = []
            i += 1
            continue
        header = HEADER.match(code(line).strip())
        if header:
            body, j, statement, level = [], i + 1, [], 0
            while j < len(lines) and not (level == 0 and code(lines[j]).strip() == "}"):
                statement.append(lines[j])
                level += depth(lines[j])
                if level <= 0:
                    body.append(statement)
                    statement, level = [], 0
                j += 1
            out.append({"kind": "block", "type": header.group(1), "name": header.group(2), "pre": pending,
                        "open": line, "body": body, "close": lines[j] if j < len(lines) else "}\n"})
            i = j + 1
        else:
            statement, level = [line], depth(line)
            i += 1
            while level > 0 and i < len(lines):
                statement.append(lines[i])
                level += depth(lines[i])
                i += 1
            out.append({"kind": "statement", "pre": pending, "lines": statement})
        pending = []
    if pending:
        out.append({"kind": "glue", "lines": pending})
    return out


def text_of(unit: dict) -> str:
    if unit["kind"] == "glue":
        return "".join(unit["lines"])
    if unit["kind"] == "statement":
        return "".join(unit["pre"] + unit["lines"])
    return "".join(unit["pre"] + [unit["open"]] + [line for s in unit["body"] for line in s] + [unit["close"]])


class Library:
    """What a library plant and its processes name."""

    def refs(self, kind: str, name: str) -> set[tuple[str, str]]:
        path = LIBRARY / kind / f"{name}.inc"
        return set(REFERENCE.findall(path.read_text(encoding="utf-8"))) if path.is_file() else set()

    def needs(self, plant: str) -> dict[str, set[str]]:
        found: dict[str, set[str]] = {"Fuel": set(), "Process": set(), "Feedstock": set(), "Transport": set()}
        todo = list(self.refs("Plant", plant))
        while todo:
            kind, name = todo.pop()
            if name in found[kind]:
                continue
            found[kind].add(name)
            if kind == "Process":
                todo += list(self.refs("Process", name))
        return found


def plants(files: dict[Path, list[dict]]) -> dict[str, str]:
    """The case's plants: its name -> the library plant it copies or imports."""
    found = {}
    for us in files.values():
        for u in us:
            if u["kind"] == "statement":
                line = code(u["lines"][0]).strip()
                copy = re.match(r'^Copy\s+Plant\s+"([^"]+)"\s+"([^"]+)"', line)
                imported = re.match(r'^Import\s+Plant\s+"([^"]+)"', line)
                if copy:
                    found[copy.group(2)] = copy.group(1)
                elif imported:
                    found[imported.group(1)] = imported.group(1)
    return found


def setting(files: dict[Path, list[dict]], plant: str, attribute: str) -> str | None:
    """A plant's Region or Source, from the case's Plant blocks: the last one matching it wins."""
    value = None
    for us in files.values():
        for u in us:
            if u["kind"] == "block" and u["type"] == "Plant" and fnmatchcase(plant, u["name"]):
                for s in u["body"]:
                    match = re.match(rf'^\s*{attribute}\s*=\s*{attribute}\("([^"]+)"\)', code(s[0]))
                    if match:
                        value = match.group(1)
    return value


def gone_name(name: str, gone: set[str], live: set[str]) -> bool:
    if "*" in name:
        return any(fnmatchcase(g, name) for g in gone) and not any(fnmatchcase(v, name) for v in live)
    return name in gone


def keep_statement(statement: list[str], gone: set[str], live: set[str]) -> list[str] | None:
    """The statement without what is gone: None when it names something gone; a list loses only its gone elements."""
    joined = "".join(statement)
    names = QUOTED.findall(code(joined))
    if not any(gone_name(n, gone, live) for n in names):
        return statement
    listed = re.match(r'^(\s*\w+\s*=\s*\[)(.*)(\]\s*)$', joined, re.S)
    if listed and all(ELEMENT.fullmatch(e) for e in listed.group(2).split(",")):
        kept = [e.strip() for e in listed.group(2).split(",") if not any(gone_name(n, gone, live) for n in QUOTED.findall(e))]
        if kept:
            return [listed.group(1) + ", ".join(kept) + listed.group(3)]
    return None


def transports_gone_in(gone: set[str]) -> bool:
    module = MODULES / "default_transport.inc"
    names = re.findall(r'^Import\s+Transport\s+"([^"]+)"', module.read_text(encoding="utf-8"), re.M) if module.is_file() else []
    return bool(names) and all(name in gone for name in names)


def attribute(statement: list[str]) -> str:
    """The name a statement sets (Vessels = ...) or the command it calls (set_conversion_cost(...))."""
    match = re.match(r"^\s*(\w+)\s*[=(]", code(statement[0]))
    return match.group(1) if match else ""


def elements(statement: list[str]) -> list[str] | None:
    """The elements of a list a statement sets, or None when it sets no list."""
    joined = "".join(code(line) for line in statement)
    listed = re.match(r"^\s*\w+\s*=\s*\[(.*)\]\s*$", joined, re.S)
    if not listed:
        return None
    out, level, current = [], 0, ""
    for char in listed.group(1):
        if char == "," and level == 0:
            out.append(current.strip())
            current = ""
            continue
        level += (char in "([<") - (char in ")]>")
        current += char
    return out + ([current.strip()] if current.strip() else [])


def fleet_block(files: dict[Path, list[dict]], fleet: str) -> tuple[Path, dict] | None:
    """The case's own block for a fleet: the first one, outside levers.inc."""
    for p, us in files.items():
        if p.name == "levers.inc":
            continue
        for u in us:
            if u["kind"] == "block" and u["type"] == "Fleet" and u["name"] == fleet:
                return p, u
    return None


def fleet_designs(files: dict[Path, list[dict]]) -> dict[str, tuple[str, str]]:
    """Each ship design of the case's imported fleets: ice_methane (and methane) -> (fleet, vessel)."""
    found: dict[str, tuple[str, str]] = {}
    for us in files.values():
        for u in us:
            match = u["kind"] == "statement" and re.match(r'^Import\s+Fleet\s+"([^"]+)"', code(u["lines"][0]).strip())
            if not match:
                continue
            fleet = match.group(1)
            library = LIBRARY / "Fleet" / f"{fleet}.inc"
            if not library.is_file():
                continue
            lib = next(v for v in units(library.read_text(encoding="utf-8").splitlines(keepends=True)) if v["kind"] == "block")
            own = fleet_block(files, fleet)
            statements = [s for s in (own[1]["body"] if own else []) if attribute(s) == "Vessels"] or \
                [s for s in lib["body"] if attribute(s) == "Vessels"]
            for element in elements(statements[0]) or []:
                vessel = QUOTED.findall(element)[0]
                design = vessel[len(fleet) + 1:] if vessel.startswith(fleet + "_") else vessel
                found[design] = (fleet, vessel)
                found.setdefault(design.removeprefix("ice_"), (fleet, vessel))
    return found


def drop_designs(files: dict[Path, list[dict]], ships: list[str], designs: dict[str, tuple[str, str]],
                 removed: list[str]) -> str | None:
    """Write each fleet that loses a design out from the library's Fleet file, its per-vessel lists without that design."""
    gone = {designs[s][1] for s in ships}
    for fleet in sorted({designs[s][0] for s in ships}):
        lib = next(v for v in units((LIBRARY / "Fleet" / f"{fleet}.inc").read_text(encoding="utf-8").splitlines(keepends=True))
                   if v["kind"] == "block")
        own = fleet_block(files, fleet)
        mine = {attribute(s): s for s in (own[1]["body"] if own else []) if re.match(r"^\s*\w+\s*=", code(s[0]))}
        vessels = elements(mine.get("Vessels") or next(s for s in lib["body"] if attribute(s) == "Vessels")) or []
        keep = [i for i, e in enumerate(vessels) if QUOTED.findall(e)[0] not in gone]
        kept = {QUOTED.findall(vessels[i])[0] for i in keep}
        if not keep:
            return f"{fleet}: that takes out every ship design of the fleet"
        body, used = [], set()
        for s in lib["body"]:
            name = attribute(s)
            if name in mine:
                s, used = mine[name], used | {name}
            listed = elements(s)
            if listed is not None and len(listed) == len(vessels):
                values = [listed[i] for i in keep]
                if name == "InitialSplit" and all(re.fullmatch(r"[\d.eE+-]+", v) for v in values):
                    total = sum(float(v) for v in values)
                    if total == 0:
                        return f"{fleet}: every ship starts as a design taken out: set InitialSplit in fleet.inc first"
                    if abs(total - 1) > 1e-9:
                        removed.append(f"{fleet}: InitialSplit scaled to sum to 1 over the designs kept "
                                       f"({total:.6g} of the ships were on them)")
                    values = [f"{float(v) / total:.6g}" for v in values]
                s = [f"\t{name} = [{', '.join(values)}]\n"]
            patterns = [n for n in QUOTED.findall(code("".join(s))) if "*" in n and "ice_" in n]
            if any(not any(fnmatchcase(v, p) for v in kept) for p in patterns) or \
                    any(n in gone for n in QUOTED.findall(code("".join(s)))):
                removed.append(f"{fleet}: {code(s[0]).strip()[:70]}")
                continue
            body.append(s)
        body += [s for s in (own[1]["body"] if own else []) if attribute(s) not in used]
        block = dict(lib, pre=own[1]["pre"] if own else [], body=body)
        for p, us in files.items():
            for k, u in enumerate(list(us)):
                line = code(u["lines"][0]).strip() if u["kind"] == "statement" else ""
                if re.match(rf'^Import\s+Fleet\s+"{re.escape(fleet)}"', line):
                    us[k] = {"kind": "glue", "lines": u["pre"]}
                elif re.match(r'^(Import|Copy)\s+Vessel\b', line) and QUOTED.findall(line)[-1] in gone:
                    us[k] = {"kind": "glue", "lines": u["pre"]}
                    removed.append(f"{p.relative_to(CASE).as_posix()}: {line}")
        if own:
            files[own[0]][files[own[0]].index(own[1])] = block
        else:
            files[next(iter(files))].append(block)
        removed.append(f'{fleet}: Fleet "{fleet}" written out from the library without {", ".join(sorted(gone))}; '
                       f"InitialSplit, InitialAgeDistribution and Orderbooks follow its Vessels")
    return None


def main() -> int:
    names = sys.argv[1:]
    paths = sorted((CASE / "includes").glob("*.inc"))
    navs = [p for p in (CASE / "my_simulation.nav", CASE / "my_simulation.unc") if p.is_file()]
    if not paths:
        print("no case in simulations/user/my_simulation/: start one with _new_case.py")
        return 1
    files = {p: units(p.read_text(encoding="utf-8").splitlines(keepends=True)) for p in paths}
    library = Library()
    case_plants = plants(files)
    fuel = {plant: next(iter(library.needs(source)["Fuel"]), "") for plant, source in case_plants.items()}
    region = {plant: setting(files, plant, "Region") for plant in case_plants}
    fuels, regions = sorted(set(fuel.values()) - {""}), sorted({r for r in region.values() if r})
    designs = fleet_designs(files)
    ships = [n for n in names if n in designs]
    plant_names = [n for n in names if n not in designs]
    if not names or any(n not in fuels and n not in regions for n in plant_names):
        print(f"fuels its plants make: {', '.join(fuels) or 'none'}; regions they sit in: {', '.join(regions) or 'none'}; "
              f"ship designs: {', '.join(sorted({k for k in designs if not k.startswith('ice_')})) or 'none'}")
        return 0 if not names else 2

    removed: list[str] = []
    dropped: set[str] = set()
    left = set(case_plants)
    if ships:
        problem = drop_designs(files, ships, designs, removed)
        if problem:
            print(problem)
            return 2
    if plant_names:
        dropped = {p for p in case_plants if fuel[p] in plant_names or region[p] in plant_names}
        left = set(case_plants) - dropped
        if not left:
            print("that takes out every plant of the case: write the fuel supply the case sheet sets instead")
            return 2

        def used(group: set[str]) -> dict[str, set[str]]:
            out: dict[str, set[str]] = {"Fuel": set(), "Process": set(), "Feedstock": set(), "Transport": set(),
                                        "Source": set(), "Region": set()}
            for p in group:
                for kind, found in library.needs(case_plants[p]).items():
                    out[kind] |= found
                out["Source"].add(setting(files, p, "Source") or "")
                out["Region"].add(region[p] or "")
            return out

        before, after = used(dropped), used(left)
        gone = set(dropped)
        live = set(left)
        for kind in before:
            gone |= before[kind] - after[kind] - {""}
            live |= after[kind]

        cut: list[str] = []  # the text taken out, for the variables only it named

        def prune(us: list[dict], shown: str) -> list[dict]:
            out = []
            for u in us:
                if u["kind"] == "glue":
                    out.append(u)
                elif u["kind"] == "statement":
                    if keep_statement(u["lines"], gone, live) is None:
                        cut.append("".join(u["lines"]))
                        removed.append(f"{shown}: {code(u['lines'][0]).strip()[:70]}")
                    else:
                        out.append(u)
                else:
                    header_gone = gone_name(u["name"], gone, live) or (
                        u["type"] == "Plant" and not any(fnmatchcase(p, u["name"]) for p in left))
                    if header_gone:
                        cut.append(text_of(u))
                        removed.append(f'{shown}: {u["type"]} "{u["name"]}" {{ }}')
                        continue
                    body = []
                    for s in u["body"]:
                        kept = keep_statement(s, gone, live)
                        if kept is None:
                            cut.append("".join(s))
                            removed.append(f'{shown}: {u["type"]} "{u["name"]}": {code(s[0]).strip()[:60]}')
                        else:
                            body.append(kept)
                    lost_plants = any(re.match(r"^\s*Plants\s*=", code(s[0])) for s in u["body"]) and not any(
                        re.match(r"^\s*Plants\s*=", code(s[0])) for s in body)
                    if (u["body"] and not any(code("".join(s)).strip() for s in body)) or lost_plants:
                        cut.append(text_of(u))
                        removed.append(f'{shown}: {u["type"]} "{u["name"]}" {{ }}, left with nothing to do')
                        continue
                    out.append(dict(u, body=body))
            return out

        files = {p: prune(us, p.relative_to(CASE).as_posix()) for p, us in files.items()}

        # the variables and forecasts the case defines that nothing names any more
        while True:
            orphan = None
            for p, us in files.items():
                for u in us:
                    if u["kind"] == "block" and u["type"] in DEFINED and f'"{u["name"]}"' in "".join(cut):
                        others = "".join(text_of(v) for vs in files.values() for v in vs if v is not u)
                        if f'"{u["name"]}"' not in code(others) and f'"{u["name"]}"' not in others:
                            orphan = (p, u)
                            break
                if orphan:
                    break
            if not orphan:
                break
            files[orphan[0]].remove(orphan[1])
            cut.append(text_of(orphan[1]))
            removed.append(f'{orphan[0].relative_to(CASE).as_posix()}: {orphan[1]["type"]} "{orphan[1]["name"]}" {{ }}, named by nothing left')

        # library regions kept: written out with only the lines the plants left use
        for p, us in files.items():
            for k, u in enumerate(us):
                if u["kind"] != "statement":
                    continue
                match = re.match(r'^Import\s+Region\s+"([^"]+)"', code(u["lines"][0]).strip())
                source = LIBRARY / "Region" / f"{match.group(1)}.inc" if match else None
                if not source or not source.is_file():
                    continue
                block = next((v for v in units(source.read_text(encoding="utf-8").splitlines(keepends=True))
                              if v["kind"] == "block"), None)
                if not block:
                    continue
                body = [s for s in block["body"] if keep_statement(s, gone, live) is not None]
                if len(body) < len(block["body"]):
                    us[k] = dict(block, pre=u["pre"], body=body)
                    removed.append(f'{p.relative_to(CASE).as_posix()}: Import Region "{match.group(1)}", written out without its lines on what is gone')

        # the Load lines whose nodes the plants left do not use
        sources = sorted(after["Source"] - {""})
        loads = {"Load DefaultSource": bool(before["Source"] - after["Source"] - {""}),
                 "Load DefaultTransport": transports_gone_in(gone)}
        dropped_loads = []
        for nav in navs:
            lines = nav.read_text(encoding="utf-8").splitlines(keepends=True)
            kept = [line for line in lines if not (code(line).strip() in loads and loads[code(line).strip()])]
            if len(kept) < len(lines):
                nav.write_text("".join(kept), encoding="utf-8")
                dropped_loads = [load for load, drop in loads.items() if drop and any(code(line).strip() == load for line in lines)]
                removed += [f"{nav.name}: {load}" for load in dropped_loads]
        if "Load DefaultSource" in dropped_loads:
            target = next((p for p, us in files.items() if any(u["kind"] == "statement" and re.match(
                r"^(Copy|Import)\s+Plant", code(u["lines"][0]).strip()) for u in us)), paths[0])
            us = files[target]
            first = next(k for k, u in enumerate(us) if u["kind"] != "glue")
            imports = [f'Import Source "{s}"\n' for s in sources
                       if not any(f'Import Source "{s}"' in text_of(u) for u in us)]
            if imports:
                us.insert(first, {"kind": "glue", "lines": imports + ["\n"]})
                removed.append(f"{target.relative_to(CASE).as_posix()}: added {', '.join(i.strip() for i in imports)}")

    for p, us in files.items():
        p.write_text("".join(text_of(u) for u in us), encoding="utf-8")
    if plant_names:
        print(f"took out {len(dropped)} plant{'s' if len(dropped) != 1 else ''} ({', '.join(sorted(dropped))}); "
              f"plants left: {', '.join(sorted(left))}")
    for line in removed:
        print("  " + line)
    if ships:
        print("  the fuel of a design taken out keeps its lines (Import Fuel, ports.inc): harmless, leave them")
    print("now checking the deck; a problem in a file the case sheet still changes (the route, the ports) "
          "is for that change, not for _drop.py:", flush=True)
    return subprocess.run([sys.executable, str(Path(__file__).with_name("_check_deck.py"))], cwd=ROOT).returncode


if __name__ == "__main__":
    sys.exit(main())
