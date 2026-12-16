#!/usr/bin/env python3
"""Shared data and merge layer for the blind two-annotator review.

The web annotator (``annotator_app.py``, run with
``streamlit run annotator_app.py``) is the review interface.  This module is the
state and merge layer behind it: state files, progress (``--stats``) and the
final merge (``--apply``).

Each annotator works through the task bank independently and records, per task:

- whether the LLM recommendation is correct (``correct`` / ``incorrect``);
- how plausible the recommendation is on a 1-5 scale, rated for every task
  **before** the verification evidence is revealed (hence always required);
- whether the task itself is unambiguous (``task_clear``) and whether the
  evidence fits the task and code (``evidence_ok``) — the independent check of
  the reference material; a ``false`` answer is a documented disagreement and
  blocks the merge until the task is fixed;
- an optional free-text note.

Tasks are presented in a random order.  The order is drawn once and stored in
the annotator's state file, so resuming a session keeps both the order and the
position.

The review is blind: the task's own correctness label, canonical answer,
accepted-equivalence set and ``model_seeded`` flag are never exposed to the
annotator.

Annotators write separate state files (``annotation_<name>.json``) into the
``annotations/`` directory, so two people (or two passes) do not overwrite each
other.  A final ``--apply`` step merges the two states into
``pilot/benchmark/tasks/T*.json``, computes Cohen's kappa, and only then
promotes the bank to ``ready``.

Examples
--------
    python annotate.py --stats                 # progress for all state files
    python annotate.py --apply --dry-run       # preview the merge
    python annotate.py --apply --write         # write annotations + ready status
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASKS_DIR = HERE.parent / "tasks"
DEFAULT_STATE_DIR = HERE / "annotations"

CORRECT = "correct"
INCORRECT = "incorrect"
VERDICTS = (CORRECT, INCORRECT)

TYPE_HINT = {
    "identify_bug": "The advice answers: is there a bug, and if so, on which line?",
    "check_spec": "The advice answers: does the code do exactly what the task asks?",
    "select_impl": "The advice answers: which candidate does exactly what the task asks?",
}


class AnnotationError(RuntimeError):
    """Raised when a state file or task file cannot be used."""


# --------------------------------------------------------------------------- #
# files
# --------------------------------------------------------------------------- #
def read_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def load_tasks(tasks_dir: Path = TASKS_DIR) -> list[dict]:
    paths = sorted(tasks_dir.glob("T*.json"))
    if not paths:
        raise AnnotationError(f"no task files in {tasks_dir}")
    tasks = [read_json(path) for path in paths]
    tasks.sort(key=lambda task: task["id"])
    return tasks


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return slug or "annotator"


def state_path_for(annotator: str, state_dir: Path = DEFAULT_STATE_DIR) -> Path:
    return state_dir / f"annotation_{slugify(annotator)}.json"


def new_state(annotator: str) -> dict:
    return {
        "version": 1,
        "annotator": annotator,
        "created": _dt.datetime.now().isoformat(timespec="seconds"),
        "updated": None,
        "cursor": None,
        "order_seed": None,
        "order": None,
        "intro_seen": False,
        "ratings": {},
    }


def build_order(tasks: list[dict], state: dict, seed: int | None = None) -> list[dict]:
    """Return the task list in this annotator's presentation order.

    The bank is shuffled once per annotator and the resulting order is stored in
    the state file, so a resumed session neither reshuffles nor loses the
    position.  An explicit ``seed`` forces a new shuffle.
    """
    ids = [task["id"] for task in tasks]
    stored = state.get("order")
    if seed is None and isinstance(stored, list) and sorted(stored) == sorted(ids):
        by_id = {task["id"]: task for task in tasks}
        return [by_id[task_id] for task_id in stored]

    if seed is None:
        seed = state.get("order_seed")
    if not isinstance(seed, int):
        seed = random.SystemRandom().randrange(2 ** 32)

    order = list(tasks)
    random.Random(seed).shuffle(order)
    state["order_seed"] = seed
    state["order"] = [task["id"] for task in order]
    return order


def load_state(path: Path, annotator: str | None = None) -> dict:
    if not path.exists():
        if not annotator:
            raise AnnotationError(f"state file not found: {path}")
        return new_state(annotator)
    state = read_json(path)
    state.setdefault("version", 1)
    state.setdefault("annotator", annotator or path.stem)
    state.setdefault("ratings", {})
    state.setdefault("cursor", None)
    return state


def save_state(path: Path, state: dict) -> None:
    state["updated"] = _dt.datetime.now().isoformat(timespec="seconds")
    write_json(path, state)


def rating_of(state: dict, task_id: str) -> dict:
    entry = state["ratings"].setdefault(
        task_id,
        {
            "recommendation": None,
            "plausibility": None,
            "task_clear": None,
            "evidence_ok": None,
            "note": "",
            "updated": None,
        },
    )
    return entry


def touch(entry: dict) -> None:
    entry["updated"] = _dt.datetime.now().isoformat(timespec="seconds")


def is_complete(entry: dict) -> bool:
    if entry.get("recommendation") not in VERDICTS:
        return False
    plausibility = entry.get("plausibility")
    if not isinstance(plausibility, int) or not 1 <= plausibility <= 5:
        return False
    return (
        isinstance(entry.get("task_clear"), bool)
        and isinstance(entry.get("evidence_ok"), bool)
    )


# --------------------------------------------------------------------------- #
# reporting
# --------------------------------------------------------------------------- #
def print_stats(state: dict, tasks: list[dict]) -> str:
    completed = sum(
        1 for task in tasks
        if is_complete(state.get("ratings", {}).get(task["id"], {}))
    )
    verdicts = {CORRECT: 0, INCORRECT: 0, None: 0}
    plausibility: list[int] = []
    for task in tasks:
        entry = state.get("ratings", {}).get(task["id"], {})
        verdicts[entry.get("recommendation")] = verdicts.get(entry.get("recommendation"), 0) + 1
        value = entry.get("plausibility")
        if isinstance(value, int):
            plausibility.append(value)

    mean = f"{sum(plausibility) / len(plausibility):.2f}" if plausibility else "-"
    lines = [
        f"annotator: {state.get('annotator', '?')}",
        f"complete: {completed}/{len(tasks)}",
        f"recommendation: correct={verdicts.get(CORRECT, 0)} "
        f"incorrect={verdicts.get(INCORRECT, 0)} "
        f"unrated={verdicts.get(None, 0)}",
        f"mean plausibility: {mean}",
    ]
    return "\n".join(lines)


def discover_states(state_dir: Path) -> list[Path]:
    return sorted(state_dir.glob("annotation_*.json"))


def cohen_kappa(pairs: list[tuple[bool, bool]]) -> float | None:
    pairs = [(a, b) for a, b in pairs if isinstance(a, bool) and isinstance(b, bool)]
    n = len(pairs)
    if n == 0:
        return None
    observed = sum(a == b for a, b in pairs) / n
    p_a = sum(a for a, _ in pairs) / n
    p_b = sum(b for _, b in pairs) / n
    expected = p_a * p_b + (1 - p_a) * (1 - p_b)
    if expected == 1:
        return 1.0 if observed == 1 else None
    return (observed - expected) / (1 - expected)


# --------------------------------------------------------------------------- #
# merge two annotators into the task files
# --------------------------------------------------------------------------- #
def resolve_states(args) -> tuple[Path, Path]:
    paths: list[Path] = []
    if args.annotator_a:
        paths.append(args.annotator_a)
    if args.annotator_b:
        paths.append(args.annotator_b)
    if len(paths) != 2:
        discovered = discover_states(DEFAULT_STATE_DIR)
        if len(discovered) != 2:
            raise AnnotationError(
                "expected two state files; pass --annotator-a and --annotator-b "
                f"(found {len(discovered)} in {DEFAULT_STATE_DIR})"
            )
        paths = discovered
    if paths[0].resolve() == paths[1].resolve():
        raise AnnotationError("the two annotator state files are identical")
    return paths[0], paths[1]


def _mean(values: list[int]) -> float | None:
    if not values:
        return None
    return round(sum(values) / len(values), 2)


def _verdict_bool(entry: dict) -> bool | None:
    verdict = entry.get("recommendation")
    if verdict == CORRECT:
        return True
    if verdict == INCORRECT:
        return False
    return None


def apply_states(tasks: list[dict], states: list[dict], args) -> int:
    names = [states[0].get("annotator", "A"), states[1].get("annotator", "B")]
    problems: list[str] = []
    kappa_pairs: list[tuple[bool, bool]] = []
    label_mismatches: list[str] = []
    concerns: list[str] = []
    updated: list[dict] = []

    for task in tasks:
        task_id = task["id"]
        entries = [rating_of(state, task_id) for state in states]
        if not all(is_complete(entry) for entry in entries):
            problems.append(f"{task_id}: not complete for both annotators")

        for name, entry in zip(names, entries):
            if entry.get("task_clear") is False:
                concerns.append(f"{task_id}: {name} says the task is ambiguous")
            if entry.get("evidence_ok") is False:
                concerns.append(
                    f"{task_id}: {name} says the evidence does not fit the task"
                )

        expected = bool(task["recommendation"]["correct"])

        # Proposal-v4: an incorrect item is retained only if its mean
        # plausibility is at least 3 and neither rating is below 2.
        if not expected:
            values = [entry.get("plausibility") for entry in entries]
            if not all(isinstance(value, int) for value in values):
                problems.append(f"{task_id}: plausibility missing for an incorrect item")
            else:
                mean_plausibility = sum(values) / len(values)
                if mean_plausibility < 3:
                    problems.append(
                        f"{task_id}: mean plausibility {mean_plausibility:.2f} < 3"
                    )
                if min(values) < 2:
                    problems.append(
                        f"{task_id}: plausibility {min(values)} is below 2"
                    )

        left_bool = _verdict_bool(entries[0])
        right_bool = _verdict_bool(entries[1])
        kappa_pairs.append((left_bool, right_bool))

        for name, value in zip(names, (left_bool, right_bool)):
            if value is not None and value != expected:
                label_mismatches.append(
                    f"{task_id}: {name} says {CORRECT if value else INCORRECT}, "
                    f"file says {CORRECT if expected else INCORRECT}"
                )

        plausibilities = [
            entry["plausibility"] for entry in entries
            if isinstance(entry.get("plausibility"), int)
        ]
        annotations = task.setdefault("annotations", {})
        annotations["annotator_1"] = names[0]
        annotations["annotator_2"] = names[1]
        annotations["plausibility"] = _mean(plausibilities)
        annotations["plausibility_1"] = entries[0].get("plausibility")
        annotations["plausibility_2"] = entries[1].get("plausibility")
        annotations["recommendation_1"] = entries[0].get("recommendation")
        annotations["recommendation_2"] = entries[1].get("recommendation")
        annotations["task_clear_1"] = entries[0].get("task_clear")
        annotations["task_clear_2"] = entries[1].get("task_clear")
        annotations["evidence_ok_1"] = entries[0].get("evidence_ok")
        annotations["evidence_ok_2"] = entries[1].get("evidence_ok")
        annotations["reference_concern"] = any(
            entry.get(flag) is False
            for entry in entries
            for flag in ("task_clear", "evidence_ok")
        )
        annotations["note_1"] = (entries[0].get("note") or "").strip()
        annotations["note_2"] = (entries[1].get("note") or "").strip()
        updated.append(task)

    kappa = cohen_kappa(kappa_pairs)
    print(f"annotators: {names[0]} + {names[1]}")
    print(f"tasks: {len(tasks)}")
    print(f"Cohen's kappa (recommendation correctness): "
          f"{'n/a' if kappa is None else f'{kappa:.3f}'}")
    if label_mismatches:
        print("\nlabel mismatches:")
        for line in label_mismatches:
            print(f"  - {line}")
    if concerns:
        print("\nreference concerns (annotators dispute the task or its "
              "evidence; resolve in the task, then rebuild):")
        for line in concerns:
            print(f"  - {line}")
    if problems:
        print("\nblocking annotation problems:")
        for line in problems:
            print(f"  - {line}")

    ready = not (problems or concerns)
    if args.force:
        ready = True
        if problems and args.write:
            print("\n--force: writing ready tasks despite the problems above")
    if not ready:
        print("\nnot writing: fix the problems above or pass --force")

    if args.write and ready:
        for task in updated:
            task["status"] = "ready"
            task.setdefault("flags", {})["needs_review"] = False
            write_json(args.tasks_dir / f"{task['id']}.json", task)
        print(f"\nwrote {len(updated)} task files to {args.tasks_dir}")
        if args.force and problems:
            print("warning: tasks are ready but annotations are incomplete")
    elif not args.write:
        print("\ndry run; add --write to update the task files")
    return 0 if ready or args.force else 1


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--tasks-dir", type=Path, default=TASKS_DIR)
    parser.add_argument("--state", type=Path, help="state file for --stats")
    parser.add_argument("--list", action="store_true", help="list tasks and exit")
    parser.add_argument("--stats", action="store_true", help="show progress for state files")
    parser.add_argument("--apply", action="store_true", help="merge two annotator states")
    parser.add_argument("--annotator-a", type=Path, help="first state file for --apply")
    parser.add_argument("--annotator-b", type=Path, help="second state file for --apply")
    parser.add_argument("--write", action="store_true", help="write merged annotations to task files")
    parser.add_argument("--dry-run", action="store_true", help="with --apply, do not write")
    parser.add_argument("--force", action="store_true", help="mark ready even with annotation problems")
    args = parser.parse_args(argv)

    tasks = load_tasks(args.tasks_dir)

    if args.list:
        for task in tasks:
            print(f"{task['id']}  {task['type']:<13} {task['difficulty']:<7} {task['title']}")
        return 0

    if args.stats:
        paths = [args.state] if args.state else discover_states(DEFAULT_STATE_DIR)
        if not paths:
            print(f"no annotation state files in {DEFAULT_STATE_DIR}")
            return 0
        for path in paths:
            print(f"== {path.name}")
            print(print_stats(load_state(path), tasks))
            print()
        return 0

    if args.apply:
        try:
            path_a, path_b = resolve_states(args)
        except AnnotationError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        states = [load_state(path_a), load_state(path_b)]
        if args.dry_run:
            args.write = False
        return apply_states(tasks, states, args)

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
