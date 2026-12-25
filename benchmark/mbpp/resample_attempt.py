#!/usr/bin/env python3
"""Collect extra recommendation samples without touching the frozen archive.

``recommendations_raw.jsonl`` is the frozen provenance archive of the original
collection run.  This driver reuses the same prompt builder, endpoint caller,
parser and correctness check as ``collect_recommendations.py`` but appends to a
separate file, ``recommendations_extra.jsonl``, so an exploratory re-sampling
attempt (more samples, different temperature) never rewrites history.

Usage::

    python3 pilot/benchmark/mbpp/resample_attempt.py \
        --endpoint http://127.0.0.1:18080/v1/chat/completions \
        --model-path /media/data/models/Qwen3-8B-Q8_0.gguf \
        --tasks T05,T13,T15,T17 --samples 30 --temperature 1.0
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from collect_recommendations import (  # noqa: E402
    build_prompt,
    call_endpoint,
    is_correct,
    normalize,
    parse_json_object,
    sha256_file,
)

HERE = Path(__file__).resolve().parent
TASKS = HERE.parent / "tasks"
EXTRA = HERE / "recommendations_extra.jsonl"


def load_tasks(ids: list[str]) -> list[dict]:
    tasks = []
    for task_id in ids:
        path = TASKS / f"{task_id}.json"
        if not path.exists():
            raise SystemExit(f"task file not found: {path}")
        tasks.append(json.loads(path.read_text(encoding="utf-8")))
    return tasks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/v1/chat/completions")
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--model", default="Qwen3-8B-Q8_0.gguf")
    parser.add_argument("--model-path", default=None, help="GGUF path used to compute the hash")
    parser.add_argument("--model-hash", default=None, help="digest to record when the GGUF is not readable locally")
    parser.add_argument("--tasks", required=True, help="comma-separated task ids")
    parser.add_argument("--samples", type=int, default=30)
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--top-p", type=float, default=0.8)
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--timeout", type=float, default=1800)
    parser.add_argument("--out", default=str(EXTRA))
    parser.add_argument("--note", default=None, help="free-form note stored with every record")
    parser.add_argument(
        "--chat-template-kwargs",
        default=None,
        help=(
            "JSON object sent as chat_template_kwargs, e.g. '{\"enable_thinking\": false}'. "
            "A reasoning chat template otherwise answers in its thinking channel and leaves "
            "the content empty, which the frozen samples never did"
        ),
    )
    args = parser.parse_args()

    args.chat_template_kwargs = (
        json.loads(args.chat_template_kwargs) if args.chat_template_kwargs else None
    )

    model_hash = args.model_hash or (sha256_file(Path(args.model_path)) if args.model_path else None)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    incorrect = 0
    total = 0
    with out.open("a", encoding="utf-8") as handle:
        for task in load_tasks([t.strip() for t in args.tasks.split(",") if t.strip()]):
            prompt = build_prompt(task)
            for sample in range(1, args.samples + 1):
                print(f"{task['id']} sample {sample}/{args.samples} ...", flush=True)
                response = call_endpoint(args.endpoint, args.model, prompt, args)
                choice = response["choices"][0]["message"].get("content", "")
                record = {
                    "task_id": task["id"],
                    "type": task["type"],
                    "sample": sample,
                    "model": args.model,
                    "model_hash": model_hash,
                    "temperature": args.temperature,
                    "note": args.note,
                    "prompt": prompt,
                    "response": choice,
                    "raw": response,
                    "structured": None,
                    "correct": None,
                }
                try:
                    answer = normalize(task["type"], parse_json_object(choice))
                    record["structured"] = answer
                    record["correct"] = is_correct(task, answer)
                    if not record["correct"]:
                        incorrect += 1
                except Exception as exc:  # noqa: BLE001 - archive the failure instead of aborting
                    record["parse_error"] = f"{type(exc).__name__}: {exc}"
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                handle.flush()
                total += 1
                print(
                    f"    -> {record['structured']} correct={record['correct']}",
                    flush=True,
                )
    print(f"wrote {total} samples to {out}; incorrect answers: {incorrect}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
