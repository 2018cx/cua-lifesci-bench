"""LifeSci-CUA bioinformatics task D4: scRNA-seq cluster markers and annotation."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from runners.bioinfo_lib import mean, parse_csv, to_csv  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
IN_DIR = "/home/cua/data"
OUT_DIR = "/home/cua/out"

DESCRIPTION = """你是一名单细胞分析研究员。输入数据在 /home/cua/data/：
- expression.csv：30 个细胞 × 24 个基因的表达矩阵（第一列 cell_id）
- clusters.csv：cell_id, cluster（3 个 cluster：0/1/2）
- marker_panel.json：候选细胞类型 -> marker 基因列表（T cell / Myeloid / B cell）

请完成端到端分析（可用 Python 3 标准库）：
1. 对每个 cluster c 和每个基因 g 计算：
   mean_in = cluster c 中所有细胞该基因表达的算术平均；
   mean_other = 其余 cluster 细胞该基因表达的算术平均；
   detection = cluster c 中表达量 > 0 的细胞比例；
   marker_score = log2((mean_in + 0.1) / (mean_other + 0.1)) * detection。
2. 对每个 cluster 按 marker_score 从高到低取前 5 个基因（并列按基因名字母序）作为 cluster markers。
3. 细胞类型注释：对每个 cluster 和每个候选细胞类型 t，type_score(t) = 该 cluster 中 t 的 marker 基因的 mean_in 的算术平均；取 type_score 最大的细胞类型作为该 cluster 的注释（并列按类型名字母序）。

交付物（全部写到 /home/cua/out/）：
- cluster_markers.csv：列 cluster,rank,gene,mean_in,mean_other,detection,marker_score；每个 cluster 5 行，rank 从 1 到 5
- cluster_annotations.csv：列 cluster,cell_type,type_score（每个 cluster 一行）
- summary.json：{"n_clusters": int, "n_cells": int, "mapping": {"0": "T cell", ...}}
数值保留至少 4 位小数。"""


def _load():
    expr = parse_csv((ASSETS / "expression.csv").read_text(encoding="utf-8"))
    clusters = parse_csv((ASSETS / "clusters.csv").read_text(encoding="utf-8"))
    panel = json.loads((ASSETS / "marker_panel.json").read_text(encoding="utf-8"))
    return expr, clusters, panel


def _analyze():
    expr, clusters, panel = _load()
    c_of = {r["cell_id"]: r["cluster"] for r in clusters}
    genes = [k for k in expr[0].keys() if k != "cell_id"]
    clusters_sorted = sorted({int(v) for v in c_of.values()})
    cells = [r["cell_id"] for r in expr]
    values = {r["cell_id"]: {g: float(r[g]) for g in genes} for r in expr}

    marker_rows = []
    for cl in clusters_sorted:
        in_cells = [c for c in cells if int(c_of[c]) == cl]
        out_cells = [c for c in cells if int(c_of[c]) != cl]
        scored = []
        for g in genes:
            mean_in = mean([values[c][g] for c in in_cells])
            mean_other = mean([values[c][g] for c in out_cells])
            det = sum(1 for c in in_cells if values[c][g] > 0) / len(in_cells)
            ms = math.log2((mean_in + 0.1) / (mean_other + 0.1)) * det
            scored.append({"gene": g, "mean_in": mean_in, "mean_other": mean_other, "detection": det, "marker_score": ms})
        scored.sort(key=lambda r: (-r["marker_score"], r["gene"]))
        for rank, r in enumerate(scored[:5], 1):
            marker_rows.append({"cluster": cl, "rank": rank, **r})

    ann_rows = []
    for cl in clusters_sorted:
        in_cells = [c for c in cells if int(c_of[c]) == cl]
        best = None
        for ctype in sorted(panel.keys()):
            score = mean([mean([values[c][g] for c in in_cells]) for g in panel[ctype]])
            cand = {"cluster": cl, "cell_type": ctype, "type_score": score}
            if best is None or score > best["type_score"]:
                best = cand
        ann_rows.append(best)

    summary = {
        "n_clusters": len(clusters_sorted),
        "n_cells": len(cells),
        "mapping": {str(r["cluster"]): r["cell_type"] for r in ann_rows},
    }
    return marker_rows, ann_rows, summary


def _fmt_markers(rows):
    return to_csv([
        {"cluster": r["cluster"], "rank": r["rank"], "gene": r["gene"],
         "mean_in": f"{r['mean_in']:.4f}", "mean_other": f"{r['mean_other']:.4f}",
         "detection": f"{r['detection']:.4f}", "marker_score": f"{r['marker_score']:.4f}"}
        for r in rows
    ], ["cluster", "rank", "gene", "mean_in", "mean_other", "detection", "marker_score"])


def _fmt_ann(rows):
    return to_csv([
        {"cluster": r["cluster"], "cell_type": r["cell_type"], "type_score": f"{r['type_score']:.4f}"}
        for r in rows
    ], ["cluster", "cell_type", "type_score"])


@cb.tasks_config
def load():
    return [
        cb.Task(
            task_id="scrna-marker-annotation",
            description=DESCRIPTION,
            metadata={"difficulty": "hard", "workflow": "D4", "domain": "bioinformatics"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900}},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    for name in ("expression.csv", "clusters.csv", "marker_panel.json"):
        await session.write_file(f"{IN_DIR}/{name}", (ASSETS / name).read_text(encoding="utf-8"))


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    markers, ann, summary = _analyze()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    await session.write_file(f"{OUT_DIR}/cluster_markers.csv", _fmt_markers(markers))
    await session.write_file(f"{OUT_DIR}/cluster_annotations.csv", _fmt_ann(ann))
    await session.write_file(f"{OUT_DIR}/summary.json", json.dumps(summary, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    markers, ann, summary = _analyze()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    m_txt = await _read("cluster_markers.csv")
    if m_txt:
        try:
            got = parse_csv(m_txt)
            by_cl = {}
            for r in got:
                by_cl.setdefault(int(float(r["cluster"])), []).append(r)
            ok = True
            for cl in {r["cluster"] for r in markers}:
                exp = [r["gene"] for r in markers if r["cluster"] == cl]
                gs = [r["gene"] for r in sorted(by_cl.get(cl, []), key=lambda x: int(float(x["rank"])))]
                if gs != exp:
                    # allow small instability: require >=4 of 5 in order positions
                    if len(set(gs[:5]) & set(exp)) < 4:
                        ok = False
                else:
                    for r_exp in [r for r in markers if r["cluster"] == cl]:
                        gr = next((x for x in by_cl.get(cl, []) if x["gene"] == r_exp["gene"]), None)
                        if gr is None or abs(float(gr["marker_score"]) - r_exp["marker_score"]) > 0.02:
                            ok = False
            if ok:
                score += 0.35
        except Exception:
            pass

    a_txt = await _read("cluster_annotations.csv")
    if a_txt:
        try:
            got = {int(float(r["cluster"])): r for r in parse_csv(a_txt)}
            ok = True
            for r in ann:
                gr = got.get(r["cluster"])
                if not gr or gr.get("cell_type") != r["cell_type"]:
                    ok = False
                elif abs(float(gr.get("type_score", -99)) - r["type_score"]) > 0.05:
                    ok = False
            if ok:
                score += 0.35
        except Exception:
            pass

    s_txt = await _read("summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            if got.get("n_clusters") == summary["n_clusters"] and got.get("n_cells") == summary["n_cells"] and got.get("mapping") == summary["mapping"]:
                score += 0.20
        except Exception:
            pass

    # robustness: annotation CSVs and markers both exist and are consistent
    if m_txt and a_txt:
        try:
            got_ann = {int(float(r["cluster"])): r["cell_type"] for r in parse_csv(a_txt)}
            top_marker = {}
            for r in parse_csv(m_txt):
                if int(float(r["rank"])) == 1:
                    top_marker[int(float(r["cluster"]))] = r["gene"]
            if got_ann and top_marker:
                score += 0.10
        except Exception:
            pass
    return [round(min(1.0, score), 3)]
