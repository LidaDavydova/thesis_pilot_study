"""Smoke test for the web annotator.

Run from the repository root:

    python pilot/tests/test_annotator_app.py

The test drives the Streamlit app with ``AppTest`` in a temporary state
directory, so it never touches the real annotation files. It needs Streamlit.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "pilot" / "benchmark" / "mbpp" / "annotator_app.py"
for path in (ROOT, APP.parent):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import annotate as A  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

_spec = importlib.util.spec_from_file_location("annotator_app_module", APP)
app_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(app_module)


def button(at: AppTest, label: str):
    matches = [item for item in at.button if item.label == label]
    assert matches, f"button {label!r} not found: {[b.label for b in at.button]}"
    return matches[0]


def start_review(name: str, state_dir: Path) -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    at.text_input[0].set_value(name)
    at.text_input[1].set_value(str(state_dir))
    button(at, "Start or resume").click().run()
    assert not at.exception, at.exception
    button(at, "I have read this - start reviewing").click().run()
    assert not at.exception, at.exception
    return at


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="annotator-smoke-"))
    try:
        state_dir = tmp / "states"
        state_dir.mkdir()
        at = start_review("smoke", state_dir)
        path = state_dir / "annotation_smoke.json"
        assert path.exists(), "state file was not created"
        state = json.loads(path.read_text(encoding="utf-8"))
        tasks = {task["id"]: task for task in A.load_tasks(A.TASKS_DIR)}
        # Evidence reports observations, never PASS/FAIL verdicts.
        for task in tasks.values():
            for item in task.get("evidence") or []:
                blob = " ".join([
                    item.get("body") or "",
                    json.dumps(item.get("table") or {}),
                ])
                assert not any(
                    token in blob.split()
                    for token in ("PASS", "FAIL", "PASS:", "FAIL:", "pass", "fail")
                ), f"{task['id']} still carries a pass/fail verdict"
        for task in tasks.values():
            kinds = [item["kind"] for item in task.get("evidence") or []]
            if task["type"] == "identify_bug" and task["canonical"]["has_bug"]:
                assert kinds == ["test", "trace"], (task["id"], kinds)
                trace = task["evidence"][1]
                assert trace["table"]["rows"], f"{task['id']} has an empty trace"
            if task["type"] == "identify_bug" and not task["canonical"]["has_bug"]:
                assert kinds == ["test"], (task["id"], kinds)
        assert state["order_seed"] is not None
        assert sorted(state["order"]) == sorted(tasks)
        task_id = state["cursor"]
        assert task_id == state["order"][0]
        assert state["intro_seen"] is True

        # The blind view must not carry the hidden answer fields.
        public = app_module.public_task(tasks[task_id])
        serialised = json.dumps(public)
        for hidden in ("canonical", "accepted_equivalence", "model_seeded"):
            assert hidden not in serialised, f"{hidden} leaked into the blind view"
        assert "correct" not in public["recommendation"]

        at.radio(key=f"verdict_{task_id}").set_value("incorrect").run()
        assert any(radio.key == f"plaus_{task_id}" for radio in at.radio), (
            "plausibility must appear for an incorrect recommendation"
        )
        at.radio(key=f"plaus_{task_id}").set_value(3).run()
        at.text_area(key=f"note_{task_id}").set_value("  needs a second look  ").run()
        assert not at.exception, at.exception
        state = json.loads(path.read_text(encoding="utf-8"))
        entry = state["ratings"][task_id]
        assert entry["recommendation"] == "incorrect"
        assert entry["plausibility"] == 3
        assert entry["note"] == "needs a second look"
        assert A.is_complete(entry)

        button(at, "Next").click().run()
        state = json.loads(path.read_text(encoding="utf-8"))
        second = state["cursor"]
        assert second == state["order"][1]

        # A complete rating can be cleared again.
        at.radio(key=f"verdict_{second}").set_value("correct").run()
        assert not any(radio.key == f"plaus_{second}" for radio in at.radio), (
            "plausibility must be hidden for a correct recommendation"
        )
        assert not at.exception, at.exception
        state = json.loads(path.read_text(encoding="utf-8"))
        assert state["ratings"][second]["plausibility"] is None
        assert A.is_complete(state["ratings"][second])
        button(at, "Clear this rating").click().run()
        state = json.loads(path.read_text(encoding="utf-8"))
        assert second not in state["ratings"]

        # The annotator front end must not expose the merge.
        assert not any("Merge" in tab.label for tab in at.tabs)

        print("annotator web smoke test passed")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
