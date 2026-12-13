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
The builder executes every MBPP test (plus task-specific boundary tests) and
records the observed return values in the evidence body. For `check_spec` the
panel shows inputs and returned values only — no `PASS`/`FAIL` and no
`expected`/`actual` labels — so the participant must compare the values with the
specification. `select_impl` shows no values at all: its `test_plan` lists the
calls and leaves the requirement to the specification, because printing the
expected value would let a participant trace code against given numbers without
ever reading the specification. `identify_bug` may still show an expected/actual
mismatch, because a failing assertion exposes the defect without localising the
faulty line. A buggy task carries two artifacts: the counterexample and a
variable trace of that call, listing each source line where a local variable
changed. Passing tests are listed as the executed assertions, without
`PASS`/`FAIL` labels.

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
