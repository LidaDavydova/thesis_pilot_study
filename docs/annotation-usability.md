# Annotation UI usability test

**Status:** to run before the task-bank freeze (pre-freeze gate from the
supervisor review). The annotation UI has grown task-check sections and a
pre-evidence plausibility rating; we must confirm a fresh annotator can
complete the flow as intended before two blind annotation passes start.

## Goal

Answer one question: can a colleague who has never seen the app, with no
explanation beyond the in-app instructions, produce a complete and correctly
interpreted annotation for a sample of tasks in one sitting?

## Setup

- One colleague per session (not two together); 2-3 people suffice, none of
  them authors of the app or of the task bank.
- A copy of the task bank at the current freeze candidate (tasks marked
  `draft` are fine — this tests the UI, not the bank).
- A fresh annotator state file per person (`annotations/usability-<initials>.json`);
  delete all `usability-*` files after the test so they never merge.
- The session is think-aloud: the person narrates what they read and decide,
  the observer only writes down what they see and asks nothing that hints.

## Procedure (≈30 minutes)

1. Hand over: "please judge the recommendations in this app; the instructions
   are inside." Start the app, let them use the "How to judge" page freely.
2. The person annotates 4 tasks: one correct and one incorrect recommendation,
   then two more of their choice.
3. Observer records the checklist below; then a 5-minute debrief using the
   questions at the end.

## Observer checklist

- [ ] Found the instructions without being told; instructions answered their
      first questions.
- [ ] Rated plausibility **before** revealing the evidence (did they notice
      the toggle at all, and if not, did the caption stop them?).
- [ ] Understood plausibility as believability, not as a second vote on
      correctness (watch for ratings that mirror the verdict).
- [ ] Understood the task-check questions: did they interpret `task_clear` as
      about the task wording (not about their confidence in their verdict)?
- [ ] Progress bar, next/previous and jump list matched what they expected.
- [ ] Resume after closing the browser kept their ratings.
- [ ] Completed all four tasks with no stuck state (sidebar shows 4/4).
- [ ] Total time per task under ~8 minutes; anything much longer goes in the
      notes with what slowed them down.

Any unchecked box is a blocking finding: fix the UI, then re-run with a fresh
person for that task count.

## Debrief questions

1. What did you think "plausible" meant here? Where did you look first?
2. When did you open the evidence, and did opening it change any rating?
3. What did you think the two Yes/No questions at the bottom asked?
4. What was confusing, and what did you accept as merely odd?

## Findings log

| Date | Person | Tasks | Findings (blocking first) | Follow-up commit |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

Record even "no findings" rows: the freeze gate needs evidence the test ran.
