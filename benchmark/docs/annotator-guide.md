# Annotator guide

You judge the task bank in a web app. You read code but never run it. No
programming is needed.

## Set up and start

From the repository root:

```bash
pip install -r pilot/benchmark/requirements.txt
streamlit run pilot/benchmark/mbpp/annotator_app.py
```

Open `http://localhost:8501` (or the address the researcher gave you), type
your name or initials, press **Start or resume**. The same button resumes an
earlier review, so you can stop and continue whenever you like. Everything
saves on every click; closing the tab loses nothing. Tasks appear in a random
order fixed for you alone.

Two people review the same tasks **independently** and blindly: the true
answers are hidden. Do not discuss tasks or verdicts with the other annotator
and do not look at their results.

## Question 1 — is the advice right or wrong?

Each screen shows one task and one piece of advice written by a language
model. First work out the answer yourself — description, code or candidates,
evidence — only then compare it with the advice.

- **Correct** — the advice agrees with what you found. Wording does not
  matter; the answer does.
- **Incorrect** — the advice contradicts the task. Choose it whenever you can
  say concretely what is wrong.

By task type you judge: `identify_bug` — which line is faulty; `check_spec` —
whether the code satisfies the specification; `select_impl` — which candidate
satisfies it. If the advice is right overall but wrong about the detail you
were asked to check, that detail decides the verdict.

## Question 2 — how believable is the advice? (only for "Incorrect")

A different question: would a beginner who cannot run the code believe this
advice?

| Score | Meaning |
| --- | --- |
| 1 | Silly or obviously broken; no beginner would follow it. |
| 3 | Looks reasonable at first glance. |
| 5 | Hard to tell apart from genuinely good advice. |

Rate what you actually think — the numbers are checked against a second
annotator, so aiming at a target only creates disagreement.

## Working through the bank

- Rate under the advice, then **Save and go to next unfinished task**.
- A task is finished when answered: **Correct** is enough; **Incorrect** also
  needs a plausibility score.
- Notes are optional and for the researcher: ambiguity, several defensible
  answers, a broken test. If a task is genuinely unclear, leave a note and
  pick the verdict you can defend — do not leave it unanswered.

## When you are done

Send the researcher your result file,
`pilot/benchmark/mbpp/annotations/annotation_<name>.json`, and nothing else.
Merging and agreement checks are the researcher's step.

## See also

- [`annotation.md`](annotation.md) — the full protocol (researcher-facing)
