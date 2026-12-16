"""Auto-generated cua-bench task from ScienceBoard spec A-04.json.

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
            metadata={"app_type": _COMPILED.app_type, "steps": _COMPILED.steps},
            computer={
                "provider": "native",
                "setup_config": {"os_type": "linux", "width": 1920, "height": 1080},
            },
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg, session: cb.DesktopSession):
    await session.run_command(_COMPILED.shell_setup_script(), check=False)


@cb.evaluate_task(split="train")
async def evaluate(task_cfg, session: cb.DesktopSession) -> list[float]:
    return await execute_evaluate(_COMPILED, session)
