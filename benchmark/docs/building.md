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
reproducible.  The `select_impl` evidence is a `test_plan` built from the
declared `display` calls, never the scoring suite: it lists the calls only — no
expected values, no candidate results — so the participant derives each
requirement from the specification and every behaviour from the code.  The
builder refuses a plan that breaks a guard:

* **G1** the canonical candidate passes every display call;
* **G2** at least two and not all candidates pass the plan, so it neither
  decides the answer nor eliminates nobody;
* **G5** the plan states no expected value (no `Expected:` line, no `==`, and
  each printed line is exactly the call of a display test).

`validate_plans.py` re-checks those guards on the built artifacts, recomputes the
plan independently, and adds **G6**, which needs the frozen recommendation: when
the recommendation is wrong the plan must eliminate it, when it is right the plan
must keep it.  The same script reports the plan metrics stored in
`selection.json` (`display_matrix`, `decorative_calls`, `duplicate_kill_calls`,
`single_call_min_survivors`).  Two metrics are deliberately not guards: a call
whose elimination set repeats another's (T16, T17) and a call that eliminates
nobody (T13) — making them hard would force a decisive plan or a rewritten
distractor.  T13 also fails G6 for a structural reason recorded in
`../task-audit.md` and listed in `validate_plans.py`: no plan of theirs can
eliminate its wrong recommendation and keep a second candidate standing.  The
task is kept as built by owner decision (2026-12-13), so on T13 the evidence
cannot falsify the recommendation.

> `build_tasks.py --write` recreates the task files from scratch, resets
> annotations to `null`, and returns every task to `draft`, so the frozen
> recommendations have to be re-attached afterwards from the archived raw
> samples.  The whole rebuild is reproducible offline:
>
> ```bash
> python3 build_tasks.py --write
> python3 collect_recommendations.py --select-only --include-extra \
>     --allow-perturbation --model qwen3-8b-q8_0 \
>     --model-hash 408b955510e196121c1c375201744783b5c9a43c7956d73fc78df54c66e883d6 --write
> python3 validate_plans.py
> ```
>
> Run it **before** annotating, never mid-review.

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

**Provenance separation:** The bank contains five genuine model errors (T04, T06,
T07, T09, T11 with `source: "model"`) and four synthetic perturbations (T05, T13,
T16, T18 with `source: "perturbed_model"`). The perturbations are not model errors;
they are hand-crafted minimal changes to correct answers. All fifteen samples for
each perturbed task were correct, so no genuine error was available.

**T08 provenance issue:** The raw prompt archived in `recommendations_raw.jsonl`
for T08 contains code without `2 * B[i - 1]` (a non-compliant implementation), but
the current `tasks/T08.json` has code with `2 * B[i - 1]` (compliant). The model's
COMPLIANT answer is correct for the current task, but was collected against a
different code version. T08 was therefore re-collected on 2026-11-27 against the
current task code with the same frozen snapshot: fifteen samples at temperature
0.7, all fifteen answered COMPLIANT, the canonical answer. The new samples are in
`recommendations_extra.jsonl`, so the T08 recommendation is valid for the current
task while its provenance sits in the extra archive rather than the original one.
See `_provenance_issues.T08` in `perturbations.json`.

**T03 re-collection after the `l` → `lst` rename:** Commit `531bec9` renamed the
outer list parameter of T03, so the archived prompt no longer matched
`tasks/T03.json`. Fifteen fresh samples were collected on 2026-11-30 with the same
frozen snapshot and the same sampling settings (temperature 0.7, top_p 0.8, top_k
20, 256 tokens, `/no_think` in the prompt). All fifteen answered line 15, the
canonical answer, so `recommendation.correct` stays `true` and the bank keeps eight
correct and nine incorrect recommendations; `recommendations_selection.json` and
`design.json` needed no change. The new samples are in
`recommendations_extra.jsonl`, and the frozen `recommendations_raw.jsonl` is
untouched. Two serving notes: the current llama.cpp chat template answers in the
thinking channel even with `/no_think`, so thinking was switched off with
`chat_template_kwargs: {"enable_thinking": false}`; and the GGUF lives only on the
serving host, so `--model-path` could not hash it — the digest was computed there
with `sha256sum` and written into the fifteen records by hand.

```bash
python pilot/benchmark/mbpp/resample_attempt.py \
    --endpoint http://127.0.0.1:18129/v1/chat/completions \
    --model qwen3-8b-q8_0 \
    --tasks T03 --samples 15 --temperature 0.7 \
    --chat-template-kwargs '{"enable_thinking": false}'
```

The model was served by `llama-server` from `build-1070-v100` in CPU-only mode
(`CUDA_VISIBLE_DEVICES` empty, flash attention off) on port 18129 of the thesis
server. The GPU paths were not usable: the 8.7 GB Q8 file does not fit the 8 GB
GTX 1070, and a CUDA context in these builds aborts in `cublasCreate_v2` because
`ulimit -l` is 8 MiB, hard. The V100, which the gateway needs, was left alone.

**Collecting for `T19` (2026-12-03):** `T19` joined after the frozen archive was
closed, so its samples went to `recommendations_extra.jsonl` through
`resample_attempt.py`, and the selection reads that file on request with
`--include-extra`. The `qwen3-8b-q8_0` slot registered in `llama-swap` on the
thesis server was not usable: its dispatch points at a deleted build
(`build-1070-v100-moecache/bin/llama-server`), and the copies under
`/mnt/models/build-cuda_llamacpp/` are non-executable stubs. `llama.cpp` commit
`45b8962` was therefore built from source in `~/src/llama.cpp` on the same host
(`-DGGML_CUDA=OFF -DLLAMA_CURL=OFF`) and served CPU-only, matching the frozen
settings:

```bash
ssh -fN -p 3030 -L 18199:127.0.0.1:18199 admin@<thesis-server>
llama-server -m /mnt/raid/llm-cache/qwen3-8b-q8_0/Qwen3-8B-Q8_0.gguf \
    --jinja -fa off -t 16 -c 8192 -b 512 -ub 256 --no-warmup \
    --host 127.0.0.1 --port 18199
python3 pilot/benchmark/mbpp/resample_attempt.py \
    --endpoint http://127.0.0.1:18199/v1/chat/completions \
    --model qwen3-8b-q8_0 \
    --model-hash 408b955510e196121c1c375201744783b5c9a43c7956d73fc78df54c66e883d6 \
    --tasks T19 --samples 15 --temperature 0.7 \
    --chat-template-kwargs '{"enable_thinking": false}'
```

The GGUF on the host is served through a symlink, so `--model-path` cannot hash it
locally and the digest is passed with `--model-hash`; it equals the frozen
`model_hash`. All fifteen answers chose the canonical candidate, which restored the
third correct `select_impl` recommendation and the 6/6/6 split over conditions.

**Replacement attempt:** Replacing the four perturbations with genuine errors is
not possible with the frozen Qwen3-8B snapshot. In the original run at
temperature 0.7 all fifteen samples for T05, T13, T16 and T18 chose the correct
answer, so on 2026-11-27 the attempt was repeated with more samples and a higher
temperature: thirty samples per task at temperature 1.0 (top_p 0.8, top_k 20),
120 samples in total, using a GGUF whose sha256 matches the archive's
`model_hash`. The extra samples were collected by
`pilot/benchmark/mbpp/resample_attempt.py` into `recommendations_extra.jsonl`,
a separate file, so the frozen `recommendations_raw.jsonl` is untouched. All 120
answers were correct, so the four perturbations cannot be replaced within this
task pool. Replacement would require harder MBPP tasks (the remaining accepted
pool entries are plain single-function tasks without candidate variants) or a
weaker model, which would break the frozen-model guarantee. Until then, the
perturbations remain documented synthetic distractors.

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
