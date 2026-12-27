# Pilot package

This directory contains the calibration pilot for the thesis proposal. It has
two tracks:

1. **Technical dry run** (November 2026): 3–5 colleagues test the interface with
   six tasks. It produces bug reports only. No consent, recording, trial data, or
   research analysis.
2. **Formal calibration pilot** (January 2027): 12 participants complete the
   full 18-task benchmark under all three conditions. It calibrates tau, the
   evidence-examination cutoff, the focus-loss exclusion rule and its observed
   rate, variance components, and the high-confidence safety projection. Pilot
   participants are disjoint from the main sample and pilot data are excluded
   from main analyses.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r pilot/app/requirements.txt
pip install -r pilot/analysis/requirements.txt

python -m pilot.app.seed --check-only
python -m pilot.app.seed --init-db
uvicorn pilot.app.main:app --port 8000
```

Open <http://localhost:8000>. The researcher dashboard is separate:

```bash
streamlit run pilot/app/dashboard.py
```

Synthetic pipeline smoke test:

```bash
python -m pilot.analysis.synthetic --out pilot/data/synthetic.csv
python -m pilot.analysis.report --input pilot/data/synthetic.csv \
  --out-dir pilot/data/report-synthetic --n-sim 100
```

API smoke test (uses a temporary database, not `pilot/data`):

```bash
python pilot/tests/test_api_smoke.py
```

## Benchmark workflow (as run)

The bank was produced and reviewed in three steps. Each step is run
from `pilot/benchmark/mbpp` unless noted.

### 1. Build the 18 tasks from MBPP

**Input.** The accepted MBPP review set (`review_state.json`) and the MBPP
records (`mbpp.jsonl`), adapted from
<https://github.com/google-research/google-research/tree/master/mbpp>.

```bash
python build_tasks.py --write
```

**Output.** The script prints the canonical answer for every task and a test
summary, then writes the bank:

```
T01: MBPP 9 identify_bug  medium -> {'has_bug': True, 'line': 7}
...
T17: MBPP 195 select_impl high   -> {'candidate': 'C'}
  T01: tests=3 passing=n/a
  ...
  T17: tests=4 passing=['C']
wrote 18 tasks to .../pilot/benchmark/tasks
```

Result: `pilot/benchmark/tasks/T01.json` … `T18.json` plus `selection.json`.
All tasks are `draft`, with `recommendation` left as a placeholder.

### 2. Collect LLM recommendations from a local model

**Input.** A llama.cpp OpenAI-compatible endpoint serving the frozen
Qwen3-8B snapshot.

```bash
python collect_recommendations.py \
  --endpoint http://127.0.0.1:8080/v1/chat/completions \
  --samples 5 \
  --model-path /media/data/models/Qwen3-8B-Q8_0.gguf \
  --write
```

**Output.** The script samples five answers per task, archives the raw
outputs, then selects one recommendation per task so the bank has nine
correct and nine incorrect recommendations (three of each type):

```
T01 sample 1/5 ...
...
wrote 90 samples to .../pilot/benchmark/mbpp/recommendations_raw.jsonl
T01: correct   {'has_bug': True, 'line': 7}
...
T17: incorrect {'candidate': 'A'}
updated 18 task files and .../pilot/benchmark/design.json
```

Result: `recommendation` is filled in every task file and the condition
assignment in `design.json` is updated.

### 3. Two blind annotators confirm the 18 tasks

**Input.** Two people run the web annotator, each with their own name/initials.
From `pilot/`:

```bash
streamlit run benchmark/mbpp/annotator_app.py
```

**Output.** Each annotator sees the tasks in a random order and records, per
task, whether the recommendation is `correct` or `incorrect` (plus a 1–5
plausibility score when incorrect). Their progress is saved immediately to
`pilot/benchmark/mbpp/annotations/annotation_<name>.json`.

The researcher then merges the two reviews (from `pilot/benchmark/mbpp`):

```bash
python annotate.py --stats
python annotate.py --apply --dry-run
python annotate.py --apply --write
```

Output: per-annotator progress (e.g. `complete: 18/18`), Cohen's kappa for
recommendation correctness, any label mismatches, and — when every check
passes — `wrote 18 task files to ../tasks` with `status: ready`.

Note: `build_tasks.py --write` must run **before** annotating; it recreates the
task files, resets annotations to `null`, replaces every recommendation with a
placeholder, and returns every task to `draft`. Re-attach the frozen
recommendations in the same step, from `pilot/benchmark/mbpp`:

```bash
python collect_recommendations.py --select-only --include-extra --allow-perturbation \
  --model qwen3-8b-q8_0 \
  --model-hash 408b955510e196121c1c375201744783b5c9a43c7956d73fc78df54c66e883d6 --write
python validate_plans.py   # plan guards G1, G2, G5, G6 over the built bank
```

Without `--include-extra` the T18 selection has no parseable sample; without
`--allow-perturbation` the nine-correct / nine-incorrect balance fails; and
`--model` / `--model-hash` are the recorded provenance, so omitting them
rewrites it. `pilot/benchmark/docs/building.md` keeps the same command.

## Directory map

```
pilot/
  README.md                  this file
  docs/                      design & protocol documentation
    protocol.md              formal pilot protocol
    dry-run-plan.md          technical dry-run plan
    dry-run-buglog.md        dry-run bug log (prepared, run pending)
    annotation-usability.md  annotation-UI usability protocol (waived)
    benchmark-spec.md        18-task benchmark specification
    prototype-spec.md        application and measurement specification
    session-script.md        participant-facing session script
    checklist.md             pre-flight and run-day checklist
    report-template.md       human-readable calibration report template
    preregistration-values.md values and rules to freeze
    design-finalisation.md   design decision log
    ask.md                   open questions & resolutions (working file)
  benchmark/
    schema.json              task JSON Schema
    design.json              counterbalancing design
    tasks/T01..T18.json      task files (18 tasks, gap-free ids, status: ready)
    benchmark-18-plan.md     composition and balance plan
    README.md                task-authoring notes
  app/
    main.py                  FastAPI application
    static/                  participant interface
    dashboard.py             Streamlit researcher dashboard
    seed.py                  validation, DB init, demo session
    README.md                run and configuration notes
  analysis/
    schema.py                export loader
    synthetic.py             synthetic data generator
    calibrate_tau.py         tau calibration
    calibrate_examination.py dwell cutoff calibration
    variance_components.py   planning variance components
    safety_projection.py     high-confidence blind-spot projection
    precision_simulation.py  N and precision check
    report.py                full report builder
    README.md                pipeline commands
  tests/
    test_api_smoke.py        end-to-end API smoke test
  data/                      local database, exports, reports (not tracked)
```

## Current status

- The FastAPI prototype, participant interface, database, and admin export are
  implemented and passed an end-to-end smoke test.
- The 18-task bank is complete and **`ready`** (`T01`–`T18`, eighteen in all;
  ids renumbered gap-free on 2026-12-25; the retired MBPP 41 task holds no id),
  adapted from MBPP.
  The Qwen recommendation freeze and the two-annotator review are both
  complete: the two blind reviews (`annotations/annotation_r1.json`,
  `annotation_r2.json`) were merged with `annotate.py --apply --write`, which
  promoted every task to `ready`. `build_tasks.py --write` would reset them to
  `draft` again — see the note above.
- The specifications of `T09` and `T15` were clarified on 2026-12-27 after
  external review (truthy/falsey return is allowed; multiplication inputs are
  bounded below the recursion limit). Canonical answers are unchanged and the
  balance guards hold, but their frozen recommendations were generated from
  the earlier wording: re-collect both from the new prompt before the formal
  pilot and confirm the nine-correct / nine-incorrect split survives.
- The technical dry run is prepared but has not been run: the bug log
  (`docs/dry-run-buglog.md`) is in place and the agent-side pre-run checks in
  `docs/checklist.md` section A are ticked; the run itself and the go/no-go
  note are outstanding.
- The analysis pipeline runs end to end on synthetic data. It has not yet been
  run on real pilot data.
- Tau, the examination cutoff, and the focus-loss thresholds are provisional
  until the formal pilot.

## What must be decided before data collection

- **Dry run.** Run the technical dry run with 3–5 colleagues on the six-task
  dry-run subset, triage the bug log, fix blockers and majors, and write the
  go/no-go note (checklist sections A and B).
- **Formal pilot gates.** Complete the remaining checklist section C items
  (balance re-checks on the frozen bank, canonical-answer checks,
  second-reviewer sign-off, fresh-environment run-up).

## Timeline

| Period | Work |
| --- | --- |
| November 2026 | Author and review the 18-task benchmark; technical dry run |
| December 2026 | Finalise prototype; fix dry-run bugs |
| November 2026 – January 2027 | Formal pilot, calibration, preregistration |
| February 2027 | Main experiment |
| March 2027 | Main analysis |
| By 15 May 2027 | Thesis submission |

## Related documents

- `../proposal-v4.tex` — thesis proposal and design commitments.
- `../references.bib` — bibliography.
- `benchmark/README.md` — task schema and scoring.
- `analysis/README.md` — pipeline and calibration rules.
