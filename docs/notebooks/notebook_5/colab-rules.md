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
- Keep the notebook short: the person must find the Lantern cell in it. Delete
  every cell you added that failed, or that a later cell replaces or repeats, and
  each reading cell (one that only prints a rule, a section, a bank entry or a
  file) once you have read it. What stays is the working deck's `%%writefile`
  cells, its last check-run-read cell and the Lantern cell, the notebook's last.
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

When the start-up prompt says the case is a template of the notebook, unchanged,
its deck is ready: read nothing else, show no case sheet, and write no file. Run
step 2 with the entry the prompt names, step 4's cell, then steps 5, 6 and 8.

## The steps, in order

1. **The case sheet**, as the start-up prompt says. Write no file before the
   person approves it.
2. **Start the case**:
   `!cd /content/navigate-zcs && python docs/notebooks/notebook_5/_new_case.py <entry>`,
   with the bank entry you took, as `prompt-bank.md` marks it
   (`<!-- bank:<entry> -->`: copper, world-fleet, rhine, ...). It moves an earlier
   case to `my_simulation_1` (or the next number), copies the entry's working
   deck, names it `my_simulation.nav` (and `my_simulation.unc`), says what it
   did, and lists what each include file holds. Never copy, rename or move deck
   files yourself.
3. **Change only what the case sheet changes**, in the `.inc` files, each written
   with `%%writefile /content/navigate-zcs/simulations/user/my_simulation/<file>`.
   Open only the files the case sheet changes (`!cat` one file per cell), from
   the list step 2 printed; never print the whole deck.
   The `.nav` holds only `DEFINE { }` and `EVENTS { }` blocks; each line in them is
   `Load <Name>` or `Include "includes/<file>.inc"`, and a comment starts with
   `#`. Nothing else: no `Title`, no `key: value`, no variables, no `$` names.
4. **Check, run and read**, every time, in one cell:

   ```
   !cd /content/navigate-zcs && python docs/notebooks/notebook_5/_check_deck.py && python -m navigate simulations/user/my_simulation/my_simulation.nav -d ./assumptions && python docs/notebooks/notebook_5/_report.py simulations/user/my_simulation/my_simulation.nav
   ```

   `_check_deck.py` stops on what Navigate's parser would stop on (a line the
   `.nav` cannot hold, an included file that is missing), with the line and the
   rule. Fix what any of the three reports, and run the cell again. The run is
   clean when it completed with no error. After three runs that are not clean,
   stop, and tell the person what fails.
5. **Report**, once the run is clean: the exit code, the warning and error
   counts, and in one line whether the results pass the checks of "Before you say
   it works". Write out no results (Lantern shows them), except a
   number that shows something wrong, and no prompt bank entry unless the person
   asks for one.

Every cell below is printed by
`!cd /content/navigate-zcs && python docs/notebooks/notebook_5/_colab_cell.py <cell>`:
paste what it prints, unchanged, as a code cell of its own. It prints nothing
until the deck's last run is clean, and says why.

6. **Lantern**: `_colab_cell.py lantern`. Paste the cell as the notebook's last,
   below every cell you added, and do not run it: its
   title starts with *YOUR CELL*, and the person runs it, then clicks *Open
   Lantern*. After a later run, ask them to run it again.
7. **Comparing cases**, only when the question compares two (with and without a
   policy, two levels of one): build one deck for the first, and make the other a
   switch of `my_simulation.unc`, as Session 1's switches are: a line
   `Include "includes/<switch>_%<SWITCH>%.inc"` that picks `<switch>_0.inc` (the
   first case) or `<switch>_1.inc` (the other). Then `_colab_cell.py compare
   <SWITCH>=1` prints the cell that runs the other case and reads it. Paste it
   above the Lantern cell and run it,
   check it as the first, then ask the person to run the Lantern cell again: it
   opens both. A deck without `my_simulation.unc` (an example's, or one written
   whole) gets one first, written with `%%writefile`: the `.nav`'s lines and the
   switch line. A copied deck
   keeps only the switches whose nodes the case still has. A policy the case
   sheet left for the second step (`building-a-deck.md`, Deck rules, *Policy*) is
   not compared: build the deck without it alone.
8. **End**: delete every cell you added but those "Where you work" keeps, so
   that the Lantern cell is easy to find, the notebook's last. When the case sheet left a policy for the second
   step, say in one line that the deck runs without it, and that the second step,
   which adds it, is not set up on Colab yet. Then end with this line, on its own:
   *Your deck runs. Run the cell marked YOUR CELL, the Lantern cell, then click
   "Open Lantern" to see the charts.*
   Then remind the person that Colab forgets the session's files when it ends:
   download `simulations/user/my_simulation/` before closing.
