# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Add a policy to the case's base deck, run it, and compare it with the run before.

    python docs/notebooks/notebook_5/_add_policy.py POLICY [--ports PORT,PORT]
    python docs/notebooks/notebook_5/_add_policy.py --file includes/NAME.inc

With no POLICY, it lists the ready-made ones.

--file adds a policy of the person's own: the file, written first in the case's
includes/ (building-a-regulation.md), holds its Regulation or Levy and the
Forecasts and Variables they read. Run again after fixing the file: the line is
added once, and the run before stays the one before the file was first added.

POLICY is one of:

- eu-rules: EU ETS and FuelEU Maritime, the library's. On a deck of the library's
  modules (the global cases), Load DefaultRegulation. On a deck with its own
  ports, the library's two regulations, with only the deck's fuels, and with
  --ports, the deck's ports in the EU, as their Jurisdiction;
- mepc_85_3_8, mepc_85_3_17, iswg_ghg_23_2_6, mepc_85_7_30: an IMO Net-Zero
  Framework proposal, from simulations/scenarios/0_includes/;
- gfs-mid, gfs-strong: Session 2's moderate or strong global fuel standard.

An IMO proposal or a fuel standard covers every port and ship of a deck with
its own ports, and the library's international ships (IMO) or every ship
(Session 2) of a global deck. The policy's numbers are the file's, unchanged.

The case is simulations/user/my_simulation, and it must have run. The script

- keeps the run before as parquets/base_case.parquet (the first time) or
  parquets/before_<POLICY>.parquet, so that Lantern shows both;
- writes the policy's file in includes/, and adds its line to my_simulation.nav
  (and my_simulation.unc);
- checks the deck, runs it, reads the run, and prints the difference the policy
  makes.

It ends with the policy's own numbers: each Regulation's threshold, what the
ships covered achieve, its remedial units and cost, in the first year it
binds, a middle year and the last; each Levy's revenue.

It stops, and changes nothing, when the case has not run, holds the policy
already, or when --ports names a port the deck does not have.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
CASE = ROOT / "simulations" / "user" / "my_simulation"
NAV = CASE / "my_simulation.nav"
LIBRARY = ROOT / "assumptions" / "defaults" / "Regulation"
IMO = ROOT / "simulations" / "scenarios" / "0_includes"
SESSION_2 = ROOT / "docs" / "notebooks" / "notebook_2" / "global_case" / "includes"

# each policy: the file it comes from, and the Regulation it defines
SOURCES = {
    "mepc_85_3_8": (IMO / "mepc_85_3_8.inc", "imo_nzf"),
    "mepc_85_3_17": (IMO / "mepc_85_3_17.inc", "imo_nzf"),
    "iswg_ghg_23_2_6": (IMO / "iswg_ghg_23_2_6.inc", "imo_nzf"),
    "mepc_85_7_30": (IMO / "mepc_85_7_30.inc", "imo_nzf"),
    "gfs-mid": (SESSION_2 / "mid_regulation.inc", "gfs"),
    "gfs-strong": (SESSION_2 / "strong_regulation.inc", "gfs"),
}
POLICIES = ["eu-rules", *SOURCES]


def code(line: str) -> str:
    return line.split("#", 1)[0].strip()


def deck_files() -> list[Path]:
    """The case's .nav and the files it includes."""
    files = [NAV]
    for line in NAV.read_text(encoding="utf-8").splitlines():
        match = re.match(r'^Include\s+"([^"]+)"$', code(line))
        if match and (CASE / match.group(1)).is_file():
            files.append(CASE / match.group(1))
    return files


def deck_text() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in deck_files())


def loads(name: str) -> bool:
    return any(code(line) == f"Load {name}" for line in NAV.read_text(encoding="utf-8").splitlines())


def own_ports() -> list[str]:
    """The ports the deck defines itself, in order; none on a deck of the library's modules."""
    return list(dict.fromkeys(re.findall(r'^Port\s+"([a-z0-9_]+)"\s*\{', deck_text(), re.M)))


def deck_fuels() -> set[str] | None:
    """The fuels the deck holds; None when it loads them all."""
    if loads("DefaultFuel"):
        return None
    return set(re.findall(r'^(?:Import\s+)?Fuel\s+"([a-z0-9_]+)"', deck_text(), re.M))


POLICY_NODE = re.compile(r'^(?:Import\s+)?(Regulation|Levy)\s+"([a-z0-9_]+)"', re.M)


def regulations(text: str | None = None) -> set[str]:
    """The Regulation and Levy names the deck holds (or the text, when given)."""
    names = {name for _, name in POLICY_NODE.findall(deck_text() if text is None else text)}
    return names | ({"eu_ets", "fuel_eu"} if text is None and loads("DefaultRegulation") else set())


def includes(path: Path) -> bool:
    line = f'Include "{path.relative_to(CASE).as_posix()}"'
    return any(code(text) == line for text in NAV.read_text(encoding="utf-8").splitlines())


def summary(results: Path, names: set[str]) -> None:
    """Print each policy's own numbers in the first year it binds, a middle year and the last."""
    run = pl.read_parquet(results).filter(pl.col("node").is_in(list(names)), pl.col("value").is_not_null())
    for name in sorted(names):
        rows = run.filter(pl.col("node") == name)
        print(f"\n{name}:")
        if rows.is_empty():
            print("  no results: it covers no ship, or is never Active (set_include_vessel, Jurisdiction, Active)")
            continue
        if rows["kind"][0] == "levy":
            for date, value in rows.filter(pl.col("attribute") == "collected").sort("date").select("date", "value").iter_rows():
                print(f"  {date.year}: collected {value / 1e6:,.1f} M USD")
            continue
        def at(attribute: str, date: object) -> pl.DataFrame:
            return rows.filter(pl.col("attribute") == attribute, pl.col("date") == date)

        compliance = rows.filter(pl.col("attribute") == "vessel_compliance")
        if compliance.is_empty():
            print("  no ship covered calls at its ports: check set_include_vessel and Jurisdiction")
            continue
        units = rows.filter(pl.col("attribute") == "remedial_units", pl.col("value") > 0)
        dates = sorted(compliance["date"].unique().to_list())
        binding = sorted(units["date"].unique().to_list())
        chosen = sorted(dict.fromkeys([(binding or dates)[0], dates[len(dates) // 2], dates[-1]]))
        print(f"  ship types covered: {compliance['key1'].n_unique()}; remedial units in "
              + (f"{binding[0].year}-{binding[-1].year}" if binding else "no year"))
        for date in chosen:
            threshold, achieved = at("vessel_threshold", date)["value"], at("vessel_compliance", date)["value"]
            line = (f"  {date.year}: threshold "
                    + (f"{threshold.min():,.4g}-{threshold.max():,.4g}" if len(threshold) else "none set (0)")
                    + f", achieved {achieved.min():,.4g}-{achieved.max():,.4g} (in the Measure's unit, per ship type); "
                    f"remedial units {at('remedial_units', date)['value'].sum() / 1e3:,.1f} kt CO2e, "
                    f"cost {at('remedial_expenses', date)['value'].sum() / 1e6:,.1f} M USD")
            if not (price := at("flexibility_cost", date)["value"]).is_empty():
                line += f"; surplus unit price {price.sum():,.0f} USD/t"
            print(line)


def jurisdiction(ports: list[str]) -> str:
    return "Jurisdiction = [" + ", ".join(f'Port("{port}")' for port in ports) + "]"


def eu_file(name: str, fuels: set[str] | None, ports: list[str]) -> str:
    """The library's Regulation, with only the deck's fuels and the given ports."""
    kept = []
    for line in (LIBRARY / f"{name}.inc").read_text(encoding="utf-8").splitlines(keepends=True):
        fuel = re.match(r'\s*set_fuel_\w+\("([a-z0-9_]+)"', line)
        if fuel and fuels is not None and fuel.group(1) not in fuels:
            continue
        if code(line).startswith("Jurisdiction"):
            line = re.sub(r"Jurisdiction\s*=\s*\[[^\]]*\]", jurisdiction(ports), line)
        kept.append(line)
    return "".join(kept)


def standard_file(source: Path, ports: list[str]) -> str:
    """A copied fuel standard: on a deck with its own ports, those ports and every ship."""
    text = source.read_text(encoding="utf-8")
    if ports:
        text = re.sub(r"Jurisdiction\s*=\s*\[[^\]]*\]", jurisdiction(ports), text)
        text = re.sub(r'set_include_vessel\("[^"]*"', 'set_include_vessel("*"', text)
    return text


def add_line(line: str) -> None:
    """Add a Load or Include line to the .nav and the .unc, before Load DefaultCalibration or the end of DEFINE."""
    for deck in (NAV, NAV.with_suffix(".unc")):
        if not deck.exists():
            continue
        lines = deck.read_text(encoding="utf-8").splitlines(keepends=True)
        at = next((i for i, text in enumerate(lines) if code(text) == "Load DefaultCalibration"), None)
        if at is None:
            start = next(i for i, text in enumerate(lines) if code(text).startswith("DEFINE"))
            at = next(i for i in range(start, len(lines)) if code(lines[i]) == "}")
        lines.insert(at, f"    {line}\n")
        deck.write_text("".join(lines), encoding="utf-8")


def fail(message: str) -> int:
    print(message)
    return 1


def main() -> int:
    arguments = sys.argv[1:]
    if "--file" in arguments:
        at = arguments.index("--file")
        if at + 1 >= len(arguments):
            return fail("--file needs the policy's file: --file includes/NAME.inc")
        own = (CASE / arguments[at + 1].strip()).resolve()
        del arguments[at : at + 2]
        if arguments:
            return fail("--file takes no POLICY or --ports: the file sets its own Jurisdiction")
        return add_own(own)
    ports_given: list[str] = []
    if "--ports" in arguments:
        at = arguments.index("--ports")
        ports_given = [port.strip() for port in "".join(arguments[at + 1 : at + 2]).split(",") if port.strip()]
        del arguments[at : at + 2]
    if not arguments:
        print("the ready-made policies: " + ", ".join(POLICIES))
        print("add one: python docs/notebooks/notebook_5/_add_policy.py POLICY [--ports PORT,PORT] (--ports: eu-rules only)")
        return 0
    if len(arguments) != 1 or arguments[0] not in POLICIES:
        sys.stderr.write(__doc__ or "")
        return 2
    policy = arguments[0]

    if not has_run():
        return fail("the case has not run to the end: build and run the base case first")
    ports = own_ports()
    held = regulations()
    names = {"eu_ets", "fuel_eu"} if policy == "eu-rules" else {SOURCES[policy][1]}
    if names & held:
        return fail(f"the deck holds {', '.join(sorted(names & held))} already: add each policy once")

    if policy == "eu-rules" and not ports:
        line, files = "Load DefaultRegulation", {}
    elif policy == "eu-rules":
        unknown = [port for port in ports_given if port not in ports]
        if not ports_given or unknown:
            return fail(f"EU rules need --ports, the deck's ports in the EU, from: {', '.join(ports)}"
                        + (f" ({', '.join(unknown)} is not one)" if unknown else ""))
        fuels = deck_fuels()
        files = {name: eu_file(name, fuels, ports_given) for name in ("eu_ets", "fuel_eu")}
        line = None
    else:
        if ports_given:
            return fail(f"{policy} covers every port of the deck: give no --ports")
        source, _ = SOURCES[policy]
        files = {policy.replace("-", "_"): standard_file(source, ports)}
        line = None

    before = keep_before(policy)  # for Lantern and for the comparison

    if line:
        add_line(line)
        print(f"added {line} to my_simulation.nav")
    scope = (f"Jurisdiction: {', '.join(ports_given)}" if policy == "eu-rules"
             else f"Jurisdiction: every port of this deck ({', '.join(ports)}), every ship" if ports
             else "the source's Jurisdiction and ships")
    for name, text in files.items():
        (CASE / "includes" / f"{name}.inc").write_text(
            f"# Added by _add_policy.py {policy}: the source's numbers, unchanged (DEFAULT); {scope}.\n{text}", encoding="utf-8")
        add_line(f'Include "includes/{name}.inc"')
        print(f"wrote includes/{name}.inc and added its line to my_simulation.nav")
    return run_and_compare(policy, before, names)


def has_run() -> bool:
    log = CASE / "my_simulation.log"
    return ((CASE / "my_simulation.parquet").is_file() and log.is_file()
            and "Simulation completed successfully" in log.read_text(encoding="utf-8", errors="replace"))


def keep_before(name: str) -> Path:
    """Copy the run before into parquets/: base_case.parquet the first time, before_NAME.parquet after."""
    parquets = CASE / "parquets"
    parquets.mkdir(exist_ok=True)
    before = parquets / ("base_case.parquet" if not (parquets / "base_case.parquet").exists() else f"before_{name}.parquet")
    shutil.copyfile(CASE / "my_simulation.parquet", before)
    print(f"kept the run before as {before.relative_to(CASE).as_posix()}")
    return before


def run_and_compare(name: str, before: Path, names: set[str]) -> int:
    """Check, run and read the deck; print what the policy changes and its own numbers."""
    nav = "simulations/user/my_simulation/my_simulation.nav"
    for command in (
        ["docs/notebooks/notebook_5/_check_deck.py"],
        ["-m", "navigate", nav, "-d", "./assumptions"],
        ["docs/notebooks/notebook_5/_report.py", nav],
    ):
        sys.stdout.flush()
        exit_code = subprocess.run([sys.executable, *command], cwd=ROOT).returncode
        if exit_code:
            return exit_code
    results = CASE / "my_simulation.parquet"
    print(f"\nwhat {name} changes, against {before.relative_to(CASE).as_posix()}:")
    sys.stdout.flush()
    exit_code = subprocess.run([sys.executable, "docs/notebooks/notebook_5/_compare_runs.py",
                                str(results), str(before), "--policy"], cwd=ROOT).returncode
    summary(results, names)
    return exit_code


def add_own(path: Path) -> int:
    """Add a policy file of the person's own, or run it again once fixed."""
    if path.parent != CASE / "includes" or path.suffix != ".inc":
        return fail("--file takes a file in the case's includes/ folder: --file includes/NAME.inc")
    if not path.is_file():
        return fail(f"no file includes/{path.name}: write it first, with %%writefile")
    text = path.read_text(encoding="utf-8")
    names = regulations(text)
    if not names:
        return fail(f"includes/{path.name} holds no Regulation or Levy")
    stem = path.stem
    parquets = CASE / "parquets"
    if includes(path):
        before = parquets / f"before_{stem}.parquet"
        before = before if before.exists() else parquets / "base_case.parquet"
        if not before.exists():
            return fail("the run before is missing: start the case again")
        print(f"includes/{path.name} is in the deck already: running it again")
    else:
        if not has_run():
            return fail("the case has not run to the end: build and run the base case first")
        others = regulations()
        if names & others:
            return fail(f"the deck holds {', '.join(sorted(names & others))} already: give the policy a name of its own")
        before = keep_before(stem)
        add_line(f'Include "includes/{path.name}"')
        print(f"added includes/{path.name}'s line to my_simulation.nav")
    return run_and_compare(stem, before, names)


if __name__ == "__main__":
    sys.exit(main())
