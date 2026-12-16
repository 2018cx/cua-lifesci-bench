"""ImageJ SA-beta-gal positive-area fraction task (LifeSci-CUA seed).

The agent works entirely through the ImageJ/Fiji GUI: open the supplied
micrograph, threshold the blue SA-beta-gal positive signal, measure the
area fraction, and export a results CSV. Verification is privileged and
out-of-band: it parses the exported CSV from the sandbox filesystem, so
hardcoding a number without producing the file cannot pass.

Two variants guard against memorised click sequences: they use different
input images with different expected area-fraction ranges.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

import cua_bench as cb

_TASK_DIR = Path(__file__).resolve().parent
OUT_CSV = "/home/cua/output/sabgal_results.csv"

# Variant-specific seed data and the acceptance window for %Area.
TASK_VARIANTS = [
    {
        "name": "fieldA",
        "image": "field_A.tif",
        "min_area_pct": 12.0,
        "max_area_pct": 18.0,
        "description": (
            "ImageJ is open with field_A.tif. Threshold the blue SA-beta-gal "
            "positive regions, run Measure with Area and Area fraction enabled, "
            "and export the results table as CSV to " + OUT_CSV
        ),
    },
    {
        "name": "fieldB",
        "image": "field_B.tif",
        "min_area_pct": 30.0,
        "max_area_pct": 38.0,
        "description": (
            "ImageJ is open with field_B.tif (a denser senescent field). "
            "Threshold the blue SA-beta-gal positive regions, measure the area "
            "fraction, and export the results table as CSV to " + OUT_CSV
        ),
    },
]


@cb.tasks_config(split="train")
def load():
    return [
        cb.Task(
            description=v["description"],
            metadata=v,
            computer={
                "provider": "native",
                "setup_config": {"os_type": "linux", "width": 1920, "height": 1080},
            },
        )
        for v in TASK_VARIANTS
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command("mkdir -p /home/cua/output /home/cua/input", check=False)
    await session.run_command("rm -f " + OUT_CSV, check=False)
    # Seed micrographs ship with the task; copy them into the sandbox.
    image_name = task_cfg.metadata["image"]
    local = _TASK_DIR / "setup" / image_name
    if local.exists():
        await session.write_bytes("/home/cua/input/" + image_name, local.read_bytes())
    # Launch Fiji headless GUI placeholder; real image wiring happens in the
    # desktop image (documented in README). This keeps setup deterministic.
    await session.run_command("echo ready > /home/cua/input/READY", check=False)


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    """Oracle: write the expected ImageJ results CSV directly (reference answer)."""
    pct = 15.0 if task_cfg.metadata["name"] == "fieldA" else 34.0
    await session.run_command("mkdir -p /home/cua/output", check=False)
    await session.write_file(OUT_CSV, f"Area,Mean,%Area\n262144,98.4,{pct:.1f}\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    if not await session.file_exists(OUT_CSV):
        return [0.0]
    raw = await session.read_file(OUT_CSV)
    return [1.0 if _verify_csv(raw, task_cfg.metadata) else 0.0]


def _verify_csv(raw: str, metadata: dict) -> bool:
    """Privileged checker: parse the ImageJ results CSV and validate %Area."""
    reader = csv.DictReader(io.StringIO(raw))
    if reader.fieldnames is None:
        return False
    # ImageJ exports "%Area" (exact header) when Area fraction is selected.
    header = next((h for h in reader.fieldnames if h.strip().lower() in ("%area", "area fraction")), None)
    if header is None:
        return False
    rows = list(reader)
    if not rows:
        return False
    try:
        value = float(rows[0][header])
    except (TypeError, ValueError):
        return False
    return float(metadata["min_area_pct"]) <= value <= float(metadata["max_area_pct"])
