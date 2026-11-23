# Pilot benchmark

This directory holds the fixed task bank used by the experimental prototype.
The bank contains 18 tasks (`T01`–`T18`), six per task type and six per
difficulty level. Each task is adapted from an accepted task in the MBPP review
set, with a documented one-line mutation where the task needs a bug or a
non-compliant implementation. All tasks are in `draft` status until the
two-annotator check and the Qwen recommendation freeze are completed.

The previous hand-authored bank and the six dry-run samples have been removed;
only the current `tasks/` bank is kept.

## Documentation

Detailed documentation lives in [`docs/`](docs/):

- [`docs/annotation.md`](docs/annotation.md) — running the web annotator, what to
  judge, how completion and the two-annotator merge (`--stats` / `--apply`) work.
- [`docs/building.md`](docs/building.md) — building the bank, collecting
  recommendations, the MBPP pool reviewer, and adding or changing tasks.
- [`docs/schema.md`](docs/schema.md) — task types, response spaces, scoring,
  evidence and condition balance.

Related plans: [`benchmark-18-plan.md`](benchmark-18-plan.md) (composition and
balance), [`task-audit.md`](task-audit.md) (task audit and condition
assignment), and [`mbpp/TASKS.md`](mbpp/TASKS.md) (open items for the `mbpp`
tooling).

## Quickstart

```bash
# build the task bank (deterministic)
cd pilot/benchmark/mbpp && python build_tasks.py --write

# collect recommendations from the frozen model  -> docs/building.md

# run the blind two-annotator review (from the repo root)  -> docs/annotation.md
streamlit run pilot/benchmark/mbpp/annotator_app.py

# merge the two reviews and promote to ready
cd pilot/benchmark/mbpp && python annotate.py --apply --write
```

## Files

```
schema.json                  JSON schema for one task
design.json                  base task-to-condition assignment and rotation settings
tasks/T01.json ... T18       one file per task
docs/                        detailed documentation (annotation, building, schema)
benchmark-18-plan.md         composition, balance, and condition assignment
task-audit.md                task audit and condition assignment
mbpp/build_tasks.py          deterministic MBPP-to-benchmark builder
mbpp/collect_recommendations.py  Qwen collection, scoring, selection, design update
mbpp/annotator_app.py        web annotator for the blind two-annotator review
mbpp/annotate.py             shared data and merge layer (--stats, --apply)
mbpp/review.py               terminal reviewer for the MBPP pool
mbpp/annotations/            per-annotator state files (local until merge, not tracked)
mbpp/recommendations_raw.jsonl   archived model samples (created at collection time)
mbpp/recommendations_selection.json  selected recommendation per task (created at collection time)
mbpp/mbpp.jsonl              full MBPP pool
mbpp/review_state.json       accepted/rejected MBPP review decisions
mbpp/selection.json          provenance for the current 18 tasks
```
