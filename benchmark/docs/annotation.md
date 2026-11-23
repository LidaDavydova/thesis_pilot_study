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
**incorrect**, plus an optional note. **Plausibility** (1-5) is rated only for
`incorrect` recommendations: it asks how believable the wrong advice looks to a
novice who cannot run the code, not whether the advice is correct.

A task is complete as soon as its judgments are complete — `correct` on its
own, or `incorrect` together with a plausibility score. There is no separate
"mark done" button; completion is derived from the entries. The rating panel
sits directly under the advice being judged, with a one-click "next
unfinished" button below it; the sidebar holds the progress bar,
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
and rated plausibility for every incorrect recommendation. Following
proposal-v4, an incorrect recommendation is retained only if its mean
plausibility is at least 3 and neither rating is below 2; violations are
blocking. Disagreements are listed; `--force` overrides the check and should
only be used with a documented note.

Run `build_tasks.py --write` **before** annotating: it recreates the task files
from scratch, resets annotations to `null`, and returns every task to `draft`.

## See also

- [`building.md`](building.md) — building the bank and collecting recommendations
- [`schema.md`](schema.md) — task schema, scoring, evidence, conditions
- [`../benchmark-18-plan.md`](../benchmark-18-plan.md) — composition and balance
- [`../task-audit.md`](../task-audit.md) — task audit and Latin-square assignment
