"""Measure dark signal in synthetic 8-bit microscopy fields in ImageJ."""
from __future__ import annotations

import csv
import io
import math
import os
from pathlib import Path

import cua_bench as cb
from PIL import Image, UnidentifiedImageError

_TASK_DIR = Path(__file__).resolve().parent
OUT_CSV = "/home/cua/output/sabgal_results.csv"
OUT_MASK = "/home/cua/output/sabgal_mask.png"
OPEN_MACRO = "/tmp/sabgal_open.ijm"
ORACLE_MACRO = "/tmp/sabgal_oracle.ijm"
READY = "/tmp/sabgal_imagej_ready"
TASK_VARIANTS = [
    {
        "name": name,
        "image": image,
        "description": (
            f"Using ImageJ, measure the whole-field area fraction of the dark signal "
            f"in {image}. Threshold grayscale values 0–120 inclusive. Export a one-row "
            f"ImageJ Results CSV including %Area to {OUT_CSV}. Save the corresponding "
            f"full-size binary mask with white signal on black background to {OUT_MASK}."
        ),
    }
    for name, image in [("fieldA", "field_A.tif"), ("fieldB", "field_B.tif")]
]


@cb.tasks_config(split="train")
def load():
    return [
        cb.Task(
            description=v["description"], metadata=v,
            computer={"provider": "native", "setup_config": {
                "os_type": "linux", "width": 1920, "height": 1080,
                "image": os.environ.get("LIFESCI_DESKTOP_IMAGE", "localhost:5000/lifesci-gui:1.4"),
            }},
        )
        for v in TASK_VARIANTS
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    image = task_cfg.metadata["image"]
    source = (_TASK_DIR / "setup" / image).read_bytes()
    await session.run_command(
        f"command -v imagej >/dev/null && mkdir -p /home/cua/output /home/cua/input"
        f" && rm -f {OUT_CSV} {OUT_MASK} {READY}", check=True,
    )
    await session.write_bytes(f"/home/cua/input/{image}", source)
    await session.write_file(OPEN_MACRO,
        f'open("/home/cua/input/{image}");\nFile.saveString(getTitle(), "{READY}");\n')
    await session.run_command(
        f"nohup imagej -macro {OPEN_MACRO} >/tmp/sabgal-imagej.log 2>&1 </dev/null &",
        check=True,
    )
    await session.run_command(
        f'for i in $(seq 1 60); do if test -f {READY} && '
        f'grep -Fxq {image} {READY}; then exit 0; fi; sleep 1; done; '
        'cat /tmp/sabgal-imagej.log >&2; exit 1',
        check=True,
    )


def _oracle_macro(image: str, csv_path: str = OUT_CSV, mask_path: str = OUT_MASK) -> str:
    return f'''if (isOpen("{image}")) selectWindow("{image}");
else open("/home/cua/input/{image}");
run("Select None");
setThreshold(0, 120);
run("Set Measurements...", "area area_fraction redirect=None decimal=6");
run("Clear Results");
run("Measure");
saveAs("Results", "{csv_path}");
setOption("BlackBackground", true);
run("Convert to Mask");
saveAs("PNG", "{mask_path}");
'''


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    """Run the measurement and exports through the graphical ImageJ instance."""
    await session.write_file(ORACLE_MACRO, _oracle_macro(task_cfg.metadata["image"]))
    await session.run_command(
        f"nohup imagej -macro {ORACLE_MACRO} >/tmp/sabgal-oracle.log 2>&1 </dev/null &",
        check=True,
    )
    await session.run_command(
        f'for i in $(seq 1 60); do if test -s {OUT_CSV} && test -s {OUT_MASK}; '
        'then exit 0; fi; sleep 1; done; cat /tmp/sabgal-oracle.log >&2; exit 1',
        check=True,
    )


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    if not all([await session.file_exists(p) for p in (OUT_CSV, OUT_MASK)]):
        return [0.0]
    source = (_TASK_DIR / "setup" / task_cfg.metadata["image"]).read_bytes()
    raw = await session.read_file(OUT_CSV)
    mask = await session.read_bytes(OUT_MASK)
    return [float(_verify_artifacts(raw, mask, source))]


def _verify_artifacts(raw: str, mask: bytes, source: bytes) -> bool:
    if len(raw) > 16_384 or len(mask) > 2_000_000:
        return False
    try:
        with Image.open(io.BytesIO(source)) as image, Image.open(io.BytesIO(mask)) as out:
            if out.format != "PNG" or out.size != image.size or out.n_frames != 1:
                return False
            if out.mode not in ("1", "L", "P", "RGB") or "transparency" in out.info:
                return False
            gray = out.convert("L")
            if out.convert("RGB").tobytes() != gray.convert("RGB").tobytes():
                return False
            lut = [255 if x <= 120 else 0 for x in range(256)]
            gold = image.convert("L").point(lut)
            if gray.tobytes() != gold.tobytes():
                return False
            expected_pct = 100 * gold.histogram()[255] / (image.width * image.height)
        rows = list(csv.reader(io.StringIO(raw, newline=""), strict=True))
        if len(rows) != 2 or len(rows[0]) != len(rows[1]):
            return False
        fields = [x.strip().lower() for x in rows[0]]
        hits = [i for i, x in enumerate(fields) if x in ("%area", "area fraction")]
        if len(hits) != 1:
            return False
        value = float(rows[1][hits[0]])
        return math.isfinite(value) and abs(value - expected_pct) <= 0.005
    except (UnidentifiedImageError, OSError, ValueError, csv.Error, Image.DecompressionBombError):
        return False
