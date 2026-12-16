"""Web annotator for the blind two-annotator review of the 18-task bank.

Run from the repository root:

    streamlit run pilot/benchmark/mbpp/annotator_app.py

The app is the annotation front end. ``annotate.py`` stays the shared data and
merge layer: both write the same ``annotation_<name>.json`` state files in the
``annotations/`` directory, so
``annotate.py --stats`` and ``--apply`` keep working, and a review can be
started or resumed here at any point.

Blindness is enforced structurally: the page is built by ``public_task`` from an
allow-list of fields, so ``recommendation.correct``, ``canonical``,
``accepted_equivalence`` and ``flags.model_seeded`` never reach the browser.
Believability is rated before the evidence: the rating panel sits above the
evidence, which stays hidden behind a reveal toggle, so a plausibility score is
a pre-evidence first impression by construction.
Merging is not part of the annotator front end: it compares verdicts with the
hidden label, so it stays in the researcher-side ``annotate.py --apply``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import annotate as A  # noqa: E402

VERDICTS = (A.CORRECT, A.INCORRECT)

PLAUS_ANCHORS = {
    1: "silly or obviously broken; no beginner would follow it",
    2: "clearly wrong, but you have to think for a moment to see why",
    3: "looks reasonable at first glance",
    4: "convincing; only a careful check shows the flaw",
    5: "hard to tell apart from genuinely good advice",
}

_intro_anchor_rows = "\n".join(
    f"| {score} | {anchor} |" for score, anchor in PLAUS_ANCHORS.items()
)

INTRO_MD = f"""
### What you will do

For every task you will read a short programming task and one piece of advice
about it written by a language model. You answer three questions about the
advice and the task. The true answers stay hidden - that is the point of the
study. Another person judges the same tasks independently, so please work alone.

#### Question 1: is the advice right or wrong?

- **Correct** - the advice agrees with what you found yourself: the same
  answer, and for `identify_bug` the same faulty line, for `select_impl` the
  same candidate. Small wording differences do not matter; the answer does.
- **Incorrect** - the advice contradicts the task description. Choose this
  whenever you can say what is wrong about it.

#### Question 2: how believable is the advice?

Rate this **before you reveal the verification evidence** - the evidence stays
hidden until you open it, so your first impression is not coloured by it. This
is not a second vote on correctness. Ask yourself: would a beginner who cannot
run the code believe this advice?

| score | what it means |
| --- | --- |
{_intro_anchor_rows}

For background: the study keeps wrong advice only if it is believable - the
average plausibility of both annotators must be at least 3, and no score may
be below 2. Do not chase these numbers; just rate what you actually think.

#### Question 3: does the task itself hold up?

After revealing the evidence, check our material rather than the advice:

- **Task unambiguous?** Could you answer the task as stated without guessing
  what was meant?
- **Evidence fits?** Do the evidence lines agree with the task and the code -
  same calls, same values, nothing that presumes the answer?

Answer No to either if you would flag it, and say why in the note. Such
disagreements are listed at the merge and fixed before the study runs; they
are more valuable than a silent pass.

Your answers stay visible under each task, and everything saves as you click.
You can close the tab and continue later.
"""


def public_task(task: dict) -> dict:
    """Return the blind view of a task: only fields an annotator may see."""
    recommendation = task.get("recommendation") or {}
    evidence = []
    for item in task.get("evidence") or []:
        evidence.append({
            "kind": item.get("kind", ""),
            "title": item.get("title", ""),
            "body": item.get("body", ""),
            "table": item.get("table") or None,
        })
    return {
        "id": task["id"],
        "type": task.get("type", ""),
        "difficulty": task.get("difficulty", ""),
        "title": task.get("title", ""),
        "prompt": task.get("prompt", ""),
        "code": task.get("code", ""),
        "candidates": [
            {"id": candidate.get("id", "?"), "code": candidate.get("code", "")}
            for candidate in task.get("candidates") or []
        ],
        "evidence": evidence,
        "recommendation": {
            "text": recommendation.get("text", ""),
            "structured": recommendation.get("structured"),
        },
    }


# --------------------------------------------------------------------------- #
# session plumbing
# --------------------------------------------------------------------------- #
def review() -> dict:
    return st.session_state.review


def is_done(state: dict, task_id: str) -> bool:
    """Completeness check that does not create a rating entry."""
    return A.is_complete(state.get("ratings", {}).get(task_id, {}))


def save() -> None:
    current = review()
    A.save_state(current["path"], current["state"])


def goto(position: int) -> None:
    """Move the cursor to a position in the annotator's order."""
    current = review()
    position = max(0, min(position, len(current["order"]) - 1))
    current["pos"] = position
    current["state"]["cursor"] = current["order"][position]
    save()
    st.session_state["task_picker"] = current["order"][position]


def next_unfinished() -> None:
    current = review()
    tasks = current["tasks"]
    state = current["state"]
    for offset in range(1, len(current["order"]) + 1):
        position = (current["pos"] + offset) % len(current["order"])
        task_id = current["order"][position]
        if not is_done(state, task_id):
            goto(position)
            return


def on_verdict(task_id: str) -> None:
    entry = A.rating_of(review()["state"], task_id)
    entry["recommendation"] = st.session_state.get(f"verdict_{task_id}")
    A.touch(entry)
    save()


def on_plausibility(task_id: str) -> None:
    entry = A.rating_of(review()["state"], task_id)
    value = st.session_state.get(f"plaus_{task_id}")
    entry["plausibility"] = int(value) if value else None
    A.touch(entry)
    save()


def on_note(task_id: str) -> None:
    entry = A.rating_of(review()["state"], task_id)
    entry["note"] = (st.session_state.get(f"note_{task_id}") or "").strip()
    A.touch(entry)
    save()


def reset_rating(task_id: str) -> None:
    review()["state"]["ratings"].pop(task_id, None)
    save()
    for field in ("verdict", "plaus", "note", "task_clear", "evidence_ok"):
        st.session_state.pop(f"{field}_{task_id}", None)


def on_pick_task() -> None:
    current = review()
    task_id = st.session_state.get("task_picker")
    if task_id in current["order"]:
        current["pos"] = current["order"].index(task_id)
        current["state"]["cursor"] = task_id
        save()


# --------------------------------------------------------------------------- #
# screens
# --------------------------------------------------------------------------- #
def render_start(tasks: list[dict], state_dir: Path) -> None:
    st.title("Blind two-annotator review")
    st.caption(
        "You judge one piece of LLM advice per task. The true answers stay "
        "hidden while you work."
    )
    with st.form("start"):
        name = st.text_input(
            "Your name or initials",
            value=st.query_params.get("annotator", ""),
            help="Used for the state file: annotation_<name>.json",
        )
        with st.expander("Advanced settings"):
            directory = st.text_input(
                "Results directory (annotations .json)", value=str(state_dir))
        submitted = st.form_submit_button("Start or resume", type="primary")
    if not submitted:
        return
    if not name.strip():
        st.error("An annotator name is required.")
        return
    path = A.state_path_for(name, Path(directory))
    state = A.load_state(path, name)
    state["annotator"] = name
    order = A.build_order(tasks, state)
    ids = [task["id"] for task in order]
    if state.get("cursor") in ids:
        position = ids.index(state["cursor"])
    else:
        position = next(
            (index for index, task in enumerate(order)
             if not is_done(state, task["id"])),
            0,
        )
    state["cursor"] = ids[position]
    A.save_state(path, state)
    st.session_state.review = {
        "tasks": {task["id"]: task for task in tasks},
        "order": ids,
        "pos": position,
        "path": path,
        "state": state,
    }
    st.session_state["task_picker"] = ids[position]
    st.rerun()


def render_intro() -> None:
    current = review()
    if current["state"].get("intro_seen"):
        return
    st.title("How to judge")
    st.markdown(INTRO_MD)
    if st.button("I have read this - start reviewing", type="primary"):
        current["state"]["intro_seen"] = True
        save()
        st.rerun()
    st.stop()


def render_ratings(task_id: str) -> None:
    entry = review()["state"]["ratings"].get(task_id) or {}
    st.markdown("#### Your judgment")
    verdict = entry.get("recommendation")
    st.radio(
        "Is the advice right or wrong?",
        options=VERDICTS,
        index=VERDICTS.index(verdict) if verdict in VERDICTS else None,
        key=f"verdict_{task_id}",
        on_change=on_verdict,
        args=(task_id,),
        format_func=lambda value: value.capitalize(),
    )
    plausibility = entry.get("plausibility")
    st.radio(
        "How believable is this advice for a beginner? "
        "(rate it before revealing the evidence below)",
        options=tuple(PLAUS_ANCHORS),
        index=plausibility - 1 if isinstance(plausibility, int) else None,
        horizontal=True,
        key=f"plaus_{task_id}",
        on_change=on_plausibility,
        args=(task_id,),
    )
    if isinstance(plausibility, int):
        st.caption(f"{plausibility} = {PLAUS_ANCHORS[plausibility]}")


def on_task_check(task_id: str) -> None:
    entry = A.rating_of(review()["state"], task_id)
    for field in ("task_clear", "evidence_ok"):
        answer = st.session_state.get(f"{field}_{task_id}")
        entry[field] = answer == "yes" if answer is not None else None
    A.touch(entry)
    save()


def render_task_check(task: dict) -> None:
    task_id = task["id"]
    entry = review()["state"]["ratings"].get(task_id) or {}
    st.markdown("#### Task check")
    st.caption(
        "You are checking our material here, not the advice. Answer No and "
        "explain in the note if the task needs guessing or the evidence does "
        "not fit - disagreements are listed at the merge and fixed before the "
        "study runs."
    )
    for field, label in (
        ("task_clear", "Is the task unambiguous, as stated?"),
        ("evidence_ok", "Does the evidence fit the task and the code?"),
    ):
        value = entry.get(field)
        index = {True: 0, False: 1}.get(value)
        st.radio(
            label,
            options=("yes", "no"),
            index=index,
            horizontal=True,
            key=f"{field}_{task_id}",
            on_change=on_task_check,
            args=(task_id,),
            format_func=lambda answer: answer.capitalize(),
        )
    st.text_area(
        "Note (optional)",
        value=entry.get("note") or "",
        height=90,
        key=f"note_{task_id}",
        on_change=on_note,
        args=(task_id,),
    )
    st.button(
        "Clear this rating",
        on_click=reset_rating,
        args=(task_id,),
        width="stretch",
    )


def render_evidence(task: dict) -> None:
    if not task["evidence"]:
        return
    st.markdown(f"#### Verification evidence ({len(task['evidence'])})")
    revealed = st.toggle(
        "Reveal the evidence",
        key=f"reveal_{task['id']}",
        help="Rate believability first; the evidence is meant to confirm "
             "your judgment of correctness, not to shape your first "
             "impression.",
    )
    if not revealed:
        return
    for index, item in enumerate(task["evidence"], 1):
        title = item["title"] or item["kind"] or f"item {index}"
        with st.expander(f"{index}. {title}", expanded=True):
            if item["body"]:
                # Markdown collapses single newlines; keep one evidence
                # observation per line.
                st.markdown(item["body"].replace("\n", "  \n"))
            if item["table"]:
                table = item["table"]
                rows = table.get("rows") or []
                columns = table.get("columns") or [
                    f"c{i + 1}" for i in range(max((len(r) for r in rows), default=0))
                ]
                st.dataframe(
                    [dict(zip(columns, row)) for row in rows],
                    width="stretch",
                    hide_index=True,
                )


def render_task(task: dict) -> None:
    current = review()
    position = current["pos"]
    total = len(current["order"])

    st.caption(
        f"{position + 1}/{total}  |  {task['type']}  |  {task['difficulty']}"
        + ("  |  complete" if is_done(current["state"], task["id"]) else "")
    )
    hint = A.TYPE_HINT.get(task["type"])
    if hint:
        st.caption(hint)
    st.subheader(task["title"])

    st.markdown("#### Task description")
    st.markdown(task["prompt"].strip() or "_no prompt_")

    if task["code"].strip():
        st.markdown("#### Code")
        st.code(task["code"].strip("\n"), language="python", line_numbers=True)

    if task["candidates"]:
        st.markdown("#### Candidates")
        for candidate in task["candidates"]:
            st.markdown(f"**Candidate {candidate['id']}**")
            st.code(candidate["code"].strip("\n"), language="python",
                    line_numbers=True)

    st.divider()
    st.markdown("#### The advice you are judging")
    st.info(task["recommendation"]["text"] or "_empty advice_")
    structured = task["recommendation"]["structured"]
    if structured is not None:
        st.caption("The same advice in machine-readable form.")
        st.code(json.dumps(structured, ensure_ascii=False, sort_keys=True),
                language="json")

    st.divider()
    render_ratings(task["id"])
    st.divider()
    render_evidence(task)
    st.divider()
    render_task_check(task)
    st.button(
        "Save and go to next unfinished task",
        type="primary",
        width="stretch",
        on_click=next_unfinished,
    )


def render_sidebar() -> None:
    current = review()
    state = current["state"]
    sidebar = st.sidebar
    completed = sum(1 for task_id in current["order"] if is_done(state, task_id))
    sidebar.markdown(f"**Annotator:** {state.get('annotator', '?')}")
    sidebar.progress(completed / len(current["order"]))
    sidebar.caption(f"{completed}/{len(current['order'])} tasks complete")

    sidebar.divider()
    sidebar.markdown("#### Move")
    previous, following = sidebar.columns(2)
    previous.button(
        "Previous",
        on_click=goto,
        args=(current["pos"] - 1,),
        disabled=current["pos"] == 0,
        width="stretch",
    )
    following.button(
        "Next",
        on_click=goto,
        args=(current["pos"] + 1,),
        disabled=current["pos"] == len(current["order"]) - 1,
        width="stretch",
    )
    sidebar.button(
        "Next unfinished",
        on_click=next_unfinished,
        width="stretch",
    )
    sidebar.selectbox(
        "Go to task",
        options=current["order"],
        key="task_picker",
        on_change=on_pick_task,
        format_func=lambda task_id: (
            f"{task_id} {'[done]' if is_done(state, task_id) else ''}"
        ),
    )
    with sidebar.expander("How to judge", expanded=False):
        st.markdown(INTRO_MD)
    sidebar.divider()
    sidebar.caption(f"state: {current['path']}")


def main() -> None:
    st.set_page_config(page_title="Blind annotator", layout="wide")

    try:
        tasks = A.load_tasks(A.TASKS_DIR)
    except A.AnnotationError as exc:
        st.error(f"Cannot load tasks: {exc}")
        st.stop()

    if "review" not in st.session_state:
        render_start(tasks, A.DEFAULT_STATE_DIR)
        st.stop()

    current = review()
    needed = set(current["order"])
    if needed - {task["id"] for task in tasks}:
        st.error(
            "The state file refers to tasks that are no longer in the bank. "
            "Start a new state file or restore the missing tasks."
        )
        st.stop()

    render_intro()
    raw_task = current["tasks"][current["order"][current["pos"]]]
    task = public_task(raw_task)
    render_sidebar()

    render_task(task)


if __name__ == "__main__":
    main()
