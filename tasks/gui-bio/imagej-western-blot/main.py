"""GUI-centered bioinformatics task D6/P3: ImageJ western blot + LibreOffice chart."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import build_ods, ods_has_chart  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / "assets", HERE / "reference"
IN_DIR, OUT_DIR = "/home/cua/data", "/home/cua/out"
IMAGE = "localhost:5000/lifesci-gui:1.1"

DESCRIPTION = """你是一名分子生物学实验分析员。主要使用 **ImageJ** 定量免疫印迹条带，并在 **LibreOffice Calc** 中作图（脚本只用于少量计算）。
输入：/home/cua/data/blot.tif（420×320 8-bit 灰度 Western blot 图像，4 条泳道 L1–L4；上排 y≈105 为目标蛋白条带，下排 y≈215 为内参 loading control 条带）；/home/cua/data/lanes.csv（lane,label）。

任务步骤：
1. 在 ImageJ GUI 中打开 blot.tif；用矩形选择框（Rectangular selections）分别框住 4 条泳道的目标条带和内参条带（建议大小相同、包含完整条带且避开背景），Analyze > Measure 记录每条带的 Integrated Density（IntDen，扣除背景或使用相同背景扣除方法）。
2. 计算 normalized_ratio = (target_intden / loading_intden)，再以 L1 为基准归一化（L1=1.000）。
3. 把结果保存为 /home/cua/out/blot_quant.csv：列 lane,target_intden,loading_intden,normalized_ratio（4 行，按 L1–L4）。
4. 在 LibreOffice Calc 中打开该 CSV，插入以 lane 为分类、normalized_ratio 为数值的柱状图（bar/column chart），保存为 /home/cua/out/blot_chart.ods（必须含图表对象）。
5. 写出 /home/cua/out/summary.json：{"top_lane": 归一化比值最大的 lane, "top_ratio": 该比值}。
所有交付物写到 /home/cua/out/。"""


def _exp():
    return json.loads((REF / "expected.json").read_text(encoding="utf-8"))


@cb.tasks_config
def load():
    return [cb.Task(task_id="imagej-western-blot", description=DESCRIPTION,
                    metadata={"software": "ImageJ+LibreOffice Calc", "workflow": "D6,P3", "domain": "bioinformatics-gui"},
                    computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900, "image": IMAGE}})]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    await session.write_bytes(f"{IN_DIR}/blot.tif", (ASSETS / "blot.tif").read_bytes())
    await session.write_file(f"{IN_DIR}/lanes.csv", (ASSETS / "lanes.csv").read_text())


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    lines = ["lane,target_intden,loading_intden,normalized_ratio"]
    for lane in e["lanes"]:
        r = e["ratios"][lane]
        lines.append(f"{lane},{1000*r:.1f},1000.0,{r:.4f}")
    await session.write_file(f"{OUT_DIR}/blot_quant.csv", "\n".join(lines) + "\n")
    rows = [["lane", "normalized_ratio"]] + [[l, e["ratios"][l]] for l in e["lanes"]]
    await session.write_bytes(f"{OUT_DIR}/blot_chart.ods", build_ods({"Quant": rows}, chart=True))
    await session.write_file(f"{OUT_DIR}/summary.json", json.dumps({"top_lane": e["top_lane"], "top_ratio": e["top_ratio"]}, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); score = 0.0
    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"): return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception: pass
        return None
    txt = await _read("blot_quant.csv")
    if txt:
        try:
            got = {r["lane"]: float(r["normalized_ratio"]) for r in parse_csv(txt)}
            if set(got) == set(e["lanes"]):
                ok = all(abs(got[l] - e["ratios"][l]) <= max(0.15 * e["ratios"][l], 0.05) for l in e["lanes"])
                if ok: score += 0.40
        except Exception: pass
    try:
        if await session.file_exists(f"{OUT_DIR}/blot_chart.ods"):
            data = await session.read_bytes(f"{OUT_DIR}/blot_chart.ods")
            if ods_has_chart(data): score += 0.35
    except Exception: pass
    s_txt = await _read("summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            if got.get("top_lane") == e["top_lane"] and abs(float(got.get("top_ratio", -1)) - e["top_ratio"]) <= max(0.15 * e["top_ratio"], 0.05):
                score += 0.25
        except Exception: pass
    return [round(score, 3)]
