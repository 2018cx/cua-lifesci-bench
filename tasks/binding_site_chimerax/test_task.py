"""Tests for binding_site_chimerax: checker logic with a mock session."""

import asyncio
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("binding_task", HERE / "main.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class _Session:
    def __init__(self, stdout=""):
        self._stdout = stdout

    async def run_command(self, cmd, check=False, timeout=None):
        return {"stdout": self._stdout, "stderr": "", "return_code": 0}

    async def write_file(self, path, content):
        pass

    async def write_bytes(self, path, content):
        pass


def _task(variant_index):
    return type("T", (), {"metadata": mod.VARIANTS[variant_index]})()


def _expected_5():
    return {tuple(x) for x in json.loads((HERE / "reference" / "6LU7_N3_5.0.json").read_text())}


def _ideal_pdb(expected):
    lines = (HERE / "assets" / "6LU7.pdb").read_text().splitlines()
    out = []
    for l in lines:
        if l.startswith("ATOM") and l[21] == "A":
            try:
                resseq = int(l[22:26])
            except ValueError:
                continue
            if ("A", resseq) in expected:
                out.append(l)
    return "\n".join(out) + "\nEND\n"


def test_three_variants_with_cutoffs_and_granularity():
    tasks = mod.tasks()
    assert len(tasks) == 3
    assert [t.metadata["cutoff"] for t in tasks] == [5.0, 4.0, 5.0]
    assert tasks[2].metadata["granularity"] == "step"


def test_reference_sets_sizes():
    a = json.loads((HERE / "reference" / "6LU7_N3_5.0.json").read_text())
    b = json.loads((HERE / "reference" / "6LU7_N3_4.0.json").read_text())
    assert len(a) == 26 and len(b) == 22
    assert len(set(map(tuple, a)) & set(map(tuple, b))) == 22


def test_exact_residue_set_scores_one():
    score = asyncio.run(mod.evaluate(_task(0), _Session(_ideal_pdb(_expected_5()))))
    assert score == [1.0]


def test_missing_output_scores_zero():
    assert asyncio.run(mod.evaluate(_task(0), _Session(""))) == [0.0]


def test_subset_gets_partial_jaccard_score():
    exp = _expected_5()
    half = {("A", n) for _, n in sorted(exp)[:13]}
    score = asyncio.run(mod.evaluate(_task(0), _Session(_ideal_pdb(half))))[0]
    assert 0.0 < score < 0.5


def test_hetatm_caps_at_quarter():
    exp = _expected_5()
    pdb = _ideal_pdb(exp) + "HETATM 9999  O   HOH A 401       0.000   0.000   0.000  1.00 20.00           O\n"
    assert asyncio.run(mod.evaluate(_task(0), _Session(pdb))) == [0.25]


def test_extra_residues_reduce_jaccard():
    exp = _expected_5()
    extra = {("A", 1)} | exp  # add a residue not in the pocket
    score = asyncio.run(mod.evaluate(_task(0), _Session(_ideal_pdb(extra))))[0]
    assert 0.4 < score < 1.0
