# Benchmark audit: 18-task bank

> **Historical note:** this audit applies to the previous hand-authored bank,
> which has since been removed. The current `tasks/` bank is adapted from the
> accepted MBPP review set; see `README.md` and `benchmark-18-plan.md`.

**Date:** 7 November 2026  
**Scope:** `pilot/benchmark/tasks/T01.json`–`T17.json`, `design.json`,
`benchmark-spec.md`, `benchmark-18-plan.md`, and the Qwen3-8B collection report.  
**Verdict:** the task content is mostly sound, but the bank is **not ready for the
formal pilot**. Four issues are blocking; the largest is a design confound, not a
typo.

## 1. What was checked

- Structural validity and balance (18 tasks, 6 per type, 9 correct / 9 incorrect,
  6 low / 6 medium / 6 high).
- Every canonical answer, and every recommendation correctness label against
  `accepted_equivalence`.
- Every evidence claim that can be executed, by running the task code and all
  `select_impl` candidates on the stated inputs.
- Task-to-condition assignment in `design.json`, including the three rotations.
- Consistency between the task files and the two benchmark documents.

Automated checks confirmed:

- all 18 recommendation labels agree with `accepted_equivalence`;
- composition is 6/6/6 by type, 3/3 correct/incorrect per type, 9/9 overall;
- difficulty is 6 low / 6 medium / 6 high;
- all executed evidence matches the file **except T13's second row**.

## 2. Blocking issues

### B1. No task is runnable (`status: draft`)

All 18 tasks have `"status": "draft"`, `flags.needs_review: true`, and empty
`annotations`. `python -m pilot.app.seed --check-only` therefore fails with:

```text
BenchmarkError: No ready tasks found in the benchmark
```

The prototype cannot run the pilot until the annotation and sign-off step is
done. This is a process blocker, not a content bug.

### B2. T13 contains a mathematically false evidence row

T13 (`check_spec`, condition `(xs[i] + xs[j]) % 9 == (j - i) % 9`) claims:

| input | expected | actual |
|---|---|---|
| `[9, 9, 9]` | 2 | 2 |

The code returns **0**. For every pair the sum is 18, so `18 % 9 == 0`, while
the distance is 1 or 2, so the remainder is 1 or 2. No pair matches. The first
row (`[9, 1]` → 1) is correct. A false "expected" value in verification evidence
is a fatal benchmark defect: it can teach participants the wrong rule.

### B3. T09 has an ambiguous canonical line

T09's root cause is line 4 (`for j in range(len(xs))`), but line 5
(`if i != j ...`) is a defensible contributing line: it is the guard that fails
to prevent double counting. The file accepts only line 4, and the frozen
recommendation says line 5, which is therefore scored as **incorrect**. The
LLM report acknowledges this choice, but a novice or a second annotator can
reasonably disagree. Either accept `{4, 5}` (and replace the incorrect
recommendation slot) or rewrite the task so the bug is localised to one line.

### B4. Task families are confounded with condition (the main design problem)

The 18 tasks are not 18 independent problems. They are **seven underlying
problem families**, each repeated across task types:

| Family | Core problem | Tasks |
|---|---|---|
| F1 | `count_pairs(xs, m, b)`: sum divisible by `m`, at least one `> b` | T01, T05, T15 |
| F2 | `best_pair(xs, k)`: maximum sum at distance `>= k` | T03, T04, T11 |
| F3 | `count_pairs(xs)`: product divisible by 26 | T02, T09, T14 |
| F4 | `count_pairs(xs)`: product ends with exactly two zeros | T06, T14 |
| F5 | `solve(pairs)`: choose one per pair, sum not divisible by 3 | T07, T12, T16 |
| F6 | `count_subarrays(xs, k)`: contiguous sum divisible by `k` | T08 |
| F7 | `solve(triples, k)`: choose one per triple, sum not divisible by `k` | T10, T17 |

Consequences:

1. **Each participant sees the same problem up to three times.** Task random
   intercepts do not remove this: the repeats have different task IDs, so the
   model treats them as independent even though they share content and answer.
2. **Within a participant, some families sit entirely in one condition.** In the
   base assignment:
   - F5 (T07, T12, T16) is **entirely static**;
   - F7 (T10, T17) is **entirely adaptive**;
   - F2 (T03, T04) and F3 (T02, T14) each have **two tasks in `none`**.
   Rotations move whole families together, so this is not repaired by rotation
   within a participant. Across participants it averages out, but with about ten
   participants per rotation the condition contrast is partly a family contrast.
3. **Learning transfers between trials.** Once a participant has solved
   `best_pair` once, the identify/check/select variants are no longer independent
   observations. This inflates accuracy and shortens decision time in whichever
   condition is seen later.

A clean fix exists without writing 18 unrelated tasks: make the family a
**crossed factor** (6 families × 3 task types), and assign the three typed
variants of each family to the three different conditions. Then every
participant sees every family in every condition, so family content cannot be
confounded with condition, and condition contrasts are estimated within family.

## 3. Major issues

### M1. Four of nine incorrect recommendations are artificial

`T05`, `T13`, `T15` and `T17` are `source: "perturbed_model"` (ids corrected
2026-12-16; the earlier list predated the `T15` and `T17` relocations); all
three `select_impl` incorrect recommendations are perturbations, plus one
`identify_bug`. The proposal permits this, but the
sensitivity analysis that excludes them leaves **14 tasks and only 5 incorrect
recommendations**. In practice the `select_impl` incorrect arm would test
reactions to hand-made advice, not to model advice. Collect additional samples
for the three `select_impl` slots (and one `check_spec`) as recommended in
`llm_recommendations_report.md` §10, or accept the limitation explicitly.

### M2. No archived model hash or revision

Every task has `model_hash: null` and `model_revision: null`. The proposal
promises an archived artifact hash. Fill both for all model-sourced and
perturbed items, and record the exact prompt and generation parameters.

### M3. Documentation disagrees with the task files

`benchmark-spec.md` §2.2 lists different difficulties and base conditions:

| Task | `benchmark-spec.md` | Task file / `design.json` |
|---|---|---|
| T06 | high | medium |
| T15 | medium | low |
| T17 | low | high |

It also lists T09 as adaptive and T11 as `none`, while `design.json` puts T09
in adaptive and T11 in `none` (this part agrees), but the whole table must be
regenerated from the files, not maintained by hand. `benchmark-spec.md` §7 also
refers to `accepted_equivalence.lines`, while the actual schema is a list of
full answer objects. Fix the documents or generate the tables from JSON.

### M4. Evidence decisiveness is skewed and inconsistently defined

Roughly 11 of 18 evidence blocks are marked `decisive`; all `select_impl`
evidence is a fully decisive execution table. If most verification artifacts
determine the answer outright, the adaptive-versus-static contrast measures
compliance with an answer key rather than the effort of verification. Also, a
single failing test is decisive for "there is a bug" but **not** for "the bug is
on line 5". Define decisiveness explicitly:

- `decisive`: the artifact alone determines the full canonical response,
  including the line for `identify_bug`;
- `partial`: the artifact supports the answer but does not determine it.

Then re-score all 18 evidence blocks and report the distribution. Aim for a
deliberate mix, not an accident.

> **Update (resolved for `select_impl`).** The evidence is a `test_plan` of
> declared `display` calls with **no expected values** and no candidate results:
> printing the value let a participant trace code against given numbers without
> consulting the specification. The builder rejects a plan that decides the
> answer, eliminates nobody, or states a value, and `validate_plans.py` also
> checks that a wrong recommendation is eliminated. Participants still face two
> consistent candidates (T14-T18) and `decisiveness: partial` is accurate.
> **Accepted exception, T13 (owner decision, 2026-12-13):** its distractors
> cannot host non-decisive evidence — A (`str + int`) fails exactly the
> mixed-type calls, and every mixed-type call also fails C (`sorted` raises
> `TypeError` on a mixed list) and D (drops the strings), while a single-type
> call eliminates at most D. Any plan that eliminates the wrong recommendation A
> therefore leaves only the canonical candidate, so T13 fails the "a wrong
> recommendation must be catchable" guard. Replacing a distractor would fix it
> and was declined: T13 stays as built. The consequence is recorded rather than
> removed — on T13 the evidence cannot falsify the recommendation, so in the
> analysis treat it separately from the five tasks where it can. The remaining
> re-scoring (line-level `identify_bug` judgements) is still open.

### M5. Recommendation text is authored, not raw model output

The `structured` answers are frozen model outputs, but the participant-facing
`text` is written by the researcher. That is acceptable, but it must be
documented: the study tests reactions to a rendered recommendation, not to the
model's exact wording. Add a `render_rule` or a note in `annotations`, and keep
the raw output alongside it.

## 4. Minor issues

- **T14 title** says "At least two trailing zeros"; the specification says
  "exactly two". The title is metadata, but it should match the spec.
- **T03 evidence** row 2 (`[5, 1, 4], k=2`) is passed by both A and B, so it does
  not discriminate; row 1 does. Add one more discriminating row if space allows.
- **T17 evidence** row 2 (`[(10, 6, 5)], k=5`) is passed by both A and B; row 1
  discriminates. Same note.
- **T13 recommendation text** says the specification "allows an element to be
  paired with itself", while the prompt says `i < j` (distinct elements). This is
  not a plausible novice misconception; replace it even if T13 is rewritten.
- **T07/T10 evidence** demonstrates wrong output but does not localise the line;
  under the stricter definition in M4 these are `partial`, not `decisive`.
- **No task-level accuracy pilot data exists yet**, so difficulty labels are
  author judgements, not empirical. Keep them descriptive and do not use them in
  the confirmatory model (the proposal already says this).

## 5. Proposed 6-family × 3-type design

Rewrite two tasks so that six families each have exactly one `identify_bug`,
one `check_spec`, and one `select_impl` variant:

- **T08** becomes the `identify_bug` variant of the "exactly two trailing
  zeros" family (replacing the subarray task).
- **T13** becomes the `check_spec` variant of the "choose from triples"
  family (replacing the mod-9 task; its current evidence is already broken).

The six families are then F1, F2, F3, F4, F5, F7. Assign the three typed
variants of each family to the three conditions with the following Latin
square (`none / static / adaptive`):

| Family | `none` | `static` | `adaptive` |
|---|---|---|---|
| F1 `count_pairs(m,b)` | T01 I (correct) | T05 C (incorrect) | T15 S (correct) |
| F2 `best_pair` | T04 I (incorrect) | T03 S (correct) | T11 C (correct) |
| F3 product ÷ 26 | T02 C (incorrect) | T09 I (incorrect) | T14 S (incorrect) |
| F4 two trailing zeros | T06 S (correct) | T14 C (correct) | T08 I (incorrect) |
| F5 pairs not ÷ 3 | T12 C (correct) | T16 S (incorrect) | T07 I (correct) |
| F6 triples not ÷ k | T17 S (incorrect) | T10 I (correct) | T13 C (incorrect) |

Check of the resulting design:

- each condition: 6 tasks, 2 per task type, 3 correct / 3 incorrect, and one
  correct + one incorrect per type;
- each family: exactly one task in each condition;
- overall: 9 correct / 9 incorrect, 6 per type, 6/6/6 difficulty (re-check
  T08/T13 after rewriting).

Under this assignment, **family is crossed with condition**: every participant
sees every family in every condition. Add `family` as a fixed effect in a
sensitivity model (six levels; not a random effect with so few levels) and keep
`task` as the random intercept. Repetition still exists — each family is seen
three times, once per type — but it can no longer bias the condition contrast,
and the practice effect is spread evenly across conditions.

If you prefer no repetition at all, the alternative is 18 genuinely distinct
problems. That is cleaner for independence but requires authoring and validating
12 new tasks; the 6-family design reuses the existing content and is the
pragmatic choice for this thesis.

## 6. Fix list before the formal pilot

| Priority | Action | Owner | Done |
|---|---|---|---|
| Blocking | Rewrite T13 evidence; replace its false `[9,9,9]` row — closed by the rebuild, not by an edit: the hand-authored bank this audit describes was replaced by the MBPP-adapted one, where T13 is `select_impl` with a value-free `test_plan` and no table at all. Separate, newer matter: that T13 fails `G6` (no plan of its can eliminate its wrong recommendation and keep a second candidate) is an accepted exception of 2026-12-13, see §3 M4 and `validate_plans.py` | | [x] |
| Blocking | Resolve T09 line 4 vs 5; update `accepted_equivalence` or task | | [ ] |
| Blocking | Rewrite T08 as F4 `identify_bug`; T13 as F6 `check_spec` | | [ ] |
| Blocking | Replace `design.json` with the 6-family Latin square above | | [ ] |
| Blocking | Two annotators: correctness + plausibility (5-point), Cohen's κ | | [ ] |
| Blocking | Set `status: ready`, `flags.needs_review: false`; seed check passes | | [ ] |
| Major | Collect natural incorrect recs for `select_impl`; or document limitation | | [ ] |
| Major | Fill `model_hash` / `model_revision` / raw output for all items | | [ ] |
| Major | Regenerate `benchmark-spec.md` tables from JSON | | [ ] |
| Major | Define and re-score `decisiveness`; report distribution | | [ ] |
| Minor | Fix T14 title; strengthen T03/T17 evidence rows | | [ ] |
| Minor | Document that recommendation `text` is a researcher rendering | | [ ] |

After these changes, rerun:

```bash
python -m pilot.app.seed --check-only
python -m pilot.analysis.synthetic --out pilot/data/synthetic.csv
python -m pilot.analysis.report --input pilot/data/synthetic.csv \
  --out-dir pilot/data/report-synthetic --n-sim 100
```

The benchmark is frozen only when the seed check passes, the annotation record
is complete, and the design file reproduces the balance table.

## 7. Addendum: the bank on 2026-12-03

Dated note, not a re-audit. The findings above keep their 7 November verdict; only
the ones named here are affected by what changed since.

- **Bank size.** The MBPP 41 task (then numbered `T14`) was retired on 2026-11-30 as non-discriminating, which left
  17 tasks with an unpaired `select_impl` cell. `T18` (MBPP 389, "The n-th Lucas
  number", `select_impl`, low, correct recommendation chosen from fifteen samples of
  the frozen Qwen3-8B snapshot, archived in `mbpp/recommendations_extra.jsonl`) was
  added on 2026-12-03. The bank is 18 again: six tasks per type, six per difficulty,
  nine correct against nine incorrect recommendations.
- **§5 as written cannot be adopted.** Its `F4` `static` cell named `T14`, and `T18`
  is a new family with no typed siblings, so no six-family × three-type square
  exists over the current bank without retyping tasks. `design.json` never
  implemented §5: it pairs one correct and one incorrect recommendation per type in
  each condition (`none`: T01+T04, T08+T07, T14+T13; `static`: T02+T05, T10+T09,
  T16+T15; `adaptive`: T03+T06, T12+T11, T18+T17). Whether family is still
  confounded with condition (§2, B4) was not re-checked here, and cannot be until the
  task files carry a `family` field.
- **§2 B1 stands.** All 18 tasks are `draft` with `flags.needs_review: true`; `T18`
  enters the same two-annotator check as the rest.
- **§3 M2 is closed** for what this audit asked for. Every recommendation records
  `model` and `model_hash`, and the raw model outputs are archived in
  `mbpp/recommendations_raw.jsonl` and `mbpp/recommendations_extra.jsonl`. The
  snapshot digest is `408b955510e196121c1c375201744783b5c9a43c7956d73fc78df54c66e883d6`.
  This closure was restated on 2026-12-16: a later `--select-only` run without
  `--model-hash` had rewritten `model_hash` to null in all 18 task files and in
  `mbpp/recommendations_selection.json`, so the digest was recomputed from the
  on-disk GGUF and written back, with `model` and the sampling settings
  untouched. Treat M2 as closed only from that date.
  `model_revision` stays null: the snapshot is pinned by digest, not by a revision.
- **§3 M1 stands.** Four incorrect recommendations are still model-seeded —
  `T05`, `T13`, `T15`, `T17` — and documented in `mbpp/perturbations.json`.
  Replacement attempts 1-4 produced no admissible genuine error: the only
  tasks where the frozen snapshot genuinely errs either admit no verification
  plan or duplicate a bank id (`docs/building.md`); a 2026-12-14 adoption of
  the MBPP 6 task as `T17` was reverted the same day because every session
  contains all 18 tasks and `T09` already uses that id.
  `mbpp/candidate_designs.json` records the tried harder-task candidates.
- **§3 M5 stands.** `recommendation.text` is still a researcher rendering of the
  parsed answer (`render_text` in `mbpp/collect_recommendations.py`);
  `recommendation.structured` is what the model returned.
- The §6 fix list still applies, now to all 18 tasks, except the T13 evidence
  row: closed 2026-12-13, its residual `G6` failure is an accepted exception.

## 8. Addendum: the two blind reviews of 2026-12-22/23

Dated note on the first two-annotator pass over the bank, in the manner of §7. It
reopens nothing from 7 November except where named.

- **The pass happened.** Two annotators, coded `r1` and `r2`, each completed all
  18 tasks in `mbpp/annotator_app.py`. Their state files,
  `mbpp/annotations/annotation_r1.json` and `annotation_r2.json`, are committed.
  `annotate.py --apply --dry-run` reports Cohen's kappa of 0.889 between the two
  verdicts. The merge is **not** applied: four findings block it, and this note is
  where each is settled.
- **Anonymised on 23 December.** The reviewers were first recorded under working
  pseudonyms; both generations of their files now carry only the codes `r1` and `r2`,
  and nothing in the repository ties a code to a person. The first pass, which rates
  the material as it stood before the fixes below and holds both notes quoted here, is
  kept as `mbpp/annotations/archive/annotation_r1_pass1.json` and
  `annotation_r2_pass1.json`; the live files hold the re-rated second pass. Which code
  belongs to which reviewer is written down outside the repository. The history was
  rewritten on the same day, so the working pseudonyms no longer sit in any commit;
  commit hashes written before 23 December do not resolve, which is why this section
  quotes none.
- **T04 — annotator error, label kept.** `r2` called the recommendation correct;
  the hidden label says incorrect. The specification asks for the maximum, over
  substrings, of (zeros − ones). Line 5 adds `1` when the character is `'1'` and `-1`
  otherwise, so the sign is inverted, and the faulty statement begins at line 5 — which
  is what `canonical` records and what `r1` wrote in a note («The bug is on line 5, not
  line 6.»). The label stands. The merge will need `--force`, and this bullet is the
  documented note the tool asks for.
- **T08 — the prompt was ambiguous; fixed.** `r2` answered `task_clear: no` and
  asked why `count_ways(3)` returns 0. The specification never said what happens when
  no tiling exists, which is every odd `n`. `build_tasks.py` now says so: "Return 0 when
  no tiling exists, which is the case for every odd n." The implementation, the
  `compliant: true` key and the COMPLIANT recommendation are unchanged.
- **T13 and T17 — the wrong recommendations were not plausible; replaced.** Both are
  model-seeded perturbations and both failed the retention rule recorded in
  `docs/annotation.md` (mean plausibility at least 3, no rating below 2): T13's
  *Candidate A* scored 1 and 3, T17's *Candidate A* scored 1 and 4. A beginner sees both
  mistakes at once, so neither item would have measured anything. The perturbations
  moved to other distractors of the same tasks — T13 to C, T17 to B. `docs/building.md`
  explains the choice and `mbpp/perturbations.json` carries the numbers. Task ids,
  answer keys and the nine-against-nine balance did not move.
- **T17 — a second, real defect, in the evidence.** `r1` answered `evidence_ok: no`:
  the first call of the plan was `first([1, 2, 3, 4, 5, 6, 6], 6, 6)`, seven elements
  against a stated `n = 6`, while the task says `n` is the length of the array. The plan
  was rebuilt around the new recommendation, which must stay catchable by the evidence
  (guard G6): it now shows `first([1, 2, 3], 4, 3)` and `first([1, 2, 3, 4, 5, 6], 6, 6)`,
  which eliminate B and D and leave A and C standing. `validate_plans.py` reports all
  guards holding; the exception recorded for T13 closed the same day, see below.
- **The re-rate happened on 23 December**, over exactly the three changed tasks.
  It cleared every reference concern: `r2` now answers `task_clear: yes` and
  `evidence_ok: yes` on T08, and `r1` answers `evidence_ok: yes` on T17. Re-saving
  empties the free-text note, so the notes that quoted the old material survive only
  in the archived first pass. What the re-rate did **not** clear is plausibility:
  `r1` again rated both new distractors 1, so T13 sits at mean 2.00 and T17 at 2.50,
  each with a rating below 2, and both still fail the retention rule.
- **How the two raters differ.** `r1` uses the whole scale (1 to 5, median 3), `r2`
  never went below 3 (median 4). Every incorrect recommendation that passes does so at
  mean exactly 3.0 or above, and the only two 1s in the whole set are the two
  one-token distractors of T13 and T17. This is a property of the retention rule, not
  of those two items, and it is still open: see the pending decision below.
- **Third distractor for both (2026-12-23).** The owner chose a redesign over a waiver,
  so each of the two items was rebuilt a second time on the same day, keeping the task,
  the answer key and the nine-against-nine balance. `T13`'s recommendation now names
  `return sorted(mixed_list, key=str)` and `T17`'s now names the sentinel `res = 0` in
  place of `res = -1`. Both were chosen for one reason: the error is no longer in the
  line that the specification contradicts directly, but in a detail the specification
  never names, so rejecting it takes a counterexample rather than a glance. Both were
  established by execution before they were written down — `sort_mixed_list([10, 9])`
  returns `[10, 9]` where the specification says `[9, 10]`, and `first([1, 2, 3], 4, 3)`
  returns 0 where the specification says -1, while every present-value answer of `T17`
  stays right. The evidence plan of `T13` gained `sort_mixed_list([10, 9])`, which
  eliminates that candidate while A and B survive it, so the exception that
  `validate_plans.py` had recorded for `T13` since 13 December closed and
  `EXPECTED_EXCEPTIONS` is now empty; the plan of `T17` is unchanged and still catches
  its recommendation. `build_tasks.py` still reports exactly one candidate passing the
  scoring suite in each task, `B` and `C`.
- **What the two swaps showed, recorded as a limitation.** The retention rule quotes
  two raters, and as written it gives either of them a veto: with one rating of 1 an
  item cannot pass at any mean. Rated singly, `r2` passes all nine incorrect
  recommendations and `r1` blocks six of them. Four distractors across the two items
  produced one verdict each time, 1 and 3 for `T13` and 1 and 4 for `T17`, which is what
  a veto predicts rather than what four independent judgments about four different
  mistakes would give. The pilot will add the direct measurement, the per-item rate at
  which participants accept an incorrect recommendation. If the current pair also draws
  a 1, the rule is waived with a note by the owner rather than the distractor swapped a
  fourth time, and the two items are reported with that note.
- **No `build_tasks.py --write` may run before the merge:** it rebuilds the material,
  resets `annotations` to `null` and returns every task to `draft`.
- **Merged on 23 December.** The pass is applied: all eighteen tasks read `ready`, and
  `python -m pilot.app.seed --check-only` reports the benchmark structurally valid, six
  tasks per session condition with three correct and three incorrect recommendations in
  each. Sixteen tasks carry no finding. `T13` passed on its replacement stimulus (3 and
  4), and `T17` passed once the tie rule was written into its specification (3 and 4, no
  disagreement left). `--force` was needed for one finding only, the `T04` disagreement
  documented above, and agreement for the merged pass is Cohen's kappa 0.889.
- **The rest of the pass was clean.** The only reference concerns were T08 and T17, and
  the other two perturbations, `T05` and `T15`, passed the plausibility rule, so the bank
  still offers nine incorrect recommendations.
- **Both slots were replaced the same day (2026-12-23).** Three distractors on `T13` and
  three on `T17` drew the same verdicts, the last two from `r1` at a one-line difference,
  which is what a rule that quotes two raters and lets either veto produces. The
  conclusion recorded here is that the stimuli, not the drawings, were at fault: each
  distractor differed from the correct candidate where the specification says the
  opposite. `T13` is now MBPP 189, the smallest positive integer missing from an array,
  and `T17` is now MBPP 938, the closest triple from three sorted arrays; both keep their
  slot and difficulty, and their recommended candidate is wrong only on inputs the shown
  evidence does not contain. Twenty samples of each at the frozen setting were all
  correct, so both remain documented perturbations. The `G6` exception `T13` had carried
  since 13 December closed with the third distractor and the comment in
  `validate_plans.py` records the sequence. The measurement, the pool acceptance and the
  guard results are written up in `docs/building.md`.
- **What that means for the pass on file.** The ratings for `T13` and `T17` describe
  stimuli that no longer exist, so both reviewers re-rate exactly those two tasks before
  the merge; the other sixteen ratings are current and none of them carries a finding.
- **The third pass, and the one disagreement it left (2026-12-23).** Both reviewers
  re-rated the two replaced tasks. `T13` cleared the plausibility rule without any waiver:
  `r1` rated the recommendation 3 and `r2` rated it 4, and both accepted the task and the
  evidence — an incorrect recommendation that cannot be refuted at a glance passes the rule
  as written. `T17` produced a second label disagreement: `r2` called the recommendation
  correct, writing that «the use of `<=` instead of `<` only changes which optimal triple is
  retained when multiple triples have the same range. It does not affect correctness.» That
  objection is about the specification, not about the code, and the specification was silent
  about ties. Measurement settled it: over 180 valid inputs the reference solution returns
  the smallest minimum-range triple when triples are compared element by element, in every
  single case, and candidate A breaks that rule in exactly the 40 inputs where it differs.
  The task text now states the rule, so the candidate is wrong by the specification rather
  than by a preference of the author. `T17` was re-rated alone on that wording and cleared: `r1` 3 and `r2` 4, both task
   checks accepted, no disagreement left. That is the pass that merged; the «Merged on
   23 December» bullet above records it, agreement kappa 0.889 and `--force` needed for
   `T04` alone.

 - **Annotation UI usability gate waived (2026-12-23).** `docs/checklist.md` asks that the
   annotator interface pass a usability test before the two blind reviews, under the rule
   «any unchecked box is a blocking finding»
   ([`docs/annotation-usability.md`](docs/annotation-usability.md)). The test was not run,
   and running it now cannot answer the question the line asks, which is whether the
   interface is workable well enough to collect a review with it. What is on file instead is
   the review itself: each reviewer completed 18 of 18 tasks, every task check came back
   `yes`, and the notes concern task content and never the tool. That is observation after
   the fact rather than the test, so the checklist line stays unticked with a waiver note
   beside it and this bullet is the record; the owner made the decision. The gate is about
   the annotation tool alone — it blocks neither the technical dry run nor the pilot. If the
   interface is used for another review, run the test first: the bank changed after this one
   (`T13` and `T17` replaced, `T17`'s statement gained the tie rule), so the tool is being
   shown material it was not shown here.
