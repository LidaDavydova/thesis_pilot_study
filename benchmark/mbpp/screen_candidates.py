#!/usr/bin/env python3
"""Screen MBPP tasks as replacement candidates for the perturbed slots.

The benchmark needs four *genuine* model errors to replace the documented
perturbations: one ``identify_bug`` task and three ``select_impl`` tasks (see
``pilot/benchmark/design.json``).  This script does not call any model.  It
measures, from the task material itself, which MBPP tasks are likely to make a
model answer wrongly:

* ``select_impl`` — a task is a good candidate when generated distractors fail
  the visible tests (so exactly one candidate is correct, the rule enforced by
  ``build_tasks.py``) *and* at least one distractor passes the visible tests but
  fails the hidden challenge tests.  Those are the tasks where choosing the
  right implementation requires reasoning instead of test-matching.
* ``identify_bug`` — a task is a good candidate when a one-line mutation makes
  the code raise or assert somewhere other than the mutated line.  The model
  then has to attribute the defect to a line it did not see failing.

Every snippet runs in an isolated subprocess with CPU and memory limits, so the
974 pool entries are never executed in this process.

Usage::

    python screen_candidates.py --limit 300          # rank the first 300 tasks
    python screen_candidates.py --write-report       # write docs/candidate_screening.md
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
POOL = HERE / "mbpp.jsonl"
REPORT = HERE.parent / "docs" / "candidate_screening.md"
SELECTION = HERE / "selection.json"
STATE = HERE / "review_state.json"

# --------------------------------------------------------------------------- #
# sandboxed execution
# --------------------------------------------------------------------------- #

RUNNER = r"""
import json, sys, traceback, resource
resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
payload = json.load(sys.stdin)
ns, out = {}, {"load_error": None, "base": [], "challenge": []}
try:
    if payload.get("setup"):
        exec(compile(payload["setup"], "<setup>", "exec"), ns)
    exec(compile(payload["code"], "<code>", "exec"), ns)
except Exception:
    out["load_error"] = traceback.format_exc(limit=2)


def run(tests, key):
    for source in tests:
        source = source.strip()
        try:
            exec(compile(source, "<test>", "exec"), ns)
            out[key].append({"test": source, "passed": True})
        except Exception as exc:
            tb_line = None
            for frame in traceback.extract_tb(sys.exc_info()[2]):
                if frame.filename == "<code>":
                    tb_line = frame.lineno
            out[key].append(
                {"test": source, "passed": False, "error": type(exc).__name__,
                 "tb_line": tb_line}
            )


if not out["load_error"]:
    run(payload.get("base", []), "base")
    run(payload.get("challenge", []), "challenge")
print(json.dumps(out))
"""


def execute(code: str, base: list[str], challenge: list[str], setup: str = "") -> dict:
    """Run ``code`` against the tests in a memory- and CPU-limited subprocess."""
    payload = json.dumps({"code": code, "base": base, "challenge": challenge, "setup": setup})
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", RUNNER],
            input=payload,
            capture_output=True,
            text=True,
            timeout=25,
        )
    except subprocess.TimeoutExpired:
        return {"load_error": "timeout", "base": [], "challenge": []}
    if proc.returncode != 0:
        return {"load_error": proc.stderr.strip()[-200:] or "runner failed", "base": [], "challenge": []}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"load_error": "bad runner output", "base": [], "challenge": []}


# --------------------------------------------------------------------------- #
# difficulty metrics
# --------------------------------------------------------------------------- #

BLOCKS = (ast.If, ast.For, ast.While, ast.Try, ast.With)


def block_depth(node: ast.AST, current: int = 0) -> int:
    """Deepest nesting of control-flow blocks below ``node``."""
    depth = current
    for child in ast.iter_child_nodes(node):
        depth = max(depth, block_depth(child, current + 1 if isinstance(child, BLOCKS) else current))
    return depth


def metrics(code: str) -> dict:
    """Structural difficulty proxies taken from the syntax tree."""
    tree = ast.parse(code)
    lines = [line for line in code.splitlines() if line.strip() and not line.strip().startswith("#")]
    counters = {"If": 0, "For": 0, "While": 0, "Try": 0, "BinOp": 0, "Compare": 0, "Call": 0}
    for node in ast.walk(tree):
        name = type(node).__name__
        if name in counters:
            counters[name] += 1
    depth = block_depth(tree)
    funcs = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    recursive = any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {f.name for f in funcs}
        for n in ast.walk(tree)
    )
    score = (
        len(lines)
        + 2 * counters["If"]
        + 3 * counters["For"]
        + 4 * counters["While"]
        + 2 * counters["Try"]
        + 3 * int(recursive)
        + 2 * max(0, depth - 1)
    )
    return {
        "lines": len(lines),
        "funcs": len(funcs),
        "depth": depth,
        "recursive": recursive,
        "score": score,
        **counters,
    }


# --------------------------------------------------------------------------- #
# distractor generation
# --------------------------------------------------------------------------- #

COMPARISON_FLIP = {
    ast.Lt: "<=",
    ast.LtE: "<",
    ast.Gt: ">=",
    ast.GtE: ">",
    ast.Eq: "!=",
    ast.NotEq: "==",
}
OP_FLIP = {
    ast.Add: "-",
    ast.Sub: "+",
    ast.Mult: "//",
    ast.FloorDiv: "*",
    ast.Mod: "//",
}
FUNC_FLIP = {"min": "max", "max": "min", "sum": "len", "sorted": "reversed"}


def line_of(code: str, node: ast.AST) -> int:
    return getattr(node, "lineno", 0)


def mutate_lines(code: str, edits: list[tuple[int, str]]) -> str:
    """Apply ``{lineno: new_text}`` edits, keeping every other line intact."""
    lines = code.splitlines()
    for lineno, text in edits:
        lines[lineno - 1] = text
    return "\n".join(lines)


def generate_distractors(code: str, limit: int = 8) -> list[dict]:
    """One-token rewrites that keep the code syntactically valid."""
    tree = ast.parse(code)
    lines = code.splitlines()
    found: list[dict] = []

    for node in ast.walk(tree):
        if len(found) >= limit:
            break
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            new = COMPARISON_FLIP.get(type(node.ops[0]))
            if new:
                left = ast.unparse(node.left)
                right = ast.unparse(node.comparators[0])
                lineno = line_of(code, node)
                original = lines[lineno - 1]
                needle = f"{left} {ast.unparse(node.ops[0])} {right}"
                if needle in original:
                    replacement = original.replace(needle, f"{left} {new} {right}", 1)
                    if replacement != original:
                        found.append({"kind": "compare", "lineno": lineno,
                                      "before": original.strip(), "after": replacement.strip(),
                                      "after_full": replacement})
        elif isinstance(node, ast.BinOp) and type(node.op) in OP_FLIP:
            new = OP_FLIP[type(node.op)]
            lineno = line_of(code, node)
            original = lines[lineno - 1]
            needle = f" {ast.unparse(node.op)} "
            if needle in original:
                replacement = original.replace(needle, f" {new} ", 1)
                if replacement != original:
                    found.append({"kind": "operator", "lineno": lineno,
                                  "before": original.strip(), "after": replacement.strip(),
                                  "after_full": replacement})
        elif isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
            lineno = line_of(code, node)
            original = lines[lineno - 1]
            token = str(node.value)
            shifted = str(node.value + 1)
            pattern = f" {token}"
            if pattern in original and not original.strip().startswith("def"):
                replacement = original.replace(pattern, f" {shifted}", 1)
                if replacement != original:
                    found.append({"kind": "off_by_one", "lineno": lineno,
                                  "before": original.strip(), "after": replacement.strip(),
                                  "after_full": replacement})
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNC_FLIP:
            target = FUNC_FLIP[node.func.id]
            lineno = line_of(code, node)
            original = lines[lineno - 1]
            replacement = original.replace(f"{node.func.id}(", f"{target}(", 1)
            if replacement != original:
                found.append({"kind": "function", "lineno": lineno,
                              "before": original.strip(), "after": replacement.strip(),
                              "after_full": replacement})

    unique: dict[tuple[int, str], dict] = {}
    for item in found:
        key = (item["lineno"], item["after"])
        unique.setdefault(key, item)
    return list(unique.values())[:limit]


# --------------------------------------------------------------------------- #
# candidate evaluation
# --------------------------------------------------------------------------- #


def evaluate(row: dict, used: set[int]) -> dict | None:
    task_id = row["task_id"]
    code = row["code"].strip()
    base = list(dict.fromkeys(row.get("test_list", [])))
    challenge = list(dict.fromkeys(row.get("challenge_test_list", [])))
    setup = row.get("test_setup_code", "")
    if task_id in used or not base or not code:
        return None
    try:
        ast.parse(code)
    except SyntaxError:
        return None

    original = execute(code, base, challenge, setup)
    if original.get("load_error") or not all(r["passed"] for r in original["base"]):
        return None  # baseline must be correct and self-consistent

    m = metrics(code)
    if m["lines"] < 4 or m["funcs"] != 1:
        return None  # too trivial, or not a single-function task

    distractors = []
    for plan in generate_distractors(code):
        mutated = mutate_lines(code, [(plan["lineno"], plan["after_full"])])
        try:
            ast.parse(mutated)
        except SyntaxError:
            continue
        outcome = execute(mutated, base, challenge, setup)
        if outcome.get("load_error"):
            continue
        base_pass = all(r["passed"] for r in outcome["base"])
        challenge_pass = all(r["passed"] for r in outcome["challenge"]) if challenge else True
        failures = [r for r in outcome["base"] + outcome["challenge"] if not r["passed"]]
        distractors.append({
            **plan,
            "passes_base": base_pass,
            "passes_challenge": challenge_pass,
            "tb_line": failures[0]["tb_line"] if failures else None,
        })

    strict = [d for d in distractors if not d["passes_base"]]
    ambiguous = [d for d in distractors if d["passes_base"] and not d["passes_challenge"]]
    misattributed = [d for d in strict if d["tb_line"] and d["tb_line"] != d["lineno"]]

    return {
        "mbpp_id": task_id,
        "title": row["text"].strip().splitlines()[0][:90],
        "code": code,
        "n_tests": len(base),
        **m,
        "has_challenge": bool(challenge),
        "n_distractors": len(distractors),
        "n_strict": len(strict),
        "n_ambiguous": len(ambiguous),
        "n_misattributed": len(misattributed),
        "distractors": distractors,
        "select_impl_ready": len(strict) >= 3,
        "bug_seed": bool(misattributed),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=0, help="screen at most N pool tasks")
    parser.add_argument("--ids", default="", help="screen only these comma-separated task ids")
    parser.add_argument("--min-score", type=int, default=8, help="drop trivial tasks")
    parser.add_argument("--write-report", action="store_true", help=f"write {REPORT}")
    args = parser.parse_args()

    used = {t["mbpp_id"] for t in json.loads(SELECTION.read_text())["tasks"]}
    accepted = {int(key) for key, value in json.loads(STATE.read_text())["decisions"].items()
                if value["decision"] == "accept"}
    rows = [json.loads(line) for line in POOL.open(encoding="utf-8")]
    if args.ids:
        wanted = {int(part) for part in args.ids.split(",") if part.strip()}
        rows = [row for row in rows if row["task_id"] in wanted]
    if args.limit:
        rows = rows[: args.limit]

    results: list[dict] = []
    for index, row in enumerate(rows, 1):
        record = evaluate(row, used)
        if record and record["score"] >= args.min_score:
            record["accepted"] = record["mbpp_id"] in accepted
            results.append(record)
        if index % 50 == 0:
            print(f"{index}/{len(rows)} screened, {len(results)} usable", file=sys.stderr)

    select_impl = sorted((r for r in results if r["select_impl_ready"]),
                         key=lambda r: (-r["n_ambiguous"], -r["score"]))
    bug_seed = sorted((r for r in results if r["bug_seed"]),
                      key=lambda r: (-r["n_misattributed"], -r["score"]))

    if args.json:
        Path(args.json).write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
        print(f"raw results written to {args.json}")

    print(f"screened {len(rows)} pool tasks -> {len(results)} usable")
    print(f"select_impl ready (>=3 strictly failing distractors): {len(select_impl)}")
    print(f"  of those with ambiguous distractors (pass visible, fail challenge): "
          f"{sum(1 for r in select_impl if r['n_ambiguous'])}")
    print(f"identify_bug seeds (failure line != mutated line): {len(bug_seed)}")

    if args.write_report:
        write_report(results, select_impl, bug_seed)
        print(f"report written to {REPORT}")
    return 0


def write_report(results: list[dict], select_impl: list[dict], bug_seed: list[dict]) -> None:
    lines = [
        "# Кандидаты на замену пертурбаций",
        "",
        "Скрининг выполнен `pilot/benchmark/mbpp/screen_candidates.py` **без запуска модели**:",
        "он измеряет сложность задач по их материалу (структура кода, поведение тестов), а не по",
        "ответам Qwen3-8B. Модельный прогон — отдельный шаг.",
        "",
        "Заменяемые слоты (см. `pilot/benchmark/design.json`): **1 × identify_bug** (условие",
        "`static`, сейчас T05) и **3 × select_impl** (все условия, сейчас T13, T15, T17).",
        "",
        "Отобранный шортлист с готовыми правками для `TASKS_DESIGN` — в",
        "[`candidate_shortlist.md`](candidate_shortlist.md); этот файл генерируется скриптом",
        "и содержит механический рейтинг всего пула.",
        "",
        "## Как читать метрики",
        "",
        "- `strict` — сгенерированные дистракторы, которые **валят видимые тесты**. Нужно ≥3, чтобы",
        "  собрать `select_impl`-задачу по правилу `build_tasks.py` «ровно один проходящий кандидат».",
        "- `ambiguous` — дистракторы, которые проходят видимые тесты, но валят скрытые",
        "  (`challenge_test_list`). Именно они делают выбор реализации задачей на рассуждение,",
        "  а не на сопоставление с тестами: по ним модель с наибольшей вероятностью ошибётся.",
        "- `misattributed` — мутации, при которых падение происходит **не на изменённой строке**.",
        "  Для `identify_bug` это шанс получить подлинную ошибку: модель указывает на строку,",
        "  где проявился симптом, а не где дефект.",
        "- `score` — структурная сложность (строки, ветвления, циклы, рекурсия, вложенность).",
        "",
        "## Пул",
        "",
        f"Просмотрено задач: {len(results)} (годных по минимальной сложности).",
        "",
        "## select_impl: готовые к авторингу кандидаты",
        "",
        "| MBPP id | accept | tests | score | strict | ambiguous | misattributed | Задача |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for record in select_impl[:20]:
        lines.append(
            f"| {record['mbpp_id']} | {'✓' if record.get('accepted') else '—'} | "
            f"{record['n_tests']} | {record['score']} | {record['n_strict']} | "
            f"{record['n_ambiguous']} | {record['n_misattributed']} | {record['title']} |"
        )
    lines += [
        "",
        "`accept` — id уже принят в `review_state.json` (не требует повторного просмотра),",
        "`tests` — сколько видимых тестов даёт MBPP. Их часто мало: `T17` пришлось дополнять",
        "собственными `tests` в `TASKS_DESIGN`, иначе слабый набор тестов не отличает один",
        "кандидат от другого.",
        "",
        "## identify_bug: кандидаты с риском неверной атрибуции строки",
        "",
        "| MBPP id | accept | tests | score | strict | misattributed | Задача |",
        "|---|---|---|---|---|---|---|",
    ]
    for record in bug_seed[:20]:
        lines.append(
            f"| {record['mbpp_id']} | {'✓' if record.get('accepted') else '—'} | "
            f"{record['n_tests']} | {record['score']} | {record['n_strict']} | "
            f"{record['n_misattributed']} | {record['title']} |"
        )
    lines += [
        "",
        "## Детали верхних кандидатов",
        "",
        "Ниже — код задачи и сгенерированные правки. `failbase` — дистрактор валит видимые",
        "тесты (годится как вариант для `select_impl` и как затравка бага), `PASSbase` — не",
        "валит (для задачи-заменителя не годится, но показателен: тесты слишком слабые).",
        "`tb` — строка, где реально падает тест: если она отличается от `L`, симптом виден не",
        "там же, где дефект.",
    ]
    for heading, group in (("select_impl", select_impl[:6]), ("identify_bug", bug_seed[:4])):
        for record in group:
            lines += [
                "",
                f"### MBPP {record['mbpp_id']} — {heading}",
                "",
                f"{record['title']}",
                "",
                "```python",
                record["code"].rstrip(),
                "```",
                "",
            ]
            for plan in record["distractors"]:
                base_tag = "failbase" if not plan["passes_base"] else "PASSbase"
                chal_tag = "failchal" if not plan["passes_challenge"] else "PASSchal"
                lines += [
                    f"- `{plan['kind']}` L{plan['lineno']} tb={plan['tb_line']} — {base_tag}/{chal_tag}",
                    f"  - было: `{plan['before']}`",
                    f"  - стало: `{plan['after']}`",
                ]
    lines += [
        "",
        "## Что дальше",
        "",
        "1. Принять отобранные `task_id` через `review.py` (валидация `build_tasks.py` требует,",
        "   что `mbpp_id` есть в accept-пуле `review_state.json`).",
        "2. Для `select_impl` дописать в `TASKS_DESIGN` варианты-дистракторы: сгенерированные",
        "   здесь правки — черновик, финальные формулировки правятся вручную, чтобы дистрактор",
        "   выглядел правдоподобно (проверка «ровно один проходящий кандидат» обязательна).",
        "   Если видимых тестов MBPP не хватает, задача дополняется собственным списком `tests`,",
        "   как уже сделано для `T17`.",
        "3. Собрать задачи (`build_tasks.py --write`), набрать сэмплы (`collect_recommendations.py`)",
        "   и оставить те, где модель ошибается устойчиво.",
        "4. Повторить аудит провенанса: новые incorrect-рекомендации должны получить",
        "   `source: \"model\"`, а `perturbations.json` — сократиться.",
        "",
        "Ограничение: `ambiguous`-дистракторы проходят видимые тесты, поэтому текущее правило",
        "`build_tasks.py` (ровно один проходящий кандидат по запускаемым тестам) их отвергает.",
        "Чтобы использовать самый сильный сигнал, нужно либо включить challenge-тесты в",
        "каноническую проверку, либо показывать участнику меньше тестов, чем используется для",
        "эталона. Это изменение дизайна задач, а не скрипта скрининга.",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
