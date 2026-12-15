<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Building a deck on Colab: the rules

For an assistant building a Navigate deck in Session 5's Colab notebook. These
rules come first: before `building-a-deck.md` where the two differ, and before
anything you know about Navigate from elsewhere. Each step names its tool: use
it, and do not do the step another way.

## Where you work

- The repository is `/content/navigate-zcs`; the case is
  `/content/navigate-zcs/simulations/user/my_simulation`. Run every command in a
  code cell of this notebook, starting with `!cd /content/navigate-zcs && `.
- Never write a setup of your own, clone or install anything, and never delete,
  move or re-clone `/content/navigate-zcs`. If `python -m navigate --version`
  fails, the session has restarted: run the notebook's setup cell (its first code
  cell) again, unchanged.
- Write no analysis or plotting code of your own: the tools below read the runs,
  and Lantern draws them.
- Keep the notebook short. Delete every cell you added that failed, or that a
  later cell replaces or repeats, and each reading cell (one that only prints a
  rule, a section, a bank entry or a file) once you have read it. What stays is
  the working deck's `%%writefile` cells, its last check-run-read cell, its
  `_add_policy.py` cells and the `%%writefile` cell of a policy of the person's
  own.
- Never write, copy or run a Lantern cell: the notebook has one, STEP 4's, which
  the person runs.
- Add no Horizon study: it is a step of its own, which the person asks for later.

## Reading the guide

`building-a-deck.md` and `prompt-bank.md` are long: never print either whole.
Read the guide a section at a time, with
`!cd /content/navigate-zcs && python docs/notebooks/notebook_5/_section.py "<heading>"`
(with no heading, it lists them). Before the case sheet, read "How Navigate
works", "Numbers" and "Deck rules", and "Deck rules: routes, ports and fuel
supply" only when the case changes the route, the ports, the plants, the regions
or the feedstocks of the deck it copies; before you report, "Before you say it
works". Skip "First", "Where the deck goes", "Then prepare the case's prompt bank
entry" and "Then offer an explanation notebook": this page replaces them on
Colab. Read the prompt bank the same way: `_section.py --bank Index`, then
`_section.py --bank <entry>` for the entry you take (and for a variant, the
entry it names).

## A template, unchanged

When the prompt says the case is a template of the notebook, unchanged, its deck
is ready: run the one command the prompt gives
(`_new_case.py <entry> --run`, which starts, checks, runs and reads the case),
and do as the prompt says. Read nothing else, show no case sheet, write no file.

## The steps, in order

On Colab, the base case has no policy: the case's policy, if it has one, is
added once the base case runs (step 6): a ready-made one by the commands the
prompt gives, one of the person's own by a file you write.

1. **Start the case**, with the command the prompt gives, or with the bank
   entry you took (`<!-- bank:<entry> -->`: copper, world-fleet, rhine, ...):
   `!cd /content/navigate-zcs && python docs/notebooks/notebook_5/_new_case.py <entry> --policy none`.
   It moves an earlier case to `my_simulation_1` (or the next number), copies
   the entry's working deck without its policies, names it `my_simulation.nav`
   (and `my_simulation.unc`), and lists what each include file holds. Never copy,
   rename, move or delete deck files yourself, and never remove or add a policy
   any other way than step 6.
2. **The case sheet**, as the start-up prompt says, for one deck: the base
   case. Open only the files of the copy that the case changes (`!cat` one file
   per cell), from the list step 1 printed. A policy of the person's own (the
   prompt says so): its block is as `building-a-deck.md`'s Policy rule says,
   "added in step 2", one row per design choice, then its numbers. For it, read
   `_section.py --regulation` (its opening rules), `_section.py --regulation
   "Design choices"`, `_section.py --regbank Index`, and the entry of the
   policy's kind (`_section.py --regbank <entry>`): take from the entry what the
   policy sets and how; its deck, its steps, its checks and the files it
   forbids are not this case's.
   Show the case sheet, then stop and wait for the person's answer: change no
   file before they approve it.
3. **Change only what the case sheet changes**, in the `.inc` files, each written
   with `%%writefile /content/navigate-zcs/simulations/user/my_simulation/<file>`.
   Change a file only by writing it whole with `%%writefile`: never with Python,
   `sed` or a search and replace. Keep a copied file's form: its kinds of lines,
   with the case's names and numbers; write no syntax of your own. To take out
   a plant, a region or a ship design, run
   `!cd /content/navigate-zcs && python docs/notebooks/notebook_5/_drop.py <name> ...`
   (no name: it lists them), never by hand, once the fleet's class is the case's;
   then print a file it changed before writing it again. The run reads `my_simulation.nav`, never
   `my_simulation.unc` (only a Horizon study does): a change goes in the `.nav`
   or its `.inc` files; then make the `.unc`'s lines match.
   The `.nav` holds only `DEFINE { }` and `EVENTS { }` blocks; each line in them is
   `Load <Name>` or `Include "includes/<file>.inc"`, and a comment starts with
   `#`. Nothing else: no `Title`, no `key: value`, no variables, no `$` names.
4. **Check, run and read**, every time, in one cell:

   ```
   !cd /content/navigate-zcs && python docs/notebooks/notebook_5/_check_deck.py && python -m navigate simulations/user/my_simulation/my_simulation.nav -d ./assumptions && python docs/notebooks/notebook_5/_report.py simulations/user/my_simulation/my_simulation.nav
   ```

   `_check_deck.py` stops on what Navigate's parser would stop on (a line the
   `.nav` cannot hold, an included file that is missing, a line Navigate cannot
   read), with the line and the rule, then the policies the `.nav` runs: none,
   for the base case. For a line Navigate cannot read, it names the same file in
   the deck the case started from: print that file and write yours again in its
   form. Fix what any of the three reports, and run the cell again. Never run
   it again before changing the file it names: the same deck gives the same
   error. The run is
   clean when it completed with no error. After three runs that are not clean,
   stop, and tell the person what fails.
5. **Report**, once the run is clean: the exit code, the warning and error
   counts, and in one line whether the results pass the checks of "Before you say
   it works". Write out no results (Lantern shows them), except a
   number that shows something wrong, and no prompt bank entry unless the person
   asks for one.
6. **The case's policy**, once the base case runs clean.
   - A ready-made policy (the prompt gives `_add_policy.py` commands): run
     each, unchanged, in a cell of its own, in the prompt's order. Each adds the
     policy, runs the deck and prints what it changes. If one stops and lists
     the deck's ports, run it again with `--ports` and those of them in the
     EU. Report each in one line: clean or not, and the policies
     `_check_deck.py` printed.
   - A policy of the person's own: build the case sheet's Policy block as
     approved. Read `_section.py --regulation "Where the regulation goes"` and
     `"Rules for every regulation"`, and the worked example closest to it
     (`!cat` its file, from `"Worked examples"`). Write the policy, its
     Regulation or Levy and the Forecasts and Variables they read, in one new
     file, whole, with
     `%%writefile /content/navigate-zcs/simulations/user/my_simulation/includes/<policy>.inc`.
     Then add and run it, in one cell:
     `!cd /content/navigate-zcs && python docs/notebooks/notebook_5/_add_policy.py --file includes/<policy>.inc`.
     It adds the file's line to the deck, runs it, and prints what the policy
     changes and its own numbers (threshold, what the ships achieve, remedial
     units and cost; a Levy: what it collects). Fix what it reports in the file
     (a new `%%writefile`) and run the same command again; after three runs not
     clean, stop and tell the person what fails. Report as
     `_section.py --regulation "Before you say it works"` says.
7. **End**: delete every cell you added but the working deck's `%%writefile`
   cells, its last check-run-read cell, the `_add_policy.py` cells (for a
   policy of the person's own, the last one) and the policy's `%%writefile`
   cell. The person runs STEP 4's cell to see the charts. End with these two
   lines, each on its own:
   *Your deck runs. Run STEP 4's cell, "Open your case's results in Lantern",
   then click "Open Lantern" to see the charts.*
   *Colab forgets your files when the session ends: run "Download your case"
   before you close it.*

## After the base case

One change at a time, only when the person asks, on a base case that runs:

- **A ready-made policy** (EU ETS and FuelEU, an IMO proposal, Session 2's
  global fuel standard), in one cell, and nothing else:
  `!cd /content/navigate-zcs && python docs/notebooks/notebook_5/_add_policy.py <policy> [--ports <EU ports>]`
  (with no policy, it lists them). It writes the policy's file, runs the deck
  and prints what the policy changes. Write no policy file yourself. EU rules
  need a port of the deck in the EU: with none, say they cover no voyage.
- **A policy of the person's own**: its Policy block first, as step 2 says, and
  wait for approval; then as step 6 says.
- **A Horizon study**: `horizon-rules.md`.
