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
whose elimination set repeats another's (T15, T16) and a call that eliminates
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
perturbation from `mbpp/perturbations.json`: T05, T13, T15 and T17. They carry
`source: "perturbed_model"` and `flags.model_seeded: true`; exclude them from
the sensitivity analysis.

**Provenance separation:** The bank contains five genuine model errors (T04, T06,
T07, T09, T11 with `source: "model"`) and four synthetic perturbations (T05, T13,
T15, T17 with `source: "perturbed_model"`). The perturbations are not model errors;
they are hand-crafted minimal changes to correct answers. All fifteen samples for
each perturbed task were correct, so no genuine error was available.

**Plausibility-driven swaps (2026-12-23, superseded the same day by «Replacing both
remaining slots» below):** the two blind reviews of the bank
(`annotation.md`) scored two of these perturbations below the retention rule they
apply — an incorrect recommendation is kept only if its mean plausibility is at least
3 and neither rating is below 2. Both were replaced, the replacements scored the same
way again, and both items were rebuilt a second time the same day. The table is the
whole sequence; the numbers sit in the rationales of `mbpp/perturbations.json`.

| Task | First | Rated | Second | Rated | Current | Why the current one can be believed |
| --- | --- | --- | --- | --- | --- | --- |
| `T13` | A: `return str_part + int_part` | 1 and 3 | C: `return sorted(mixed_list)` | 1 and 3 | C: `return sorted(mixed_list, key=str)` | it never raises, it agrees with the specification on the two calls the evidence shows and on the ordinary mixed case, and it fails only where numbers compare as text — `sort_mixed_list([10, 9])` gives `[10, 9]` |
| `T17` | A: `low = mid + 1`, so the last occurrence | 1 and 4 | B: `return mid`, so the last midpoint examined | 1 and 4 | B: `res = 0` as the sentinel | it reads like any other initialisation, keeps every present-value answer right, and is wrong only where `x` is absent — `first([1, 2, 3], 4, 3)` returns 0, not -1 |

The pattern behind the three rounds is worth stating, because the current pair is the
answer to it. Every distractor in these two tasks differs from the correct candidate by
one line, so the more visible the error, the more certainly a careful reader rejects it;
and an error no careful reader can spot is one no careless reader ever rejects. The
rejections all landed on lines that the specification itself contradicts. The current
pair moves the difference to something the specification does not name: an ordering key,
and the value that stands for "not found". Rejecting either now takes a counterexample,
which is what the item is supposed to ask of a participant. Task ids, answer keys and the
nine-correct / nine-incorrect balance did not move through any of it.

`T17` was rebuilt in the same pass: its first call read
`first([1, 2, 3, 4, 5, 6, 6], 6, 6)`, seven elements against a stated length of six,
which an annotator reported («this test does not match the task»). The plan now shows
`first([1, 2, 3], 4, 3)` and `first([1, 2, 3, 4, 5, 6], 6, 6)`, which eliminate B and D
and leave A and C standing — non-decisive, as guard G2 requires, and still catching the
recommendation, as G6 requires. `T13` gained a third call, `sort_mixed_list([10, 9])`,
which eliminates its recommendation while A and B survive; with it the G6 exception that
`validate_plans.py` had recorded for `T13` since 2026-12-13 closed, so
`EXPECTED_EXCEPTIONS` is empty and every `select_impl` plan now passes every guard.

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

**Collecting for `T18` (2026-12-03):** `T18` joined after the frozen archive was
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
    --tasks T18 --samples 15 --temperature 0.7 \
    --chat-template-kwargs '{"enable_thinking": false}'
```

The GGUF on the host is served through a symlink, so `--model-path` cannot hash it
locally and the digest is passed with `--model-hash`; it equals the frozen
`model_hash`. All fifteen answers chose the canonical candidate, which restored the
third correct `select_impl` recommendation and the 6/6/6 split over conditions.

**Replacement attempt:** Replacing the four perturbations with genuine errors is
not possible with the frozen Qwen3-8B snapshot. In the original run at
temperature 0.7 all fifteen samples for T05, T13, T15 and T17 chose the correct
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

**Replacement attempt 3 (2026-12-13/14): harder candidate tasks, partial
failure.** Four new `select_impl` designs were built from the accepted-but-unused
MBPP pool with `build_tasks.py --designs-file` and sampled 20 times each at the
frozen setting (2026-12-13 evening; note `AC6 harder-task candidate trial 1/2`
in `recommendations_extra.jsonl`, kept under their candidate ids `X13`, `X13b`,
`X16`, `X18`):

- `X13` (MBPP 12, sorting rows by sum, stability trap) — 20/20 correct.
- `X13b` (MBPP 38, first even divided by first odd) — 20/20 correct.
- `X16` (MBPP 6, differing at one bit position) — **20/20 genuine errors**: the
  model always chose the distractor counting set bits (`bin(a ^ b).count('1')
  <= 1`), which also accepts equal inputs. Initially declined: MBPP 6 is already
  `T09` (`check_spec`), and the same two functions would then appear twice in
  one six-task session. Superseded by the adoption note below.
- `X18` (MBPP 56, one less than twice the reverse) — **20/20 genuine errors**:
  the model always chose the sign-flipped `2 * rev(n) == n - 1`. Not adopted:
  no valid verification plan exists for that recommendation. The sign-flipped
  candidate is true at no feasible input (brute force to 2e6), so any plan call
  that eliminates it runs at an input where the canonical answer is true — and
  at every such input the two other distractors are false, which eliminates all
  of them at once and violates guard `G2` (a plan must leave at least two
  candidates). A task whose wrong recommendation admits no evidence is useless
  for this study.

Conclusion: genuine model errors exist for the frozen snapshot, but the two
tasks that produced them cannot enter this bank — one by id collision, one by
plan feasibility. The remaining free accepted ids (`41, 117, 188, 227, 230`)
are untried; trying them needs the llama.cpp endpoint again. Selection now
ignores stale records: an answer counts as a genuine incorrect recommendation
only if some record was labelled wrong at sampling time, so designs changed
after sampling cannot smuggle an old correct answer into the incorrect pool.

**Adoption and same-day revert (2026-12-14).** The MBPP 6 id collision looked
avoidable: in `design.json` the base condition of `T09` is 1 and of `T17` is 2,
and base conditions pair tasks within a condition. That reasoning was wrong
for the participant level: every pilot session contains all 18 tasks (six per
condition, shown in one session), so the adopted task would have shown the same
MBPP 6 code twice in one session — once as check_spec `T09`, once as
select_impl `T17` — a repeated stimulus and an obvious duplicate to any
annotator. The adoption was therefore reverted the same day: `T17` carries the
binary-search design MBPP 195 with its perturbation again, `T15` carries the
MBPP 127 multiplication with its perturbation again, and the 20 genuine-error
records stay archived under the candidate id `X16` with a revert note.
MBPP 6 cannot occupy any slot of this bank while `T09` is in it. Perturbations
again cover the four slots `T05`, `T13`, `T15`, `T17`; the design stays in
`candidate_designs.json` as the one known genuine-error task.

**Replacement attempt 4 (2026-12-13/14):** two last slots were probed at the
frozen setting. `X227` (MBPP 227, `min_of_three` with the second branch
`and`-chain mutated to `or` — an attempt to exploit an and/or blind spot as a
genuine `identify_bug` error) was sampled 20 times: **20/20 correct**, the
model localised the defect on every sample. The task then holding the `T15`
slot (the relocated binary-search design) was resampled 30 times at
temperature 1.0: **30/30 correct** (note `AC6 T15 binary-search resample`).
With attempts 1-4 the accepted pool is exhausted for the remaining slots. The
same-day revert of the `T17` adoption, recorded above, returned `T17` to the
binary-search design with its perturbation, so the four documented
perturbations `T05`, `T13`, `T15` and `T17` stand. Corrected 2026-12-16: the
earlier wording of this sentence ("now the only three") described the state
before that revert.

**Replacement attempt 2 (2026-12-13):** the same four tasks were resampled on the
thesis server, 30 samples each at temperature 1.2 and 20 each at temperature 1.5
(200 samples; requests carried the frozen `top_p` 0.8 / `top_k` 20 clamp with
the stated temperatures). `system_fingerprint b1-45b8962` in every response confirms
the same llama.cpp build as the original run. All 200 answers were correct —
across the four tasks the snapshot has now produced 95 samples per task and no
genuine error at any temperature tried. Genuine errors for these four slots
therefore need harder tasks, not more samples; the replacement work proceeds in
the task pool instead (see `../task-audit.md`).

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

## Replacing both remaining slots (2026-12-23)

Three distractors on `T13` and three on `T17` were refused by the plausibility rule of
proposal-v4, the last two by the same rater, each a one-line difference from the correct
candidate. The reading that fits the evidence is that the fault was in the stimuli rather
than in the drawings: every distractor offered differed from the correct candidate at a
point where the specification says the opposite, so a careful reader had only to notice
the contradiction. Both tasks were therefore replaced by different MBPP problems, kept in
the same slots — `T13` keeps `low`, `T17` keeps `high`, the identifiers and the
nine-against-nine balance do not move. MBPP 189 and MBPP 938 were accepted into the pool
through `review.py` first; MBPP 37 and 195 stay accepted but are no longer used.

A **deceptive distractor** agrees with the reference solution on every visible MBPP test
and disagrees elsewhere. Rejecting a recommendation that names one needs a constructed
input: neither a reading of the code nor a check of the calls shown in the evidence
settles it. The measurement was done with a throwaway script that, for a pool entry,
builds distractors from single-line operator edits, generates inputs valid by the task's
own statement — for this pool that means re-filling an integer argument whose tested value
equals the length of a list argument in the same call, because the pool carries array
sizes next to arrays — and keeps an edit that passes every visible test while differing
from the reference on some valid input. Both replacements were chosen from that table, and
every reference value quoted here came from running the pool's own solution.

- `T13` is MBPP 189, the smallest positive integer missing from an array. Candidate A
  reads `if arr[i] != 1:` where the correct candidate B reads `if arr[i] == 1:`. A is
  right on both calls the evidence shows and on 61 of 140 valid probes, and fails whenever
  `1` occurs while some larger positive integer is missing.
- `T17` is MBPP 938, the closest triple from three sorted arrays. Candidate A reads
  `if maximum-minimum <= diff:` where the correct candidate C reads `<`. A is right on the
  shown calls and on 140 of 180 valid probes: it keeps a later triple that ties the best
  spread already seen, so it is wrong only where two triples tie. The specification does
  not say which tie to keep, so rejecting it means arguing for one reading of the
  statement rather than pointing at an error.

Twenty samples of each at the frozen setting, served by the frozen `llama-server` build
`45b8962` on the model file whose digest the bank records, answered correctly forty times
out of forty. Both items therefore keep a documented perturbation rather than a genuine
error: `mbpp/perturbations.json` names candidate A in each and says what it costs.
`validate_plans.py` reports every guard passing on both, the recommendation eliminated by
the displayed calls while three candidates survive them. The `T13` exception carried for
`G6` since 2026-12-13 is gone, and the comment in `validate_plans.py` now says what
closed it.

The first review of the new `T17` asked for exactly this. One reviewer called the advice
correct because the difference between `<` and `<=` decides only which tied triple
survives. The specification was then rewritten to say what the reference implementation
actually does: measured over 180 valid inputs it returns the smallest minimum-range triple
when triples are compared element by element, in every case. Stating the rule makes the
item decidable from the task text and answers the objection there, rather than overruling
the reviewer with a hidden label.
