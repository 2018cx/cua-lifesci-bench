"""ScienceBoard -> cua-bench adapter (compiler core).

Compiles a ScienceBoard/OSWorld-style three-phase task spec
(initialize -> agent GUI act -> evaluate) into the hooks a cua-bench
native task needs. The compiler is pure and unit-testable with a mock
DesktopSession, so mapping correctness can be verified without pulling any
sandbox image.
"""

from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class UnsupportedSpec(NotImplementedError):
    """Raised when a spec uses a construct this adapter cannot compile."""


_APP_HOOK_PREFIX = "chimerax_"
# ScienceBoard per-app manager calls sent to the running app's control
# interface (e.g. ChimeraX REST), not shell commands. They are recorded as
# app hooks and executed by the task's in-sandbox app manager, not bash.
_APP_MANAGER_FUNCS = frozenset({
    "open", "turn", "download", "destroy", "color", "clear",
    "alphafold_match", "clear_log",
})


@dataclass
class CompiledTask:
    app_type: str
    instruction: str
    steps: int
    version: str
    setup_commands: list[dict[str, Any]] = field(default_factory=list)
    evaluate_specs: list[dict[str, Any]] = field(default_factory=list)

    def shell_setup_script(self) -> str:
        """Render initialize as a bash script run inside the sandbox."""
        lines = ["set -u"]
        for item in self.setup_commands:
            kind = item["func"]
            if kind == "execute":
                lines.append(_render_command(item))
            elif kind == "touch":
                path = shlex.quote(item["path"])
                lines.append("mkdir -p $(dirname " + path + ")")
                lines.append("cat > " + path + " <<'__LIFESCI_EOF__'")
                lines.append(item.get("text", ""))
                lines.append("__LIFESCI_EOF__")
            elif kind == "launch":
                wait = item.get("wait", 2.0)
                lines.append("(" + _render_command(item) + ") &")
                lines.append("sleep " + str(float(wait)))
            elif kind in _APP_MANAGER_FUNCS or str(kind).startswith(_APP_HOOK_PREFIX):
                payload = {k: v for k, v in item.items() if k != "func"}
                lines.append("# app-hook " + str(kind) + " " + json.dumps(payload, ensure_ascii=True))
            else:
                raise UnsupportedSpec("initialize func " + repr(kind))
        return "\n".join(lines) + "\n"


def _render_command(item: dict[str, Any]) -> str:
    command = item["command"]
    if isinstance(command, str) or item.get("shell"):
        return command if isinstance(command, str) else " ".join(shlex.quote(c) for c in command)
    return shlex.join(command)


def load_spec(path: str | Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def compile_spec(spec: dict[str, Any]) -> CompiledTask:
    for required in ("type", "instruction", "initialize", "evaluate"):
        if required not in spec:
            raise UnsupportedSpec("spec missing field " + repr(required))
    compiled = CompiledTask(
        app_type=spec["type"],
        instruction=spec["instruction"],
        steps=int(spec.get("steps", 0)),
        version=str(spec.get("version", "0.1")),
        setup_commands=list(spec["initialize"]),
        evaluate_specs=list(spec["evaluate"]),
    )
    for ev in compiled.evaluate_specs:
        _check_evaluate(ev)
    for item in compiled.setup_commands:
        func = item.get("func")
        allowed = ("execute", "launch", "touch")
        if func not in allowed and func not in _APP_MANAGER_FUNCS \
                and not str(func).startswith(_APP_HOOK_PREFIX):
            raise UnsupportedSpec("initialize func " + repr(func))
    return compiled


def _check_evaluate(ev: dict[str, Any]) -> None:
    etype = ev.get("type")
    if etype == "file":
        if "path" not in ev:
            raise UnsupportedSpec("file evaluate needs path")
    elif etype == "states":
        if "key" not in ev:
            raise UnsupportedSpec("states evaluate needs key")
        if not (("value" in ev) or ("pattern" in ev)):
            raise UnsupportedSpec("states evaluate needs value or pattern")
    elif etype == "info":
        if "key" not in ev or not isinstance(ev.get("value"), list):
            raise UnsupportedSpec("info evaluate needs key and list value")
    else:
        raise UnsupportedSpec("evaluate type " + repr(etype))


# ---------------------------------------------------------------------------
# Evaluate executor (async; runs against a DesktopSession in the sandbox)
# ---------------------------------------------------------------------------


async def execute_evaluate(compiled: CompiledTask, session: Any) -> list[float]:
    """Run the evaluate phase; one binary score per spec entry.

    Session surface required:
      - await session.file_exists(path) -> bool
      - await session.read_file(path) -> str
      - session.state_tree: flattened application state dict, mirroring
        ScienceBoard's current_states (populated by the per-app manager).
    """
    scores: list[float] = []
    state_tree: dict[str, Any] = dict(getattr(session, "state_tree", {}) or {})
    for ev in compiled.evaluate_specs:
        etype = ev["type"]
        if etype == "file":
            scores.append(1.0 if await _check_file(ev, session) else 0.0)
        elif etype == "states":
            scores.append(1.0 if _check_states(ev, state_tree) else 0.0)
        elif etype == "info":
            scores.append(1.0 if _check_info(ev, state_tree) else 0.0)
    return scores


async def _check_file(ev: dict[str, Any], session: Any) -> bool:
    path = ev["path"]
    if not await session.file_exists(path):
        return False
    if "target" not in ev and "source" not in ev:
        return True
    content = await session.read_file(path)
    if "target" in ev:
        if ev.get("source") is not None and ev["source"] not in content:
            return False
        return ev["target"] in content
    return ev["source"] in content


def _safe_eval(expr: str):
    # Specs are local, audited JSON; still no builtins exposed.
    return eval(expr, {"__builtins__": {}}, {})  # noqa: S307


def _check_states(ev: dict[str, Any], states: dict[str, Any]) -> bool:
    key = ev["key"]
    find = ev.get("find")
    if find is not None:
        find_fn = _safe_eval(find)
        meta_keys = [k for k, v in states.items() if find_fn(k, v)]
        if str(key).startswith("lambda"):
            key_fn = _safe_eval(key)
            raw_keys = [key_fn(k) for k in meta_keys]
        else:
            raw_keys = [key]
    elif str(key).startswith("lambda"):
        key_fn = _safe_eval(key)
        raw_keys = [k for k in states if key_fn(k)]
    else:
        raw_keys = [key] if key in states else []

    if "value" in ev and ev["value"] is None:
        return len(raw_keys) == 0
    if not raw_keys:
        return False
    values = [states[k] for k in raw_keys if k in states]
    if not values:
        return False
    if "pattern" in ev:
        return any(
            re.search(ev["pattern"], v if isinstance(v, str) else json.dumps(v))
            for v in values
        )
    return any(v == ev["value"] for v in values)


def _check_info(ev: dict[str, Any], states: dict[str, Any]) -> bool:
    raw = states.get(ev["key"])
    if raw is None:
        return False
    actual = raw if isinstance(raw, list) else [raw]
    return all(token in actual for token in ev["value"])


# ---------------------------------------------------------------------------
# cua-bench task directory emitter
# ---------------------------------------------------------------------------

_MAIN_TEMPLATE = '''"""Auto-generated cua-bench task from ScienceBoard spec {spec_name}.

Self-contained: the compiler is vendored next to this file as
``adapter_compiled.py`` so ``cb run`` can load the task without any project
PYTHONPATH. Regenerate with:
    python -m runners.scienceboard_adapter <spec.json> <out_dir>
"""

import sys
from pathlib import Path

# cb loads this file via importlib, so this directory is not on sys.path:
# add it explicitly so the vendored adapter_compiled resolves.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cua_bench as cb

from adapter_compiled import (
    compile_spec,
    execute_evaluate,
    load_spec,
)

_SPEC_PATH = Path(__file__).resolve().parent / "task.spec.json"
_COMPILED = compile_spec(load_spec(_SPEC_PATH))


@cb.tasks_config(split="train")
def load():
    return [
        cb.Task(
            description=_COMPILED.instruction,
            metadata={{"app_type": _COMPILED.app_type, "steps": _COMPILED.steps}},
            computer={{
                "provider": "native",
                "setup_config": {{"os_type": "linux", "width": 1920, "height": 1080}},
            }},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg, session: cb.DesktopSession):
    await session.run_command(_COMPILED.shell_setup_script(), check=False)


@cb.evaluate_task(split="train")
async def evaluate(task_cfg, session: cb.DesktopSession) -> list[float]:
    return await execute_evaluate(_COMPILED, session)
'''


def render_main_py(spec_path: Path) -> str:
    return _MAIN_TEMPLATE.format(spec_name=spec_path.name)


def write_task_dir(spec_path: str | Path, out_dir: str | Path) -> Path:
    spec_path = Path(spec_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = load_spec(spec_path)
    compile_spec(spec)  # fail early on unsupported constructs
    (out_dir / "task.spec.json").write_text(
        json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "main.py").write_text(render_main_py(spec_path), encoding="utf-8")
    # Vendor the compiler so the task directory is self-contained for cb run.
    adapter_src = Path(__file__).resolve().parent / "scienceboard_adapter.py"
    (out_dir / "adapter_compiled.py").write_text(adapter_src.read_text(encoding="utf-8"), encoding="utf-8")
    return out_dir

