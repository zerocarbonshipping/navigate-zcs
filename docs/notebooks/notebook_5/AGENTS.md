<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Maintaining Session 5 and the prompt bank

This folder holds Session 5 (`notebook_5.ipynb`), the files the deck-building
assistant reads (`building-a-deck.md`, `prompt-bank.md`, `colab-rules.md`; for
policies, the drafts `building-a-regulation.md` and `regulation-bank.md`; for a
Horizon study, the draft `horizon-rules.md`), the record of their tests
(`test-log.md`) and the map code the explanation notebooks reuse (`figures/`).
None of these is a page of the docs; the notebook is. This file is for whoever
edits them.

## What goes where

- The files the assistant reads hold only what it needs to act: rules, as terse
  imperative bullets, and the reason for a rule only where it changes how the rule
  is applied. Test results, notes for readers and maintenance go in `test-log.md`
  or here; what a participant needs goes in the notebook. Every token the
  assistant reads costs the participant's quota on Colab.
- A rule every deck shares goes in `building-a-deck.md`, once; a prompt keeps only
  its case. A prompt that restates the guide is longer and drifts from it.
- A rule for designing a policy goes in `building-a-regulation.md`; the deck guide
  keeps only the list of policies a deck takes as they are (Deck rules, *Policy*).
  The regulation bank's entries are tested as the full prompts below are.
- A lesson goes into the guide only when it recurs or has been checked against
  the code on the branch. Say what Navigate is meant to do; a bug is raised as an
  issue, not described in the guide.
- Every prompt is as short as it can be while its test still passes, the start-up
  prompt above all: a participant should be able to write it.
- The prompts must work on smaller models: test every change on Haiku. A new
  prompt or a change to the start-up prompt or the case-sheet process also gets
  one run on Sonnet or Opus, which fail by initiative (changing INVENTED numbers,
  adding fleets or policies, writing files before the case sheet is approved).

## How much to test

Test before each workshop, not after each edit. Each full prompt carries a
`<!-- tested-prompt: … -->` fingerprint of the text that last passed;
`python docs/notebooks/notebook_5/_prompt_hashes.py` lists the ones changed since,
and `--record <slug>` records a prompt that passed. Record what each test showed
in `test-log.md`, under the entry, and its status in that file's table.

| What | When | Builds |
|---|---|---|
| Start-up chain on a new specific trade | before every workshop | 1 Haiku |
| Start-up chain on a new regional or global case, taking turns | before every workshop | 1 Haiku |
| A full prompt, run directly | when its text changed, or a guide line it relies on | 1 Haiku each |
| A variant | not on its own: it inherits its model's test | - |
| The whole chain, every family, with one Sonnet run | when the start-up prompt, the case-sheet process or a family changes | about 7-10 |

A chain test hands the start-up prompt, with a case worded differently from any
entry, to a fresh assistant; checks that the full prompt it writes carries every
instruction of the start-up prompt; then hands that full prompt to another fresh
assistant and checks the build.

A prompt whose deck is in the repository is checked against that deck: the copper
trade against `docs/notebooks/notebook_1/copper_trade/copper_trade.nav`, Session 2's
against `docs/notebooks/notebook_2/global_case/basecase_mid_regulation.nav` with
`--set GRID=coarse`, the three example rebuilds against `simulations/examples/`.
Compare the headline numbers of the two results files with
`python docs/notebooks/notebook_5/_compare_runs.py BUILT.parquet REFERENCE.parquet`
(well-to-wake emissions first year, last year and summed, energy, and the fuel
mix in the last year; with `--regulation NAME`, each ship's threshold and
compliance under a regulation that moves no other number, as the CII); a
rebuild passes within 0.2 %, which the script prints as PASS.

Give every tester the same rules: work in a worktree at the branch's commit; do
not open the reference deck or the prompt's bank entry unless the prompt says so;
run decks with `python -m navigate <deck>.nav -d ./assumptions`, and Lantern and
Horizon with `python -m lantern` and `python -m horizon`, never their `.exe`
launchers, which some managed laptops refuse to start; ask nothing and commit
nothing. Ask for a report of one page at most: the answer the prompt asks
for, each deck's warning and error counts, the problems hit, what was unclear, and
the files written.

## Testing on Gemini in Colab (trial)

The same tests and the same pass criteria as above, run by a person, since the
assistant lives in the browser. Each test starts cold:

1. Open `notebook_5.ipynb` on Colab from the branch under test, in a fresh
   runtime (Runtime > Disconnect and delete runtime), and run its setup cell.
2. Open a new Gemini conversation and paste only the prompt, as written: the
   start-up prompt from its cell in Session 5 (its point 1 covers Colab), or a full
   prompt from the bank. Note whether Gemini finds Navigate from a full prompt's
   "on my machine": the guide's Colab rules apply once it has read the guide.
3. Answer only what the prompt leaves to the person; say "your choice" to the
   rest. Fix nothing yourself and give no hints: what Gemini gets wrong is the
   result of the test.

A full prompt passes when the run is clean (exit code 0, no errors in the Log
summary, no "convergence status: Failure") and, for a rebuild, when the
comparison prints PASS. Run the reference in a code cell of the same session, then
compare, for example for the copper trade:

```
!python -m navigate docs/notebooks/notebook_1/copper_trade/copper_trade.nav
!python docs/notebooks/notebook_5/_compare_runs.py simulations/user/my_simulation/<deck>.parquet docs/notebooks/notebook_1/copper_trade/copper_trade.parquet
```

Session 2's reference is `docs/notebooks/notebook_2/global_case/basecase_mid_regulation.nav`
run with `--set GRID=coarse` (its results go to the deck's `parquets/` folder);
the example rebuilds' are `simulations/examples/example_N/example_N.nav`.

A start-up chain passes when Gemini, in order:

- prints `colab-rules.md` in its first cell;
- reads the guide and the bank with `_section.py`, never either file whole, and
  opens only the deck files the case sheet changes;
- names the family and the bank entry it takes (the template's, when the prompt
  names it), in two lines;
- starts the case (`_new_case.py ... --policy none`), shows the case sheet and
  waits, then builds one deck, the base case, without policy, and adds the
  case's policy with the prompt's `_add_policy.py` commands, or, for a policy
  of the person's own, writes its file with `%%writefile` and adds it with
  `_add_policy.py --file`;
- asks no questions but on the person's own (GIVEN) numbers, in the case sheet:
  settles what the library does not with INVENTED values;
- shows the case sheet, opened by *Rules I will apply* (at most five lines,
  each naming its section), asks only for its approval, and writes no file before
  it is approved (check the Files panel);
- marks every number not from the library INVENTED or GIVEN; shows in the case sheet
  with a Policy section, each policy's numbers marked DEFAULT, INVENTED or
  GIVEN, and asks whether to change any;
- starts the case with `_new_case.py`, checks each run with `_check_deck.py`;
- builds in `simulations/user/my_simulation/`, runs clean, and reports the exit
  code, the warning and error counts and, in one line, whether the results pass
  the guide's checks, without writing them out;
- writes, copies and runs no Lantern cell, and ends by asking the person to run
  STEP 4's; adds no Horizon study (a step of its own, `horizon-rules.md`, tested on
  its own when Session 5 gets that step);
- leaves only the deck's `%%writefile` cells, its last check-run-read cell and
  the policy's cells;

and when its prompt bank entry, handed to a new Gemini conversation in a fresh
runtime, rebuilds the deck to the same numbers (PASS). A ready template left unchanged
(its policy None, as the list starts) or with its own policy picked in the list
gets a shorter prompt (Session 5's prompt
cell): it passes when Gemini runs only the prompt's one command
(`_new_case.py <entry> [--policy none] --run`), clean, reads and writes
no file, reports in one line, and ends by asking the person to run STEP 4's cell. Either passes only when STEP 4's
cell, run by the person, shows the *Open Lantern* link and Lantern opens.

`_add_policy.py` passes when each ready-made policy, added to a base case that
runs, runs clean; on the copper trade, `eu-rules --ports
rotterdam` on the base case without policy gives Session 1's numbers exactly.
`--file` passes when Session 1's own `eu_ets.inc` and `fuel_eu.inc`, added one
after the other to the copper base case without policy, give Session 1's numbers
exactly.

Start the trial with the copper trade's full prompt, which has a reference, then
the start-up chain. Record each result under the entry in `test-log.md`: "Gemini in
Colab", the model Colab names, the date, the Navigate version, pass or fail, and
what went wrong. A Gemini pass does not record a fingerprint; those stay with
the Claude tests above.
