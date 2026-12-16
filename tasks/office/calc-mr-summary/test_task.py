"""Tests for the LibreOffice Calc MR-summary task: checker only."""

import asyncio
import importlib.util
import io
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock

_MAIN = Path(__file__).resolve().parent / "main.py"
spec = importlib.util.spec_from_file_location("calc_task", _MAIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class _Session:
    def __init__(self, binary=None):
        self._binary = binary or {}
        self.file_exists = AsyncMock(side_effect=lambda p: p in self._binary)
        self.read_bytes = AsyncMock(side_effect=lambda p: self._binary[p])


def _ods(genes, with_chart=True, with_condition=True) -> bytes:
    rows = "".join(f"<table:table-row><table:table-cell><text:p>{g}</text:p></table:table-cell></table:table-row>" for g in genes)
    cond = '<table:condition-source table:condition="of:cell-is()"/>' if with_condition else ""
    content = (
        '<?xml version="1.0"?><office:document-content '
        'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'
        f"<office:body><office:spreadsheet><table:table>{cond}{rows}</table:table></office:spreadsheet></office:body>"
        "</office:document-content>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        zf.writestr("content.xml", content)
        if with_chart:
            zf.writestr("Object 1/content.xml", "<chart/>")
    return buf.getvalue()


def test_variants_registered():
    tasks = mod.load()
    assert len(tasks) == 2
    assert {t.metadata["name"] for t in tasks} == {"mr_liver", "mr_kidney"}


def test_missing_file_zero():
    meta = mod.TASK_VARIANTS[0]
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), _Session())) == [0.0]


def test_full_pass():
    meta = mod.TASK_VARIANTS[0]
    ods = _ods(meta["genes"])
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), _Session({mod.OUT_ODS: ods}))) == [1.0]


def test_missing_chart_fails():
    meta = mod.TASK_VARIANTS[0]
    ods = _ods(meta["genes"], with_chart=False)
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), _Session({mod.OUT_ODS: ods}))) == [0.0]


def test_missing_condition_fails():
    meta = mod.TASK_VARIANTS[1]
    ods = _ods(meta["genes"], with_condition=False)
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), _Session({mod.OUT_ODS: ods}))) == [0.0]


def test_gene_loss_fails():
    meta = mod.TASK_VARIANTS[0]
    ods = _ods(meta["genes"][:-1])  # drop one gene
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), _Session({mod.OUT_ODS: ods}))) == [0.0]


def test_corrupt_zip_fails():
    meta = mod.TASK_VARIANTS[0]
    assert asyncio.run(
        mod.evaluate(type("T", (), {"metadata": meta})(), _Session({mod.OUT_ODS: b"not a zip"}))
    ) == [0.0]
