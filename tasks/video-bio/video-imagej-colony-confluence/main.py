"""Video-derived task: video-imagej-colony-confluence (ImageJ + LibreOffice)."""
from __future__ import annotations
import sys
from pathlib import Path
import cua_bench as cb
BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
_TOOLS = Path(__file__).resolve().parents[1] / '_tools'
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
from runners.video_imagej_family import load_task, setup_task, solve_task, evaluate_task  # noqa: E402
from task_configs import IMAGEJ, build_description  # noqa: E402

HERE = Path(__file__).resolve().parent
SLUG = HERE.name
CFG = dict(IMAGEJ[SLUG])
CFG['description'] = build_description(CFG)

@cb.tasks_config
def load():
    return load_task(HERE, CFG)

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await setup_task(task_cfg, session, HERE, CFG)

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    await solve_task(task_cfg, session, HERE, CFG)

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    return await evaluate_task(task_cfg, session, HERE, CFG)
