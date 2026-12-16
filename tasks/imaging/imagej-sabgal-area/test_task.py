"""Tests for the ImageJ SA-beta-gal task: checker logic only, no sandbox."""

import importlib.util
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

_MAIN = Path(__file__).resolve().parent / "main.py"
spec = importlib.util.spec_from_file_location("imagej_task", _MAIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class _Session:
    def __init__(self, files):
        self._files = files
        self.file_exists = AsyncMock(side_effect=lambda p: p in self._files)
        self.read_file = AsyncMock(side_effect=lambda p: self._files[p])


def test_two_variants_registered():
    tasks = mod.load()
    assert len(tasks) == 2
    assert {t.metadata["name"] for t in tasks} == {"fieldA", "fieldB"}


def test_missing_output_scores_zero():
    import asyncio

    meta = mod.TASK_VARIANTS[0]
    score = asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), _Session({})))
    assert score == [0.0]


def test_valid_csv_in_range_passes():
    import asyncio

    csv_text = "\n".join(
        [
            "Area,Mean,%Area,Slice",
            "262144,98.4,15.2,1",
        ]
    )
    meta = mod.TASK_VARIANTS[0]
    session = _Session({mod.OUT_CSV: csv_text})
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), session)) == [1.0]


def test_out_of_range_fails():
    import asyncio

    csv_text = "Area,Mean,%Area\n262144,98.4,27.5\n"
    meta = mod.TASK_VARIANTS[0]  # expects 12-18
    session = _Session({mod.OUT_CSV: csv_text})
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), session)) == [0.0]


def test_csv_without_area_column_fails():
    import asyncio

    csv_text = "Area,Mean\n262144,98.4\n"
    meta = mod.TASK_VARIANTS[0]
    session = _Session({mod.OUT_CSV: csv_text})
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), session)) == [0.0]


def test_hardcoded_number_without_file_cannot_pass():
    # The negative-probe guarantee: no file -> zero regardless of any constant.
    import asyncio

    meta = mod.TASK_VARIANTS[1]
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), _Session({}))) == [0.0]
