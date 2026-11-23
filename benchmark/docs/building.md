# Building the bank

The 18 tasks are generated deterministically from the accepted MBPP review set
and the recommendations are collected from a frozen model — none of it is
hand-authored. This page covers the builder, the recommendation pipeline, the
pool reviewer, and how to add or change tasks. See [`schema.md`](schema.md) for
what a task must contain, and [`annotation.md`](annotation.md) for the review.

## Choosing the code-task set (`mbpp/`)

The current bank uses 18 of the 23 accepted MBPP tasks. The mapping is stored in
`mbpp/selection.json` and in the `annotations.notes` field of each task.
`mbpp/build_tasks.py` is deterministic and can rebuild the bank:

```bash
cd pilot/benchmark/mbpp
python build_tasks.py          # validate mutations and tests
python build_tasks.py --write  # rewrite tasks/ and selection.json
```

Every mutation is declared in `build_tasks.py` with a reason. The builder
executes the original MBPP tests against every generated implementation,
computes the canonical answer, and refuses to write a task set unless every
`select_impl` has exactly one passing candidate and every bug/non-compliance is
reproducible.

> `build_tasks.py --write` recreates the task files from scratch, resets
> annotations to `null`, and returns every task to `draft`. Run it **before**
> annotating, never mid-review.

## Collecting recommendations

Recommendations are **not hand-authored**. The bank was collected from the
frozen local `Qwen3-8B-Q8_0.gguf` snapshot through the `llm-manager` gateway
(model id `qwen3-8b-q8_0`). Fifteen samples were collected per task. The raw
outputs, prompts and model hash are archived in
`mbpp/recommendations_raw.jsonl`; the selected answer per task is in
`mbpp/recommendations_selection.json`. `recommendation.correct` is analysis-only:
the API must never expose it to the participant-facing application or the policy
module.

The collection follows proposal-v4 §4:

- thinking disabled with `/no_think`;
- temperature 0.7, top_p 0.8, top_k 20, max 256 tokens, frequency penalty 0;
- fifteen samples per task, parsed into the task's canonical response space;
- one recommendation selected per task so that the bank has nine correct and
  nine incorrect recommendations, three of each per task type;
- raw outputs, prompt text, model name and model SHA-256 archived;
- `design.json` rewritten so each condition has one correct and one incorrect
  recommendation of each type.

The model supplied enough incorrect answers for `identify_bug` (T04, T06) and
`check_spec` (T07, T09, T11), but not for all `select_impl` tasks and not for a
third `identify_bug` task. Four tasks therefore use a documented minimal
perturbation from `mbpp/perturbations.json`: T05, T13, T16 and T18. They carry
`source: "perturbed_model"` and `flags.model_seeded: true`; exclude them from
the sensitivity analysis.

```bash
cd pilot/benchmark/mbpp
python collect_recommendations.py --dry-run           # inspect prompts, no model
python collect_recommendations.py \
    --endpoint http://127.0.0.1:8010/v1/chat/completions \
    --model qwen3-8b-q8_0 \
    --model-path /media/data/models/Qwen3-8B-Q8_0.gguf \
    --samples 15 --write
python collect_recommendations.py --select-only --allow-perturbation --write
```

## Reviewing the MBPP pool (`mbpp/review.py`)

`mbpp/review.py` remains the terminal reviewer for the pool:

```bash
cd pilot/benchmark/mbpp
python review.py                 # resume the interactive review
python review.py --filter pending
python review.py --search heapq  # only tasks whose text/code contains a term
python review.py --list          # one-line overview of the whole pool
python review.py --stats         # accepted / rejected / pending counters
python review.py --export selected.jsonl
python review.py --export-md selected.md
```

Each screen shows the prompt, the code with 1-based line numbers, and every
test. Keys: `a` accept, `r` reject, `u` undo, `j`/`k` next/previous task,
`space` next page, `g` go to id, `/` search, `f` cycle filter
(all/pending/accepted/rejected), `e` edit a note, `q` quit. Decisions are
written to `review_state.json` (resumable; the cursor is saved too), notes
travel with the export, and `--export` writes the accepted tasks as a JSONL
subset in the original MBPP format.

## Adding or changing tasks

1. Add or edit the corresponding entry in `mbpp/build_tasks.py`.
2. Run `python build_tasks.py`; fix any mutation that does not fail the tests.
3. Run `python build_tasks.py --write` to regenerate the task files and
   `selection.json`.
4. Run the collection script to refresh recommendations and `design.json`.
5. Set `status` to `ready` only after the two-annotator check; leave
   `flags.needs_review` true until then.

Validate all task files with:

```bash
python -m pilot.app.seed --check-only
```
