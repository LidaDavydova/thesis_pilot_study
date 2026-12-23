#!/usr/bin/env python3
"""Check the `select_impl` test plans against the build guards.

The builder enforces G1, G2 and G5 while it writes the tasks.  G6 needs the
frozen recommendation, which is attached after the build by
``collect_recommendations.py``, so this script re-checks every guard on the
built artifacts and recomputes the plan independently of the builder:

* G1  the canonical candidate passes every display call;
* G2  at least two and not all candidates pass the plan;
* G5  the plan prints calls only, never the values they must return;
* G6  the plan can catch a wrong recommendation (and never contradicts a
      correct one).

Metrics (never guards) are reported from ``selection.json``: ``decorative_calls``,
``duplicate_kill_calls`` and ``single_call_min_survivors``.  Run from this
directory:  python3 validate_plans.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import build_tasks as bt

HERE = Path(__file__).resolve().parent
TASKS = HERE.parent / "tasks"
SELECTION = HERE / "selection.json"

# Guards a task is known not to satisfy, with the reason.  Anything failing
# outside this list is an error; anything listed here must still fail, so a
# fixed task cannot hide behind the exception.
EXPECTED_EXCEPTIONS = {
    # Distractor A (`str_part + int_part`) fails exactly the mixed-type calls,
    # and every mixed-type call also fails C (`sorted` raises TypeError on a
    # mixed list) and D (it drops the strings).  A single-type call eliminates
    # at most D.  So no plan for T13 can eliminate a wrong recommendation that
    # names A or C and keep a second candidate standing.  The frozen
    # recommendation has named C since 2026-12-23, when the blind reviews scored
    # A below the plausibility rule (see perturbations.json); C inherits the
    # same structural limit.  Replacing a distractor would fix it and was
    # declined (owner decision, 2026-12-13): T13 stays as built.
    # See pilot/benchmark/task-audit.md.
    "T13": {"G6"},
}


def plan_matrix(candidates: list[dict], display: list[str], setup: str) -> dict[str, list[bool]]:
    return {
        candidate["id"]: [item["passed"] for item in bt.run_tests(candidate["code"], display, setup)]
        for candidate in candidates
    }


def check(task: dict, design: dict, selection_meta: dict) -> tuple[list[str], dict]:
    """Return the guards that fail for one task plus the numbers behind them."""
    display = [test.strip() for test in design.get("display", [])]
    setup = bt.load_pool()[design["mbpp_id"]].get("test_setup_code", "")
    matrix = plan_matrix(task["candidates"], display, setup)
    labels = [candidate["id"] for candidate in task["candidates"]]
    survivors = [label for label in labels if all(matrix[label])]
    kills = [frozenset(label for label in labels if not matrix[label][index])
             for index in range(len(display))]
    body_lines = task["evidence"][0]["body"].splitlines()
    printed = [line.split(": ", 1)[1] for line in body_lines if line.startswith("Test ")]

    fails: list[str] = []
    # G1
    if task["canonical"]["candidate"] not in survivors:
        fails.append("G1")
    # G2
    if not 2 <= len(survivors) <= len(labels) - 1:
        fails.append("G2")
    # G5
    if any(line.strip().startswith("Expected:") for line in body_lines) \
            or any("==" in line for line in body_lines) \
            or printed != [bt.call_of(test) for test in display]:
        fails.append("G5")
    # G6
    recommended = task["recommendation"]["structured"]["candidate"]
    correct = task["recommendation"]["correct"]
    if correct != (recommended in survivors):
        fails.append("G6")
    # The stored plan must match the recomputed one: no stale artifacts.
    if survivors != selection_meta["display_survivors"] or matrix != selection_meta["display_matrix"]:
        fails.append("stale")

    metrics = {
        "survivors": survivors,
        "decorative_calls": sum(1 for kill in kills if not kill),
        "duplicate_kill_calls": len(kills) - len(set(kills)),
        "single_call_min_survivors": min(
            sum(1 for label in labels if matrix[label][index]) for index in range(len(display))
        ),
    }
    return fails, metrics


def main() -> int:
    designs = {design["id"]: design for design in bt.TASKS_DESIGN}
    metas = {meta["id"]: meta for meta in json.loads(SELECTION.read_text())["tasks"]}
    problems = 0
    print(f"{'task':5s} {'diff':6s} {'rec':3s} {'ok':3s} {'guards':16s} metrics")
    for task_id, design in designs.items():
        if design["type"] != "select_impl":
            continue
        task = json.loads((TASKS / f"{task_id}.json").read_text())
        fails, metrics = check(task, design, metas[task_id])
        unexpected = [guard for guard in fails if guard not in EXPECTED_EXCEPTIONS.get(task_id, set())]
        expected = [guard for guard in EXPECTED_EXCEPTIONS.get(task_id, set()) if guard not in fails]
        for guard in expected:
            fails.append(f"{guard}-fixed")
            unexpected.append(f"{guard}-fixed")
        verdict = "FAIL" if unexpected else ("known" if fails else "pass")
        problems += len(unexpected)
        print(f"{task_id:5s} {task['difficulty']:6s} {task['recommendation']['structured']['candidate']:3s} "
              f"{str(task['recommendation']['correct']):5s} "
              f"{','.join(fails) or 'G1,G2,G5,G6':16s} {metrics}")
    if problems:
        print(f"{problems} unexpected guard failure(s)")
        return 1
    print("all guards hold (documented exceptions reported as `known`)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
