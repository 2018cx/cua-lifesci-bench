"""Unit tests for the ScienceBoard -> cua-bench adapter.

All tests use a mock DesktopSession; no sandbox or image is required.
Run: .venv/bin/pytest runners/test_scienceboard_adapter.py -q
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from runners.scienceboard_adapter import (
    UnsupportedSpec,
    compile_spec,
    execute_evaluate,
    load_spec,
    render_main_py,
    write_task_dir,
)

REPO = Path(__file__).resolve().parents[1]
SB_CHIMERAX_A01 = (
    REPO.parent
    / "env-synthesis-refs/repos/OS-Copilot__ScienceBoard/tasks/VM/ChimeraX/A-01.json"
)


class MockSession:
    """Minimal DesktopSession surface used by execute_evaluate."""

    def __init__(self, files: dict[str, str], state_tree: dict):
        self._files = files
        self.state_tree = state_tree
        self.file_exists = AsyncMock(side_effect=lambda p: p in self._files)
        self.read_file = AsyncMock(side_effect=lambda p: self._files[p])


def test_compile_real_chimerax_a01():
    spec = load_spec(SB_CHIMERAX_A01)
    compiled = compile_spec(spec)
    assert compiled.app_type == "ChimeraX"
    assert "2OLX" in compiled.instruction
    assert compiled.evaluate_specs[0]["type"] == "states"
    script = compiled.shell_setup_script()
    assert "set -u" in script
    assert "chimerax" in script  # launch rendered


def test_states_value_match_and_miss():
    spec = {
        "type": "ChimeraX",
        "instruction": "x",
        "initialize": [],
        "evaluate": [
            {"type": "states", "key": "models._name", "value": "2olx"},
            {"type": "states", "key": "models._name", "value": "other"},
        ],
    }
    compiled = compile_spec(spec)
    session = MockSession({}, {"models._name": "2olx"})
    import asyncio

    scores = asyncio.run(execute_evaluate(compiled, session))
    assert scores == [1.0, 0.0]


def test_states_null_means_absence():
    spec = {
        "type": "ChimeraX",
        "instruction": "x",
        "initialize": [],
        "evaluate": [{"type": "states", "key": "models._leftover", "value": None}],
    }
    compiled = compile_spec(spec)
    import asyncio

    ok = asyncio.run(execute_evaluate(compiled, MockSession({}, {})))
    assert ok == [1.0]


def test_states_pattern_and_lambda_key():
    spec = {
        "type": "ChimeraX",
        "instruction": "x",
        "initialize": [],
        "evaluate": [
            {"type": "states", "key": "lambda k: k.endswith('._name')", "pattern": "^2o"},
        ],
    }
    compiled = compile_spec(spec)
    import asyncio

    hit = asyncio.run(
        execute_evaluate(compiled, MockSession({}, {"a._name": "2olx session"}))
    )
    miss = asyncio.run(execute_evaluate(compiled, MockSession({}, {"a._name": "nope"})))
    assert hit == [1.0] and miss == [0.0]


def test_file_source_target_and_existence():
    spec = {
        "type": "TeXstudio",
        "instruction": "x",
        "initialize": [],
        "evaluate": [
            {"type": "file", "path": "/tmp/a.tex", "source": "xxx.xx", "target": "109.03"},
            {"type": "file", "path": "/tmp/b.txt"},
        ],
    }
    compiled = compile_spec(spec)
    import asyncio

    good = asyncio.run(
        execute_evaluate(
            compiled,
            MockSession({"/tmp/a.tex": "angle xxx.xx = 109.03 deg", "/tmp/b.txt": "z"}, {}),
        )
    )
    bad = asyncio.run(
        execute_evaluate(
            compiled, MockSession({"/tmp/a.tex": "unchanged xxx.xx", "/tmp/b.txt": "z"}, {})
        )
    )
    assert good == [1.0, 1.0]
    assert bad[0] == 0.0


def test_info_check():
    spec = {
        "type": "ChimeraX",
        "instruction": "x",
        "initialize": [],
        "evaluate": [{"type": "info", "key": "log.lines", "value": ["open 2olx", "turn y 1"]}],
    }
    compiled = compile_spec(spec)
    import asyncio

    ok = asyncio.run(
        execute_evaluate(
            compiled, MockSession({}, {"log.lines": ["open 2olx", "turn y 1", "color"]})
        )
    )
    bad = asyncio.run(execute_evaluate(compiled, MockSession({}, {"log.lines": ["open 2olx"]})))
    assert ok == [1.0] and bad == [0.0]


def test_unsupported_evaluate_rejected():
    spec = {
        "type": "TeXstudio",
        "instruction": "x",
        "initialize": [],
        "evaluate": [{"type": "compile", "path": "/tmp", "file": "main"}],
    }
    with pytest.raises(UnsupportedSpec):
        compile_spec(spec)


def test_unsupported_initialize_rejected():
    spec = {
        "type": "X",
        "instruction": "x",
        "initialize": [{"func": "teleport"}],
        "evaluate": [{"type": "file", "path": "/tmp/x"}],
    }
    with pytest.raises(UnsupportedSpec):
        compile_spec(spec)


def test_write_task_dir_roundtrip(tmp_path):
    out = write_task_dir(SB_CHIMERAX_A01, tmp_path / "chimerax-a01")
    assert (out / "main.py").exists()
    assert (out / "task.spec.json").exists()
    main_py = (out / "main.py").read_text()
    assert "cb.tasks_config" in main_py and "execute_evaluate" in main_py
    reloaded = compile_spec(json.loads((out / "task.spec.json").read_text()))
    assert reloaded.app_type == "ChimeraX"


def test_render_main_py_is_valid_python(tmp_path):
    import ast

    code = render_main_py(SB_CHIMERAX_A01)
    ast.parse(code)

def test_app_manager_funcs_compile_as_hooks():
    spec = {
        "type": "ChimeraX",
        "instruction": "x",
        "initialize": [
            {"func": "launch", "command": ["chimerax"], "wait": 7.5},
            {"func": "open", "name": "3ppd"},
            {"func": "turn", "axis": "y", "angle": 1},
        ],
        "evaluate": [{"type": "states", "key": "m._name", "value": "3ppd"}],
    }
    compiled = compile_spec(spec)
    script = compiled.shell_setup_script()
    assert "app-hook open" in script and '"name": "3ppd"' in script
    assert "app-hook turn" in script

