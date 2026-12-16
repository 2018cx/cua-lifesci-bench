"""Tests for the Cytoscape MCODE task: checker logic only, no sandbox."""

import asyncio
import importlib.util
import struct
import zlib
from pathlib import Path
from unittest.mock import AsyncMock

_MAIN = Path(__file__).resolve().parent / "main.py"
spec = importlib.util.spec_from_file_location("cyto_task", _MAIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class _Session:
    def __init__(self, text=None, binary=None):
        self._text = text or {}
        self._binary = binary or {}
        self.file_exists = AsyncMock(
            side_effect=lambda p: p in self._text or p in self._binary
        )
        self.read_file = AsyncMock(side_effect=lambda p: self._text[p])
        self.read_bytes = AsyncMock(side_effect=lambda p: self._binary[p])


def _png(width: int, height: int) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\xff\x00\x00" * width for _ in range(height))
    return sig + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def test_variants_have_distinct_seeds():
    tasks = mod.load()
    assert len(tasks) == 2
    names = {t.metadata["name"] for t in tasks}
    assert names == {"ppi_senescence", "ppi_inflammation"}


def test_missing_summary_zero():
    meta = mod.TASK_VARIANTS[0]
    score = asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), _Session()))
    assert score == [0.0]


def test_full_pass_with_valid_cluster_and_png():
    csv_text = "cluster,node_count,score\n1,5,4.2\n2,2,1.0\n"
    session = _Session(
        text={mod.SUMMARY_CSV: csv_text},
        binary={mod.NETWORK_PNG: _png(800, 600)},
    )
    meta = mod.TASK_VARIANTS[0]  # min 4 nodes
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), session)) == [1.0]


def test_cluster_too_small_fails():
    csv_text = "cluster,node_count,score\n1,2,1.0\n"
    session = _Session(text={mod.SUMMARY_CSV: csv_text}, binary={mod.NETWORK_PNG: _png(800, 600)})
    meta = mod.TASK_VARIANTS[1]  # min 5 nodes
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), session)) == [0.0]


def test_tiny_png_rejected():
    csv_text = "cluster,node_count,score\n1,6,4.2\n"
    session = _Session(text={mod.SUMMARY_CSV: csv_text}, binary={mod.NETWORK_PNG: _png(100, 80)})
    meta = mod.TASK_VARIANTS[0]
    assert asyncio.run(mod.evaluate(type("T", (), {"metadata": meta})(), session)) == [0.0]


def test_seed_edge_files_planted():
    setup = Path(__file__).resolve().parent / "setup"
    for name in ("ppi_senescence.csv", "ppi_inflammation.csv"):
        lines = (setup / name).read_text().splitlines()
        assert lines[0].startswith("source,target")
        assert len(lines) > 10
