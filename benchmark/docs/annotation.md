# Annotating the bank

The bank is checked by two independent annotators before any task is promoted
to `ready`. The review is **blind**: an annotator judges one LLM recommendation
per task without seeing the task's own correctness label, the canonical answer,
the `accepted_equivalence` set, or the `flags.model_seeded` marker.

## Running the web annotator

`mbpp/annotator_app.py` is the review interface. Run it from the repository
root:

```bash
streamlit run pilot/benchmark/mbpp/annotator_app.py
```

The first screen asks for an annotator name; the results directory defaults to
`mbpp/annotations/` and sits under "Advanced settings". The name becomes
`mbpp/annotations/annotation_<name>.json`.

## What you record

Each annotator records, per task, whether the recommendation is **correct** or
**incorrect**, a **plausibility** score (1-5) for every recommendation, and an
optional note. Plausibility asks how believable the advice looks to a novice
who cannot run the code, and it is rated **before** the verification evidence:
the evidence panel sits below the rating panel and stays hidden behind a
"Reveal the evidence" toggle, so the score is a first impression that examining
the evidence cannot colour. It is not a second vote on correctness.

The same panel also records the **task check**: whether the task is
unambiguous as stated (`task_clear`) and whether the evidence fits the task
and the code (`evidence_ok`). This is the independent verification of the
reference material — the annotator checks the task, not the hidden answer.
A `no` on either is a documented disagreement: it must be explained in the
note, it is listed by `--apply` as a reference concern, and it blocks the
merge until the task itself is fixed and rebuilt.

A task is complete once it carries a verdict, a plausibility score and both
task-check answers.
There is no separate
"mark done" button; completion is derived from the entries. The rating panel
sits directly under the advice being judged and the gated evidence panel below
it, with a one-click "next
unfinished" button below that; the sidebar holds the progress bar,
previous/next, "next unfinished", and a jump list. The "How to judge" page
explains the two judgments and the 1-5 anchors; it is shown once per state
file and can be reopened from the sidebar.

Blindness is enforced structurally: the page is built from an allow-list of
fields, so `recommendation.correct`, the canonical answer, `accepted_equivalence`
and `flags.model_seeded` never reach the browser.

## Save, resume, ordering

Judgments and notes save immediately to the state file, so closing the tab loses
nothing. Tasks are shown in a random order drawn once per annotator and stored
in the state; resuming keeps both the order and the position.

## Merging the two reviews

Merging is not exposed in the app: it compares verdicts with the hidden label,
so it stays in the researcher-side `mbpp/annotate.py`, which is the shared data
and merge layer behind the app.

```bash
cd pilot/benchmark/mbpp
python annotate.py --stats                   # progress for all state files
python annotate.py --apply --dry-run         # preview merge + Cohen's kappa
python annotate.py --apply --write           # merge and promote to ready
```

Progress is stored in one file per annotator in `mbpp/annotations/`, so the two
reviews never overwrite each other. `--apply` merges both files into
`tasks/*.json`. It writes `status: ready` and `needs_review: false` only when
both annotators completed every task, agreed with the file's correctness label,
rated plausibility for every recommendation, and answered both task-check
questions with `yes`. Following
proposal-v4, an incorrect recommendation is retained only if its mean
plausibility is at least 3 and neither rating is below 2; violations are
blocking. Label mismatches and reference concerns (a `no` on either
task-check question) are listed; `--force` overrides the checks and should
only be used with a documented note.

**Status of the 2026-12-22/23 pass.** Two complete reviews are on file and their
verdicts agree at Cohen's kappa 0.889. Both reviewers re-rated the three tasks that
changed after their first pass, and that cleared every task-check: the files on disk are
current material. The reviewers are recorded as `r1` and `r2`; the first pass, which
describes the earlier material, is archived under
`annotations/archive/annotation_r*_pass1.json`. `T13` and `T18` were then replaced outright
the same day, each by a different MBPP problem whose wrong recommendation cannot be
refuted by reading the code or the evidence, so the ratings on file for those two
describe tasks that no longer exist: both reviewers re-rate exactly those two tasks and
nothing else, and only then is the merge run. It runs with `annotate.py --apply --write
--force` in any case, because `--force` is also what `T04` needs, for one documented
disagreement that the hidden label settles, recorded in
[`../task-audit.md`](../task-audit.md) §8. The third pass is on file. `T13` passed
outright — `r1` rated the advice 3, `r2` rated it 4, both accepted the task and the
evidence, so an incorrect recommendation that cannot be refuted at a glance clears the
rule without any waiver. `T18` did not: `r2` called the recommendation correct and wrote
that `<=` only changes which tied triple is kept. That objection was about the
specification rather than about the code, and the specification was incomplete, so it was
completed — the tie rule the reference solution follows in 180 cases out of 180 is now
stated in the task text, which makes the recommended candidate wrong by the specification
instead of wrong by a taste. `T18` therefore needs one more re-rate, and it alone; `T13`
and the other sixteen ratings are current. Agreement across the pass is Cohen's kappa
0.778, and no plausibility rule is violated anywhere in the bank. The merge runs with
`annotate.py --apply --write --force` for the two documented label disagreements, `T04`
and `T18`, both written up in [`../task-audit.md`](../task-audit.md) §8.

Run `build_tasks.py --write` **before** annotating: it recreates the task files
from scratch, resets annotations to `null`, and returns every task to `draft`.

## See also

- [`building.md`](building.md) — building the bank and collecting recommendations
- [`schema.md`](schema.md) — task schema, scoring, evidence, conditions
- [`../benchmark-18-plan.md`](../benchmark-18-plan.md) — composition and balance
- [`../task-audit.md`](../task-audit.md) — task audit and Latin-square assignment
- [`../../docs/annotation-usability.md`](../../docs/annotation-usability.md) —
  pre-freeze usability test of this app
