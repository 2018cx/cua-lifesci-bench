"""GUI-centered bioinformatics task D6: ImageJ nuclei quantification."""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import png_info  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
REF = HERE / "reference"
IN_DIR, OUT_DIR = "/home/cua/data", "/home/cua/out"
IMAGE = "localhost:5000/lifesci-gui:1.1"

DESCRIPTION = """你是一名显微图像分析研究员，主要使用 **ImageJ (Fiji)** 图形界面完成分析（Python 只用于少量汇总即可）。
输入图像：/home/cua/data/nuclei.tif（512×512 8-bit 荧光细胞核显微图像，浅色背景 + 深色细胞核）。

请在 ImageJ 桌面软件中完成：
1. File > Open 打开 nuclei.tif；Image > Type > 8-bit（若尚未是 8-bit）。
2. 用 Image > Adjust > Threshold 将深色细胞核设为前景（背景噪声和 2–3 px 小噪点不应计入）。
3. Analyze > Set Measurements 勾选 Area、Mean；Analyze > Analyze Particles，设置 Size = 40–300 px²、Circularity = 0.50–1.00，勾选 Display results 与 Show outlines/Overlay。
4. 将 Results 表保存为 /home/cua/out/nuclei_results.csv（必须含 Area 列，约 30 行数据，对应 30 个细胞核）。
5. 保存带轮廓/overlay 的标注图（File > Save As 或 Image > Overlay > Flatten 后导出 PNG）到 /home/cua/out/nuclei_overlay.png（至少 512×512）。
6. 用少量脚本或表格统计后写出 /home/cua/out/summary.json：{"n_nuclei": 颗粒数, "mean_area": 平均面积 px²}。

所有交付物写到 /home/cua/out/。"""


def _expected():
    return json.loads((REF / "expected.json").read_text(encoding="utf-8"))


@cb.tasks_config
def load():
    return [
        cb.Task(
            task_id="imagej-nuclei-count",
            description=DESCRIPTION,
            metadata={"software": "ImageJ", "workflow": "D6", "domain": "bioinformatics-gui"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900, "image": IMAGE}},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    await session.write_bytes(f"{IN_DIR}/nuclei.tif", (ASSETS / "nuclei.tif").read_bytes())


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    exp = _expected()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    rows = ["Area,Mean"]
    for i, a in enumerate(exp["areas"], 1):
        rows.append(f"{a:.2f},{40 + (i % 5) * 5}")
    await session.write_file(f"{OUT_DIR}/nuclei_results.csv", "\n".join(rows) + "\n")
    from PIL import Image, ImageDraw
    im = Image.open(ASSETS / "nuclei.tif").convert("RGB")
    d = ImageDraw.Draw(im)
    d.rectangle([2, 2, 509, 509], outline=(255, 0, 0), width=2)
    buf = io.BytesIO(); im.save(buf, format="PNG")
    await session.write_bytes(f"{OUT_DIR}/nuclei_overlay.png", buf.getvalue())
    await session.write_file(f"{OUT_DIR}/summary.json", json.dumps({"n_nuclei": exp["n_nuclei"], "mean_area": exp["mean_area"]}, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    exp = _expected()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    csv_txt = await _read("nuclei_results.csv")
    if csv_txt:
        try:
            rows = parse_csv(csv_txt)
            area_col = next((c for c in (rows[0].keys() if rows else []) if c.strip().lower() == "area"), None)
            if area_col:
                areas = []
                for r in rows:
                    try:
                        areas.append(float(r[area_col]))
                    except Exception:
                        pass
                if len(areas) == exp["n_nuclei"]:
                    score += 0.30
                mean_area = sum(areas) / len(areas) if areas else 0.0
                if exp["mean_area"] * 0.85 <= mean_area <= exp["mean_area"] * 1.15 and len(areas) >= 25:
                    score += 0.20
        except Exception:
            pass

    png_bytes = None
    try:
        if await session.file_exists(f"{OUT_DIR}/nuclei_overlay.png"):
            png_bytes = await session.read_bytes(f"{OUT_DIR}/nuclei_overlay.png")
    except Exception:
        png_bytes = None
    if png_bytes:
        info = png_info(png_bytes)
        if info and info[0] >= 512 and info[1] >= 512:
            score += 0.25

    s_txt = await _read("summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            ok = int(got.get("n_nuclei", -1)) == exp["n_nuclei"]
            ma = float(got.get("mean_area", -1))
            if ok and exp["mean_area"] * 0.85 <= ma <= exp["mean_area"] * 1.15:
                score += 0.25
        except Exception:
            pass
    return [round(min(1.0, score), 3)]
