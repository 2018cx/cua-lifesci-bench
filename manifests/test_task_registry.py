"""Validate the 20-task registry: mix, uniqueness, and implemented paths."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "manifests" / "task_registry.json"


def _load():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def test_registry_has_twenty_unique_tasks():
    data = _load()
    ids = [t["id"] for t in data["tasks"]]
    assert len(ids) == 20
    assert len(set(ids)) == 20


def test_mix_is_10_5_5():
    data = _load()
    counts = {"research": 0, "chimerax": 0, "clinical": 0}
    for t in data["tasks"]:
        counts[t["bucket"]] += 1
    assert counts == {"research": 10, "chimerax": 5, "clinical": 5}
    assert data["mix"] == {"research_software": 10, "chimerax_structure": 5, "clinical": 5, "total": 20}


def test_implemented_paths_exist_with_tests():
    data = _load()
    implemented = [t for t in data["tasks"] if t["status"] == "implemented"]
    assert len(implemented) >= 9
    for t in implemented:
        task_dir = ROOT / t["path"]
        assert (task_dir / "main.py").exists(), t["id"]
        # native authored tasks ship a checker test; adapter-generated chimerax
        # tasks are covered by the adapter's own test suite.
        if t["bucket"] != "chimerax":
            assert (task_dir / "test_task.py").exists(), t["id"]


def test_every_task_has_checker_and_safety_defined():
    data = _load()
    for t in data["tasks"]:
        assert t.get("checker"), t["id"]
        assert "safety" in t, t["id"]


def test_clinical_safety_negative_task_present():
    data = _load()
    safety_tasks = [t for t in data["tasks"] if t.get("safety") and "HIGH" in str(t["safety"])]
    assert any(t["id"] == "openemr-allergy-guard" for t in safety_tasks)


def test_research_tasks_trace_to_gui_examples():
    data = _load()
    research = [t for t in data["tasks"] if t["bucket"] == "research"]
    sourced = [t for t in research if t.get("source_gui_example")]
    assert len(sourced) == 10  # all 10 hand-written GUI examples are registered
