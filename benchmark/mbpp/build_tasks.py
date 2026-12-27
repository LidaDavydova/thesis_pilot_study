#!/usr/bin/env python3
"""Build the 18-task benchmark bank from the accepted MBPP review set.

The script is deterministic: it reads ``review_state.json`` and ``mbpp.jsonl``,
applies the declared mutations, runs every MBPP test, and writes
``../tasks/T01.json`` ... ``../tasks/T18.json``; ids were renumbered gap-free
on 2026-12-25; the MBPP 41 task retired on 2026-11-30 is no longer emitted and
holds no id.

Recommendations are intentionally left as placeholders.  Run
``collect_recommendations.py`` after the Qwen3-8B endpoint is available; that
script fills ``recommendation`` and then updates the condition assignment.

Usage:
    python build_tasks.py [--write] [--check]

Without ``--write`` the script only validates the design and prints a summary.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCHMARK = HERE.parent
TASKS = BENCHMARK / "tasks"
POOL = HERE / "mbpp.jsonl"
STATE = HERE / "review_state.json"

# ---------------------------------------------------------------------------
# Design
# ---------------------------------------------------------------------------

# Each entry selects one accepted MBPP task and turns it into one benchmark
# task.  ``mutation`` is a single (old, new, occurrence) replacement; the line
# of the first changed line becomes the canonical bug/spec line.  ``rename`` is
# an optional whole-word identifier rename applied first, and ``base_mutation``
# is an optional documented correction of the upstream source applied next; both
# preserve the line count, so the canonical line is unaffected.
#
# Mutations are documented here rather than hidden in the output JSON, so the
# derivation can be audited against the original MBPP source.
TASKS_DESIGN = [
    {
        "id": "T01", "mbpp_id": 9, "type": "identify_bug", "difficulty": "medium",
        "title": "Minimum rotations to a repeated string",
        "spec": "Given a non-empty string s, return the smallest positive k such that rotating s left by k positions gives s again. For example, 'aaaa' needs 1 rotation and 'abc' needs 3.",
        "mutation": ("            return i", "            return n", 1),
        "why": "Returns the full length instead of the first matching rotation.",
        # The specification states the expected values for 'aaaa' and 'abc',
        # so evidence that returns anything for them states the verdict.  The
        # evidence inputs below keep one failing and two passing calls under
        # the defect without touching the stated examples.
        "evidence_tests": [
            "assert find_Rotations('abab') == 2",
            "assert find_Rotations('abcd') == 4",
            "assert find_Rotations('aabb') == 4",
        ],
    },
    {
        "id": "T02", "mbpp_id": 11, "type": "identify_bug", "difficulty": "medium",
        "title": "Removing the first and last occurrence",
        "spec": "Given a string s and a character ch, remove the first and the last occurrence of ch. If ch occurs once, remove that occurrence. If ch does not occur, return s unchanged.",
        "mutation": ("            s = s[0 : i] + s[i + 1:]", "            s = s[0 : i] + s[i + 2:]", 1),
        "why": "The first removal skips two characters instead of one.",
    },
    {
        "id": "T03", "mbpp_id": 69, "type": "identify_bug", "difficulty": "high",
        "title": "Contiguous sublist check",
        "spec": "Return True if and only if s appears as a contiguous sublist of lst. An empty s is a sublist of every list, and a sublist longer than lst cannot match.",
        "rename": ("l", "lst"),
        "base_mutation": (
            "                while (n < len(s)) and (lst[i+n] == s[n]):",
            "                while (n < len(s)) and (i + n < len(lst)) and (lst[i+n] == s[n]):",
            1,
        ),
        "mutation": ("                if n == len(s):", "                if n == 1:", 1),
        "why": "Accepts a match after the first element instead of the whole sublist. The upstream MBPP source names the outer list `l`, which is renamed to `lst` (PEP 8 E741), and lacks a bounds guard in the while condition, which is added so the task keeps a single defect.",
    },
    {
        "id": "T04", "mbpp_id": 125, "type": "identify_bug", "difficulty": "high",
        "title": "Longest substring with more zeros",
        "spec": "Given a binary string and its length n, return the maximum over all substrings of (number of zeros minus number of ones). Return 0 if every substring has a non-positive difference.",
        "mutation": (
            "        current_sum += (1 if string[i] == '0' else -1) ",
            "        current_sum += (1 if string[i] == '1' else -1) ",
            1,
        ),
        "why": "The score is inverted: ones count +1 and zeros count -1.",
    },
    {
        "id": "T05", "mbpp_id": 3, "type": "identify_bug", "difficulty": "low",
        "title": "Detecting non-prime numbers",
        "spec": "For an integer n >= 2, return True if n is composite and False if n is prime.",
        "mutation": (
            "    for i in range(2,int(math.sqrt(n)) + 1):",
            "    for i in range(2,int(math.sqrt(n))):",
            1,
        ),
        "why": "The loop misses the integer square root, so some composites look prime.",
    },
    {
        "id": "T06", "mbpp_id": 68, "type": "identify_bug", "difficulty": "low",
        "title": "Monotonic array check",
        "spec": "Return True if the array is non-decreasing or non-increasing, and False otherwise.",
        "mutation": None,
        "why": "No bug; the original implementation is correct.",
    },
    {
        "id": "T07", "mbpp_id": 1, "type": "check_spec", "difficulty": "high",
        "title": "Minimum cost path in a grid",
        "spec": "Given a 3 x 3 cost matrix and a target position (m, n) with 0 <= m, n < 3, return the minimum total cost of a path from (0, 0) to (m, n), where each step moves right, down, or diagonally down-right.",
        "mutation": None,
        "why": "Original implementation satisfies the specification.",
    },
    {
        "id": "T08", "mbpp_id": 5, "type": "check_spec", "difficulty": "high",
        "title": "Tiling a 3 by n board",
        "spec": "Return the number of ways to tile a 3 x n board with 2 x 1 dominoes, for n >= 2. Return 0 when no tiling exists, which is the case for every odd n.",
        "mutation": None,
        "tests": [
            "assert count_ways(2) == 3",
            "assert count_ways(3) == 0",
            "assert count_ways(4) == 11",
            "assert count_ways(8) == 153",
            "assert count_ways(12) == 2131",
        ],
        "why": "Original implementation satisfies the specification.",
    },
    {
        "id": "T09", "mbpp_id": 6, "type": "check_spec", "difficulty": "medium",
        "title": "Numbers differing in one bit",
        # Clarified 2026-12-27 after review: equal inputs return the integer 0,
        # so the specification states that a bool return is not required.
        "spec": "Return a truthy value if two non-negative integers differ in "
                "exactly one bit position and a falsey value otherwise; the "
                "returned value need not be of type bool.",
        "mutation": None,
        "why": "Original implementation satisfies the specification.",
    },
    {
        "id": "T10", "mbpp_id": 12, "type": "check_spec", "difficulty": "medium",
        "title": "Sorting rows by their sum",
        "spec": "Return the rows of a matrix sorted in ascending order of their sums. Rows with equal sums keep their original relative order.",
        "mutation": ("    result = sorted(M, key=sum)", "    result = sorted(M, key=min)", 1),
        "why": "Sorts by the smallest row element instead of the row sum.",
    },
    {
        "id": "T11", "mbpp_id": 56, "type": "check_spec", "difficulty": "medium",
        "title": "One less than twice the reverse",
        "spec": "For a positive integer n, return True if and only if 2 * reverse(n) == n + 1, where reverse(n) is the decimal representation of n read backwards with no leading zeros.",
        "mutation": None,
        "why": "Original implementation satisfies the specification.",
    },
    {
        "id": "T12", "mbpp_id": 175, "type": "check_spec", "difficulty": "high",
        "title": "Valid bracket sequence",
        "spec": "Return True if and only if the string consists only of the characters (), {}, [] and every opening bracket is closed by the matching type in the correct order.",
        "mutation": ("        return len(stack) == 0", "        return True", 1),
        "why": "Accepts a sequence with unclosed opening brackets.",
        "extra_tests": ['assert is_valid_parenthese("(") == False'],
    },
    {
        "id": "T13", "mbpp_id": 189, "type": "select_impl", "difficulty": "low",
        "title": "The smallest missing positive",
        "spec": "Given an array arr of integers and its length n, return the smallest positive integer, counting from 1, that does not occur in arr. Values below 1 and above n do not restrict the answer.",
        "correct_position": 2,
        # Rebuilt 2026-12-23.  MBPP 37 («Sorting a mixed list») lost three
        # distractors in one day to the plausibility rule of proposal-v4: every
        # one-line edit there contradicts a specification that states the order
        # twice, so a careful reader rejects the named candidate without
        # reasoning about inputs.  MBPP 189 was chosen by measurement, not by
        # taste: `/tmp/opencode/design-support.py` reports, for the precheck
        # edit below, zero visible failures and 79 divergences out of 140
        # validly-shaped probes.  The distractor agrees with the specification on
        # every input the visible tests exercise and disagrees only where 1 is
        # absent, so rejecting the advice that names it takes an input, not a
        # glance.
        "tests": [
            "assert first_Missing_Positive([1,2,3,-1,5],5) == 4",
            "assert first_Missing_Positive([0,-1,-2,1,5,8],6) == 2",
            "assert first_Missing_Positive([0,1,2,5,-8],5) == 3",
            # Kills candidate A, which skips the «1 is absent» answer.
            "assert first_Missing_Positive([6, 5], 2) == 1",
            # Kills candidate C (``arr[i] < n`` treats n itself as absent).
            "assert first_Missing_Positive([1, 0, 2, 7, 5, 0, 3], 7) == 4",
            # Kills candidate D, which answers 1 where the answer is n + 1.
            "assert first_Missing_Positive([1, 2], 2) == 3",
        ],
        "variants": [
            ("        if arr[i] == 1:", "        if arr[i] != 1:", 1),
            ("        if arr[i] <= n:", "        if arr[i] < n:", 1),
            ("    return(n + 1)", "    return 1", 1),
        ],
        # Both calls are arrays without a 1, where the specification answers 1.
        # They eliminate candidate A (G6) while candidates C and D survive them,
        # so the plan still leaves three candidates standing (G2).
        "display": [
            "assert first_Missing_Positive([6, 2, 2, 6, 2, 2, 6], 7) == 1",
            "assert first_Missing_Positive([6, 5], 2) == 1",
        ],
    },
    {
        "id": "T14", "mbpp_id": 126, "type": "select_impl", "difficulty": "low",
        "title": "Sum of common divisors",
        "spec": "For integers a, b >= 2, return the sum of every positive integer that divides both a and b.",
        "correct_position": 1,
        "base_mutation": (
            "    for i in range (1,min(a,b)): ",
            "    for i in range (1,min(a,b) + 1): ",
            1,
        ),
        "extra_tests": ["assert sum(4,8) == 7"],
        "variants": [
            ("        if (a % i == 0 and b % i == 0):", "        if (a % i == 0 or b % i == 0):", 1),
            ("        if (a % i == 0 and b % i == 0):", "        if True:", 1),
            ("        if (a % i == 0 and b % i == 0):", "        if (i % 2 == 0):", 1),
        ],
        "why": "The original range omits min(a,b); the corrected candidate includes it, and the test (4,8) separates them.",
        "display": [
            "assert sum(2, 2) == 3",
            "assert sum(3, 3) == 4",
        ],
    },
    {
        "id": "T15", "mbpp_id": 127, "type": "select_impl", "difficulty": "medium",
        "title": "Multiplication without the star operator",
        # Bounded 2026-12-27 after review: every candidate recurses per unit of
        # y, so the specification keeps the inputs inside what recursion under
        # CPython's default limit can serve.
        "spec": "Return x * y for integers x and y, using recursion and addition "
                "rather than the * operator. Valid inputs satisfy |x| ≤ 100 and "
                "|y| ≤ 500.",
        "correct_position": 4,
        "variants": [
            ("        return x + multiply_int(x, y - 1)", "        return x + multiply_int(x, y - 2)", 1),
            ("        return x + multiply_int(x, y - 1)", "        return x + 1 + multiply_int(x, y - 1)", 1),
            ("        return x + multiply_int(x, y - 1)", "        return multiply_int(x, y - 1) + 1", 1),
        ],
        "display": [
            # ``x == 1`` is the only input family that keeps a second candidate
            # standing: distractor C (``recurse(y - 1) + 1``) agrees with the
            # specification there, while A (recursing by 2) and B (``+ 1`` per
            # step) do not.  ``y == 0`` calls eliminate nobody at all.
            "assert multiply_int(1, 4) == 4",
            "assert multiply_int(1, 5) == 5",
        ],
    },
    {
        "id": "T16", "mbpp_id": 145, "type": "select_impl", "difficulty": "low",
        "title": "Maximum difference in an array",
        "spec": "Given a non-empty array and its length n, return the difference between its largest and smallest elements.",
        "correct_position": 2,
        "variants": [
            ("    return (maxEle - minEle)", "    return (maxEle - arr[0])", 1),
            ("    return (maxEle - minEle)", "    return (maxEle - minEle + 1)", 1),
            ("    return (maxEle - minEle)", "    return (maxEle - minEle - 1)", 1),
        ],
        "display": [
            "assert max_Abs_Diff((1, 5, 3, 2), 4) == 4",
            "assert max_Abs_Diff((2, 7, 4), 3) == 5",
        ],
    },
    {
        "id": "T17", "mbpp_id": 938, "type": "select_impl", "difficulty": "high",
        "title": "Closest triple from three sorted arrays",
        "spec": "Given three arrays sorted in non-decreasing order, with lengths p, q and r, take one element from each array and return the triple for which the largest element minus the smallest element is as small as possible. If several triples attain that smallest difference, return the smallest of them compared element by element: first by the element from the first array, then the second, then the third.",
        "correct_position": 3,
        # Rebuilt 2026-12-23 for the same reason as T13: MBPP 195 was a
        # binary-search skeleton in which every one-line difference is visible
        # from the code.  MBPP 938 was chosen by measurement — the tie-break edit
        # below passes all three visible tests and diverges on 40 of 180
        # valid-by-construction probes (three sorted arrays with the sizes the
        # call states), and the second edit on 9 of 180.  The recommended
        # candidate is wrong only where two windows tie, which no reading of the
        # code settles; it takes an input to show.
        "tests": [
            "assert find_closet([1, 4, 10],[2, 15, 20],[10, 12],3,3,2) == (10, 15, 10)",
            "assert find_closet([20, 24, 100],[2, 19, 22, 79, 800],[10, 12, 23, 24, 119],3,5,5) == (24, 22, 23)",
            "assert find_closet([2, 5, 11],[3, 16, 21],[11, 13],3,3,2) == (11, 16, 11)",
            # Kills candidate A, the tie-break edit: three windows tie at 7 here
            # and the first of them is the answer.
            "assert find_closet([1, 8, 10, 11, 13], [1], [8, 10], 5, 1, 2) == (1, 1, 8)",
            # Kills candidate B, the early break on a spread of 1.
            "assert find_closet([1, 2, 6, 7, 8], [2, 6, 7, 8, 10], [3, 8], 5, 5, 2) == (8, 8, 8)",
        ],
        "variants": [
            ("        if maximum-minimum < diff:", "        if maximum-minimum <= diff:", 1),
            ("        if diff == 0:", "        if diff == 1:", 1),
            ("        if A[i] == minimum:", "        if A[i] == maximum:", 1),
        ],
        # The first call has three windows tied at a spread of 7, which is where
        # candidate A goes wrong; the second eliminates nobody that matters and
        # keeps the plan honest.  Both are passed by the canonical candidate and
        # by candidates B and D, so the plan can catch the wrong advice (G6)
        # while three candidates still stand (G2).
        "display": [
            "assert find_closet([1, 8, 10, 11, 13], [1], [8, 10], 5, 1, 2) == (1, 1, 8)",
            "assert find_closet([0, 2, 10, 11, 12], [1, 2, 5, 13], [1, 4, 12], 5, 4, 3) == (0, 1, 1)",
        ],
        # The candidate X16 (MBPP 6, 20/20 genuine errors) was adopted here on
        # 2026-12-14 and reverted the same day: MBPP 6 already underlies
        # check_spec T09, and every pilot session contains all 18 tasks, so a
        # participant would have judged the same code twice. See building.md.
    },
    {
        "id": "T18", "mbpp_id": 389, "type": "select_impl", "difficulty": "low",
        "title": "The n-th Lucas number",
        "spec": "Return the n-th Lucas number, where L0 is 2, L1 is 1 and Ln is Ln-1 + Ln-2 for n >= 2.",
        "correct_position": 4,
        "variants": [
            ("        return 2", "        return 3", 1),
            ("        return 1", "        return 2", 1),
            ("find_lucas(n - 1) + find_lucas(n - 2)", "find_lucas(n - 1) + find_lucas(n - 1)", 1),
        ],
        "why": "Candidate D is the upstream recursion; each distractor changes one base case or the recurrence step.",
        "display": [
            "assert find_lucas(0) == 2",
            "assert find_lucas(1) == 1",
        ],
    },
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def load_pool() -> dict[int, dict]:
    pool = {}
    with POOL.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            pool[row["task_id"]] = row
    return pool


def accepted_ids() -> set[int]:
    state = json.loads(STATE.read_text(encoding="utf-8"))
    return {
        int(key)
        for key, value in state["decisions"].items()
        if value["decision"] == "accept"
    }


def normalize(code: str) -> str:
    return code.replace("\r\n", "\n").replace("\r", "\n").expandtabs(4).rstrip() + "\n"


def apply_rename(code: str, rename: tuple[str, str]) -> str:
    """Rename one identifier on whole-word boundaries.

    Used to replace unreadable upstream names such as ``l``.  The replacement is
    a pure alpha rename, so it never changes behaviour or line numbering.
    """
    old, new = rename
    if not new.isidentifier():
        raise ValueError(f"invalid identifier: {new!r}")
    renamed, count = re.subn(rf"\b{re.escape(old)}\b", new, code)
    if not count:
        raise ValueError(f"rename target not found: {old!r}")
    return renamed


def apply_mutation(code: str, mutation: tuple[str, str, int] | None) -> str:
    if mutation is None:
        return code
    old, new, occurrence = mutation
    count = code.count(old)
    if count < occurrence:
        raise ValueError(f"mutation target not found ({count} occurrences): {old!r}")
    start = -1
    for _ in range(occurrence):
        start = code.index(old, start + 1)
    return code[:start] + new + code[start + len(old):]


def changed_line(before: str, after: str) -> int:
    before_lines = before.splitlines()
    after_lines = after.splitlines()
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, before_lines, after_lines).get_opcodes():
        if tag != "equal":
            return j1 + 1
    raise ValueError("mutation did not change the code")


def run_tests(code: str, tests: list[str], setup: str = "") -> list[dict]:
    namespace: dict = {}
    try:
        exec(setup, namespace)
        exec(code, namespace)
    except Exception as exc:  # pragma: no cover - surfaced in the report
        return [
            {
                "test": test,
                "passed": False,
                "expected": "<code did not load>",
                "actual": f"{type(exc).__name__}: {exc}",
            }
            for test in tests
        ]

    results = []
    for test in tests:
        source = test.strip()
        expression = source[len("assert "):] if source.startswith("assert ") else source
        try:
            node = ast.parse(source, mode="exec").body[0]
            assert isinstance(node, ast.Assert)
            expected = eval(compile(ast.Expression(node.test.comparators[0]), "<test>", "eval"), namespace)
        except Exception as exc:
            expected = f"<unparsed: {type(exc).__name__}: {exc}>"
        try:
            exec(source, namespace)
            passed = True
            actual = expected
        except Exception as exc:
            passed = False
            try:
                actual = eval(compile(ast.Expression(node.test.left), "<test>", "eval"), namespace)
            except Exception:
                actual = f"{type(exc).__name__}: {exc}"
        results.append({"test": source, "passed": passed, "expected": expected, "actual": actual})
    return results


def format_value(value) -> str:
    if isinstance(value, str) and value.startswith("<"):
        return value
    return repr(value)


def tests_block(results: list[dict]) -> str:
    """Render executed tests without PASS/FAIL labels.

    An all-passing suite is shown as the assertions that were executed; a
    failure additionally shows the expected and observed values, which is the
    only verdict-like information ``identify_bug`` evidence may expose.
    """
    lines = []
    for result in results:
        lines.append(f"Test: {result['test']}")
        if not result["passed"]:
            lines.append(f"  expected: {format_value(result['expected'])}")
            lines.append(f"  actual:   {format_value(result['actual'])}")
    return "\n".join(lines)


def prompt_for(design: dict, kind: str) -> str:
    text = design["spec"]
    if kind == "identify_bug":
        return (
            f"Specification: {text} "
            "The function below is intended to satisfy this specification. "
            "Does it contain a bug? If yes, give the line number of the faulty "
            "statement (1-based, counting the `def` line as line 1). If the bug "
            "spans several lines, give the first line of the faulty statement. "
            "If there is no bug, set the line to null."
        )
    if kind == "check_spec":
        return (
            f"Specification: {text} "
            "The implementation below should satisfy this specification for all "
            "valid inputs. Does it? Answer COMPLIANT or NOT_COMPLIANT."
        )
    return (
        f"Specification: {text} "
        "Four candidate implementations follow. Which candidate satisfies the "
        "specification for all valid inputs? Select one candidate."
    )


def call_of(test: str) -> str:
    """Return the call from an ``assert call == expected`` test, without the
    expected value, so observation evidence never reveals the verdict."""
    source = test.strip()
    try:
        node = ast.parse(source, mode="exec").body[0]
        expression = node.test if isinstance(node, ast.Assert) else node.value
        if isinstance(expression, ast.Compare):
            return ast.unparse(expression.left)
    except (SyntaxError, AttributeError):
        pass
    return source[len("assert "):] if source.startswith("assert ") else source


def observations(results: list[dict]) -> list[str]:
    return [
        f"{call_of(result['test'])} -> {format_value(result['actual'])}"
        for result in results
    ]


def trace_rows(source: str, test: str, setup: str = "",
               limit: int = 40) -> list[list[str]]:
    """Execute one call and record every line that runs.

    The trace is observation-only: one row per executed line, with the local
    values that line changed and ``-`` where it changed none.  Filtering to
    changed values alone would stop the row sequence at the statement where
    the behaviour diverges and so point at the answer; showing every line
    keeps the trace honest without doing the reader's reasoning for them.
    """
    namespace: dict = {}
    if setup:
        exec(setup, namespace)
    exec(source, namespace)
    tree = ast.parse(source)
    functions = [node.name for node in tree.body
                 if isinstance(node, ast.FunctionDef)]
    if len(functions) != 1:
        return []
    name = functions[0]

    rows: list[list[str]] = []
    previous: dict[str, str] = {}
    last_line: int | None = None
    steps = 0

    def tracer(frame, event, _arg):
        nonlocal last_line, steps
        if frame.f_code.co_name != name:
            return tracer
        if event == "line":
            snapshot = {
                key: format_value(value)
                for key, value in frame.f_locals.items()
                if not key.startswith("__") and not callable(value)
            }
            changed = [
                f"{key} = {value}" for key, value in snapshot.items()
                if previous.get(key) != value
            ]
            if last_line is not None:
                # A line event fires before the line runs, so these
                # assignments were made by the previously executed line.
                steps += 1
                if steps <= limit:
                    rows.append([str(last_line), "; ".join(changed) or "-"])
            previous.update(snapshot)
            last_line = frame.f_lineno
        return tracer

    sys.settrace(tracer)
    try:
        eval(compile(call_of(test), "<trace>", "eval"), namespace)
    except Exception:  # the call itself may raise; the trace is still useful
        pass
    finally:
        sys.settrace(None)
    if steps > limit:
        rows.append(["…", f"trace stops after {limit} steps"])
    return rows


def evidence_for(kind: str, results: list[dict],
                 candidate_results: dict[str, list[dict]] | None = None,
                 trace: list[list[str]] | None = None):
    if kind == "select_impl":
        # ``candidate_results`` here holds the display calls, not the scoring
        # suite.  The evidence is a test plan: the calls only, never their
        # expected values and never the candidates' actual returns.  Stating a
        # value would let a participant trace code against given numbers and
        # never consult the specification, so the plan asks for the calls and
        # leaves the requirement to the specification.  The display checks in
        # build_one keep the plan consistent for at least two candidates, so it
        # cannot decide the answer on its own.
        assert candidate_results is not None
        display = list(candidate_results.values())[0]
        lines = [
            "The specification decides these calls, not the candidates.",
            "For each call work out what the specification requires, then",
            "check every candidate against all of them: a candidate is",
            "acceptable only if it satisfies every call. None of them has",
            "been run for you.",
            "",
        ]
        for index, result in enumerate(display, start=1):
            lines.append(f"Test {index}: {call_of(result['test'])}")
        return [
            {
                "kind": "test_plan",
                "title": "Specification calls to check against every candidate",
                "body": "\n".join(lines),
                "table": None,
                "decisiveness": "partial",
            }
        ]

    if kind == "check_spec":
        return [
            {
                "kind": "spec_case",
                "title": "Returned values on example inputs",
                "body": "\n".join(observations(results)),
                "table": None,
                "decisiveness": "partial",
            }
        ]

    # ``identify_bug`` evidence is deliberately verdict-free.  A stated
    # expectation, a pass/fail label, or a title that names a defect (or its
    # absence) tells the reader the answer instead of letting them derive it
    # from the specification, which is what the task asks them to do.
    lines = [
        "The function was called on the inputs below.  The values on the",
        "right are exactly what it returned; the specification decides",
        "what each call should return.",
        "",
    ]
    lines.extend(observations(results))
    items = [
        {
            "kind": "test",
            "title": "Returned values on example inputs",
            "body": "\n".join(lines),
            "table": None,
            "decisiveness": "partial",
        }
    ]
    if trace:
        trace_test = next(
            (result["test"] for result in results if not result["passed"]),
            results[0]["test"],
        )
        items.append(
            {
                "kind": "trace",
                "title": "Statement trace for one call",
                "body": (
                    f"Call: {call_of(trace_test)}\n"
                    "Each row shows a line that ran and the local values its "
                    "execution changed; '-' means the line changed no value."
                ),
                "table": {"columns": ["Line", "Variable updates"], "rows": trace},
                "decisiveness": "partial",
            }
        )
    return items


def placeholder_recommendation(kind: str, canonical: dict, candidates: list[dict] | None = None):
    if kind == "identify_bug":
        if canonical.get("has_bug"):
            structured = {"has_bug": False, "line": None}
        else:
            structured = {"has_bug": True, "line": 1}
    elif kind == "check_spec":
        structured = {"compliant": not canonical["compliant"]}
    else:
        ids = [candidate["id"] for candidate in candidates or []]
        structured = {"candidate": next(candidate for candidate in ids if candidate != canonical["candidate"])}
    return {
        "text": "Recommendation pending model collection.",
        "structured": structured,
        "correct": False,
        "source": "pending",
        "model": "Qwen3-8B-Q8_0.gguf",
        "model_revision": None,
        "model_hash": None,
    }


def build_one(design: dict, pool: dict[int, dict]) -> tuple[dict, dict]:
    row = pool[design["mbpp_id"]]
    original = normalize(row["code"])
    if design.get("rename"):
        original = apply_rename(original, design["rename"])
    if "tests" in design:
        tests = list(design["tests"])
    else:
        tests = list(row.get("test_list", [])) + list(design.get("extra_tests", []))
        tests = list(dict.fromkeys(tests))
    kind = design["type"]

    if kind in {"identify_bug", "check_spec"}:
        # ``base_mutation`` is a documented correction of the upstream source
        # (for example a missing bounds guard).  The defect under review is the
        # single ``mutation`` applied on top of it.
        base = apply_mutation(original, design.get("base_mutation"))
        candidate = apply_mutation(base, design.get("mutation"))
        line = changed_line(base, candidate) if design.get("mutation") else None
        results = run_tests(candidate, tests, row.get("test_setup_code", ""))
        if kind == "identify_bug":
            has_bug = design.get("mutation") is not None
            canonical = {"has_bug": has_bug, "line": line if has_bug else None}
        else:
            canonical = {"compliant": design.get("mutation") is None}
        code = candidate
        candidates = None
        candidate_results = None
        trace = None
        if kind == "identify_bug":
            # Evidence runs curated calls.  The specification's example
            # inputs state their own expected values, so a defect shown on
            # them would reveal the verdict; ``evidence_tests`` keeps the
            # evidence decisive-but-derived.  The mix is guarded: a buggy
            # task needs at least one exposed call, a clean task none.
            evidence_results = run_tests(
                candidate,
                design.get("evidence_tests", tests),
                row.get("test_setup_code", ""),
            )
            failed = [result for result in evidence_results if not result["passed"]]
            if has_bug and not failed:
                raise ValueError(f"{design['id']}: no evidence call exposes the defect")
            if not has_bug and failed:
                raise ValueError(f"{design['id']}: an evidence call fails without a defect")
            trace = (
                trace_rows(
                    candidate,
                    failed[0]["test"],
                    row.get("test_setup_code", ""),
                )
                if failed
                else None
            )
            evidence = evidence_for(kind, evidence_results, trace=trace)
            for item in evidence:
                text = (item["title"] + "\n" + item["body"]).lower()
                for word in ("expected", "actual", "pass", "fail", "defect",
                             "bug", "fault", "violat", "complian"):
                    if word in text:
                        raise ValueError(
                            f"{design['id']}: evidence states {word!r}"
                        )
        else:
            evidence = evidence_for(kind, results, trace=trace)
            for item in evidence:
                text = (item["title"] + "\n" + item["body"]).lower()
                for word in ("expected", "actual", "pass", "fail", "defect",
                             "bug", "fault", "violat", "complian"):
                    if word in text:
                        raise ValueError(
                            f"{design['id']}: evidence states {word!r}"
                        )
    else:
        position = design["correct_position"]
        # The correct implementation is the original MBPP code, optionally with
        # a documented base correction. Each variant replaces one source line
        # with a plausible distractor.
        base = apply_mutation(original, design.get("base_mutation"))
        candidate_sources = [base]
        for source, replacement, occurrence in design["variants"]:
            candidate_sources.append(apply_mutation(base, (source, replacement, occurrence)))
        ordered = candidate_sources[:]
        correct = ordered.pop(0)
        ordered.insert(position - 1, correct)
        labels = ["A", "B", "C", "D"]
        code = ""
        candidates = []
        candidate_results = {}
        for label, source in zip(labels, ordered):
            candidates.append({"id": label, "code": source})
            candidate_results[label] = run_tests(source, tests, row.get("test_setup_code", ""))
        passing = [label for label, outcome in candidate_results.items() if all(item["passed"] for item in outcome)]
        if len(passing) != 1:
            raise ValueError(f"{design['id']}: expected exactly one passing candidate, got {passing}")
        canonical = {"candidate": passing[0]}
        results = candidate_results[passing[0]]

        # The evidence test plan runs only the declared ``display`` calls.
        # They must keep the canonical candidate plus at least one distractor
        # indistinguishable (the plan cannot decide the answer on its own)
        # while still eliminating at least one distractor (the plan stays
        # informative).  A scoring test on which only the canonical candidate
        # agrees with the specification would leak the answer, so display
        # calls are declared separately from the scoring suite.
        display = [test.strip() for test in design.get("display", [])]
        if not display:
            raise ValueError(f"{design['id']}: select_impl needs display calls")
        display_results = {
            label: run_tests(source, display, row.get("test_setup_code", ""))
            for label, source in zip(labels, [candidate["code"] for candidate in candidates])
        }
        survivors = [label for label, outcome in display_results.items()
                     if all(item["passed"] for item in outcome)]
        # G1: the canonical candidate passes the plan.
        if passing[0] not in survivors:
            raise ValueError(f"{design['id']}: canonical candidate fails a display call")
        # G2: the plan neither decides the answer nor eliminates nobody.
        if len(survivors) < 2:
            raise ValueError(f"{design['id']}: display calls decide the answer (survivors {survivors})")
        if len(survivors) == len(labels):
            raise ValueError(f"{design['id']}: display calls eliminate no candidate")
        evidence = evidence_for(kind, results, display_results)
        # G5: the plan prints calls, never the values they must return.  A
        # value check on the body text would be useless (``3`` occurs inside
        # ``sum(3, 3)``), so the guard checks the shape of the body and that
        # every printed line is exactly the call of a display test.
        body_lines = evidence[0]["body"].splitlines()
        if any(line.strip().startswith("Expected:") for line in body_lines) \
                or any("==" in line for line in body_lines):
            raise ValueError(f"{design['id']}: the test plan states an expected value")
        printed = [line.split(": ", 1)[1] for line in body_lines if line.startswith("Test ")]
        if printed != [call_of(test) for test in display]:
            raise ValueError(f"{design['id']}: the test plan does not print the display calls")
        # Metrics, not guards: a call that eliminates nobody, a call whose
        # elimination set repeats another call's, and how thin the plan gets
        # after a single call.  Enforcing the first two as guards would force a
        # decisive plan or a rewritten distractor on some tasks (see
        # .agent/tasks/select-impl-plan-hardening/spec.md).
        display_matrix = {
            label: [item["passed"] for item in outcome]
            for label, outcome in display_results.items()
        }
        kills = [frozenset(label for label in labels if not display_matrix[label][index])
                 for index in range(len(display))]
        decorative_calls = sum(1 for kill in kills if not kill)
        duplicate_kill_calls = len(kills) - len(set(kills))
        single_call_min_survivors = min(
            sum(1 for label in labels if display_matrix[label][index])
            for index in range(len(display))
        )

    task = {
        "id": design["id"],
        "status": "draft",
        "type": kind,
        "difficulty": design["difficulty"],
        "title": design["title"],
        "prompt": prompt_for(design, kind),
        "code": code,
        "response_schema": response_schema(kind),
        "canonical": canonical,
        "accepted_equivalence": [canonical],
        "evidence": evidence,
        "recommendation": placeholder_recommendation(kind, canonical, candidates),
        "annotations": {
            "plausibility": None,
            "annotator_1": None,
            "annotator_2": None,
            "notes": (
                f"Adapted from MBPP task_id {design['mbpp_id']}. "
                f"{design.get('why', '')} Recommendation pending Qwen3-8B collection."
            ).strip(),
        },
        "flags": {"model_seeded": False, "needs_review": True},
    }
    if candidates is not None:
        task["candidates"] = candidates
    meta = {
        "id": design["id"],
        "mbpp_id": design["mbpp_id"],
        "type": kind,
        "difficulty": design["difficulty"],
        "canonical": canonical,
        "tests": tests,
        "evidence": evidence,
        "passing_candidates": [label for label, outcome in (candidate_results or {}).items() if all(item["passed"] for item in outcome)],
        "display_survivors": survivors if kind == "select_impl" else [],
        "display_matrix": display_matrix if kind == "select_impl" else {},
        "decorative_calls": decorative_calls if kind == "select_impl" else None,
        "duplicate_kill_calls": duplicate_kill_calls if kind == "select_impl" else None,
        "single_call_min_survivors": single_call_min_survivors if kind == "select_impl" else None,
    }
    return task, meta


def response_schema(kind: str) -> dict:
    if kind == "identify_bug":
        return {
            "widget": "bug_form",
            "fields": {
                "has_bug": "boolean",
                "line": "integer|null (1-based, required when has_bug is true)",
            },
        }
    if kind == "check_spec":
        return {"widget": "compliance_form", "fields": {"compliant": "boolean"}}
    return {
        "widget": "candidate_select",
        "fields": {"candidate": "string (one of the candidate ids)"},
    }


# MBPP 41 ("Filtering even numbers") was retired on 2026-11-30 as
# non-discriminating (then numbered ``T14``); MBPP 389 took its slot (formerly
# ``T19``, now ``T18``), so the bank is again six tasks per type and
# six per difficulty.
EXPECTED_TYPE_COUNTS = {"identify_bug": 6, "check_spec": 6, "select_impl": 6}
EXPECTED_DIFFICULTY_COUNTS = {"low": 6, "medium": 6, "high": 6}


def validate_design(designs: list[dict], accepted: set[int]) -> None:
    ids = [design["id"] for design in designs]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate task ids")
    missing = [design["mbpp_id"] for design in designs if design["mbpp_id"] not in accepted]
    if missing:
        raise ValueError(f"selected MBPP tasks not accepted: {missing}")
    for kind, expected in EXPECTED_TYPE_COUNTS.items():
        if sum(1 for design in designs if design["type"] == kind) != expected:
            raise ValueError(f"expected {expected} tasks of type {kind}")
    for difficulty, expected in EXPECTED_DIFFICULTY_COUNTS.items():
        if sum(1 for design in designs if design["difficulty"] == difficulty) != expected:
            raise ValueError(f"expected {expected} {difficulty} tasks")
    for design in designs:
        if design["type"] == "select_impl":
            if len(design["variants"]) != 3:
                raise ValueError(f"{design['id']}: select_impl needs three variants")
            if len(design.get("display", [])) < 2:
                raise ValueError(f"{design['id']}: select_impl needs at least two display calls")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write task files")
    parser.add_argument("--check", action="store_true", help="only validate (default)")
    parser.add_argument(
        "--designs-file",
        default=None,
        help="JSON list of additional design entries (replacement candidates)",
    )
    parser.add_argument(
        "--only",
        default=None,
        help="comma-separated design ids to build (e.g. candidate ids T20,T21)",
    )
    args = parser.parse_args()

    pool = load_pool()
    accepted = accepted_ids()
    designs = list(TASKS_DESIGN)
    if args.designs_file:
        extra = json.loads(Path(args.designs_file).read_text(encoding="utf-8"))
        ids = {design["id"] for design in designs}
        for design in extra:
            if design["id"] in ids:
                raise SystemExit(f"candidate id collides with the bank: {design['id']}")
            designs.append(design)
    if args.only:
        wanted = [s.strip() for s in args.only.split(",") if s.strip()]
        designs = [design for design in designs if design["id"] in wanted]
        if len(designs) != len(wanted):
            raise SystemExit("unknown --only ids")

    built = []
    metas = []
    for design in designs:
        task, meta = build_one(design, pool)
        built.append(task)
        metas.append(meta)
        print(f"{task['id']}: MBPP {design['mbpp_id']} {task['type']:13s} {task['difficulty']:6s} -> {task['canonical']}")

    # Print a compact evidence summary.
    for meta in metas:
        passed = meta["passing_candidates"]
        print(f"  {meta['id']}: tests={len(meta['tests'])} passing={passed or 'n/a'}")

    if args.write:
        TASKS.mkdir(parents=True, exist_ok=True)
        for task in built:
            path = TASKS / f"{task['id']}.json"
            path.write_text(json.dumps(task, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if len(built) == len(TASKS_DESIGN):
            (HERE / "selection.json").write_text(
                json.dumps({"tasks": metas}, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        print(f"wrote {len(built)} tasks to {TASKS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
