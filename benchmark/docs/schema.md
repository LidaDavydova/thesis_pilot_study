# Task schema, scoring and design

A task is one file in `tasks/` — `T01`-`T13` and `T15`-`T19`, eighteen in all —
validated against `schema.json`. This page describes the response spaces, how
answers are scored as correct, the evidence artifacts, and how conditions are
balanced. For how the files are produced see [`building.md`](building.md); for
the review see [`annotation.md`](annotation.md).

## Task types and response spaces

| Type | Response | Scoring |
|---|---|---|
| `identify_bug` | `{"has_bug": bool, "line": int\|null}` | `has_bug` must match; when true, `line` must be in `accepted_equivalence` |
| `check_spec` | `{"compliant": bool}` | exact match with `canonical.compliant` |
| `select_impl` | `{"candidate": "A"\|"B"\|"C"\|"D"}` | exact match with `canonical.candidate` |

Line numbers are **1-based and include the `def` line**. The participant
interface must render line numbers next to the code. A bug that spans a region
may accept several line numbers through `accepted_equivalence`.

## Correctness and equivalence

`canonical` is the reference answer. `accepted_equivalence` lists every
structured answer that is scored as correct. The scorer compares the canonical
tuple, never free text. For `identify_bug`, a judgment without a line is scored
as a separate answer from a judgment with a line.

The participant's initial answer, the LLM recommendation, and the final answer
all use the same response widget and the same option labels, so no letter
remapping can occur.

## Evidence

Each task carries a list of verification artifacts. An artifact has:

- `kind`: `test`, `trace`, `spec_case`, `execution_table`, or `test_plan`;
- `title`, `body`: rendered in the evidence panel;
- `table`: optional `{columns, rows}` for execution artifacts;
- `decisiveness`: `partial` or `decisive`, used only in exploratory analysis.

Evidence is derived from the task specification and reference answer, never
from the recommendation. It never states whether the recommendation is correct.
The builder executes the task's evidence calls and records the observed return
values in the evidence body. All three task types share one rule: the panel
shows calls and returned values only — no `PASS`/`FAIL`, no `expected`/`actual`
labels, and no title that names a defect or its absence — so the participant
must compare the values with the specification. `select_impl` shows no values
at all: its `test_plan` lists the calls and leaves the requirement to the
specification, because printing the expected value would let a participant
trace code against given numbers without ever reading the specification.
For `identify_bug` the evidence calls avoid the specification's own example
inputs, because those state their expected value and a mismatch on them would
state the verdict; the builder guards that a buggy task exposes the defect on
at least one evidence call and a clean task on none. A buggy task carries a
second artifact: a statement trace of one call with one row per executed line,
so the trace runs past the faulty line instead of ending where the behaviour
diverges. The builder rejects any evidence whose title or body contains
verdict-bearing words (`expected`, `actual`, `pass`, `fail`, `defect`, `bug`,
`fault`, `violat`, `complian`).

## Design and balance

`design.json` gives each task a base condition index:

- `0` = no verification
- `1` = static verification
- `2` = adaptive verification

The realised condition for rotation `r` is `(base + r) % 3`. With three
rotations, every task appears once in every condition. The collection script
pairs one correct and one incorrect task of each type per condition, so each
condition contains six tasks (two per type) with a 3/3 correctness split. The
full composition and the Latin-square assignment are in
[`../benchmark-18-plan.md`](../benchmark-18-plan.md) and
[`../task-audit.md`](../task-audit.md).
