# Pilot benchmark

This directory holds the fixed task bank used by the experimental prototype.
The bank contains 18 tasks (`T01`–`T18`, eighteen in all; ids renumbered
gap-free on 2026-12-25; the MBPP 41 task retired on 2026-11-30 holds no id),
six per task type and six per difficulty
level. Each task is adapted from an accepted task in the MBPP review set, with a
documented one-line mutation where the task needs a bug or a non-compliant
implementation. The Qwen recommendation freeze is complete (fourteen model
recommendations, four documented perturbations); every task is still `draft`
until the two-annotator merge promotes it to `ready`.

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
balance) and [`task-audit.md`](task-audit.md) (task audit and condition
assignment). The `mbpp` tooling itself is documented in
[`docs/building.md`](docs/building.md).

## Quickstart

```bash
# check the bank without writing anything: builder guards, then the plan guards
cd pilot/benchmark/mbpp && python build_tasks.py && python validate_plans.py

# rebuild the task files.  This resets annotations to null, replaces every
# recommendation with a placeholder and returns every task to `draft`, so the
# frozen recommendations must be re-attached in the same step:
cd pilot/benchmark/mbpp && python build_tasks.py --write
python collect_recommendations.py --select-only --include-extra --allow-perturbation \
  --model qwen3-8b-q8_0 \
  --model-hash 408b955510e196121c1c375201744783b5c9a43c7956d73fc78df54c66e883d6 --write
python validate_plans.py

# run the blind two-annotator review (from the repo root)  -> docs/annotation.md
streamlit run pilot/benchmark/mbpp/annotator_app.py

# merge the two reviews and promote to ready
cd pilot/benchmark/mbpp && python annotate.py --apply --write
```

Run the rebuild only **before** an annotation round starts, and never with
`--model`/`--model-hash` omitted: the flags are the recommendation provenance.
`docs/building.md` keeps the same command with its explanation.

## Files

```
schema.json                  JSON schema for one task
design.json                  base task-to-condition assignment and rotation settings
tasks/T01..T18.json         one file per task (eighteen, gap-free ids)
docs/                        detailed documentation (annotation, building, schema)
benchmark-18-plan.md         composition, balance, and condition assignment
task-audit.md                task audit and condition assignment
mbpp/build_tasks.py          deterministic MBPP-to-benchmark builder
mbpp/collect_recommendations.py  Qwen collection, scoring, selection, design update
mbpp/validate_plans.py     guard check over the built bank (G1, G2, G5, G6)
mbpp/perturbations.json    the documented incorrect recommendations
mbpp/recommendations_extra.jsonl  additional archived samples (--include-extra)
mbpp/screen_candidates.py  authoring helper
mbpp/resample_attempt.py   authoring helper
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
