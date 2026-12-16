"""Offline contract tests: oracle passes, missing outputs score 0, corrupt output drops."""
import asyncio
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("task_main", HERE / "main.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class MockSession:
    def __init__(self):
        self.files = {}

    async def run_command(self, cmd, check=False, timeout=None):
        return {"stdout": "", "stderr": "", "return_code": 0}

    async def write_file(self, path, content):
        self.files[path] = content

    async def write_bytes(self, path, content):
        self.files[path] = content

    async def read_file(self, path):
        return self.files[path]

    async def file_exists(self, path):
        return path in self.files


def _task():
    return mod.load()[0]


def test_task_config():
    tasks = mod.load()
    assert len(tasks) == 1
    t = tasks[0]
    assert t.description and t.task_id
    assert t.computer["provider"] == "native"
    assert t.computer["setup_config"]["os_type"] == "linux"


def test_oracle_passes_real_checker():
    s = MockSession()
    asyncio.run(mod.solve(_task(), s))
    assert s.files, "solve() wrote no deliverables"
    assert asyncio.run(mod.evaluate(_task(), s)) == [1.0]


def test_missing_outputs_score_zero():
    s = MockSession()
    assert asyncio.run(mod.evaluate(_task(), s)) == [0.0]


def test_removing_one_deliverable_drops_score():
    s = MockSession()
    asyncio.run(mod.solve(_task(), s))
    key = sorted(s.files.keys())[0]
    del s.files[key]
    assert asyncio.run(mod.evaluate(_task(), s))[0] < 1.0


def test_partial_corruption_does_not_pass():
    s = MockSession()
    asyncio.run(mod.solve(_task(), s))
    # corrupt every text deliverable into a nonsense string
    for k in list(s.files):
        s.files[k] = "not,a,valid\noutput\n"
    assert asyncio.run(mod.evaluate(_task(), s))[0] < 1.0
