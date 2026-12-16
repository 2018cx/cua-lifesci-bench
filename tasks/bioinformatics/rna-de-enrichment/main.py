"""LifeSci-CUA bioinformatics task D3: bulk RNA-seq DE + pathway enrichment."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from runners.bioinfo_lib import bh_fdr, hypergeom_sf, mean, parse_csv, to_csv, welch_ttest  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
IN_DIR = "/home/cua/data"
OUT_DIR = "/home/cua/out"

VARIANTS = [{"name": "default"}]

DESCRIPTION = """你是一名计算生物学研究员。输入数据在 /home/cua/data/：
- counts.csv：30 个基因 × 12 个样本（C1-C6 为 control，D1-D6 为 disease）的原始 RNA-seq counts
- samples.csv：sample, group
- pathways.json：4 条通路的基因集合

请完成端到端差异表达与通路富集分析，并严格按以下定义计算（可用 Python 3 标准库）：
1. 每个样本的 library size = 该样本在 counts.csv 中所有基因的原始 count 之和；CPM = count/library_size*1e6。
2. 对每个基因计算 log2(CPM+1)，log2FC = disease 组均值 − control 组均值。
3. 对每个基因在 log2(CPM+1) 上做双侧 Welch t 检验得到 pvalue；对全部 30 个基因做 Benjamini-Hochberg 校正得到 FDR。
4. 显著差异基因（DEG）：|log2FC| >= 1.0 且 FDR < 0.05。
5. 通路富集：以 DEG 基因集合与每条通路基因集合做单侧超几何检验（over-representation，P(X >= overlap)，N=counts.csv 中全部 30 个基因，K=pathway_size，n=DEG 总数），对 4 条通路做 BH 校正得到 qvalue；overlap >= 2 且 qvalue < 0.05 记为 enriched。

交付物（全部写到 /home/cua/out/）：
- deg.csv：列 gene,log2fc,pvalue,fdr,significant（true/false），包含全部 30 个基因
- enrichment.csv：列 pathway,pathway_size,overlap,pvalue,qvalue,enriched（true/false）
- summary.json：{"n_genes": int, "n_sig_up": int, "n_sig_down": int, "top_pathway": 通路名（overlap>=2 中 pvalue 最小者，并列按字母序）, "top_pathway_qvalue": float}
数值保留至少 4 位小数。"""


def _load():
    counts = parse_csv((ASSETS / "counts.csv").read_text(encoding="utf-8"))
    samples = parse_csv((ASSETS / "samples.csv").read_text(encoding="utf-8"))
    pathways = json.loads((ASSETS / "pathways.json").read_text(encoding="utf-8"))
    return counts, samples, pathways


def _analyze():
    counts, samples, pathways = _load()
    group = {r["sample"]: r["group"] for r in samples}
    genes = [r["gene"] for r in counts]
    sample_cols = list(group.keys())
    lib = {s: sum(float(r[s]) for r in counts) for s in sample_cols}
    logcpm = {g: {} for g in genes}
    for r in counts:
        g = r["gene"]
        for s in sample_cols:
            cpm = float(r[s]) / lib[s] * 1e6
            logcpm[g][s] = math.log2(cpm + 1.0)
    case = [s for s in sample_cols if group[s] == "disease"]
    ctrl = [s for s in sample_cols if group[s] == "control"]
    deg_rows = []
    for g in genes:
        a = [logcpm[g][s] for s in case]
        b = [logcpm[g][s] for s in ctrl]
        lfc = mean(a) - mean(b)
        t, p = welch_ttest(a, b)
        deg_rows.append({"gene": g, "log2fc": lfc, "pvalue": p, "fdr": 0.0})
    qs = bh_fdr([r["pvalue"] for r in deg_rows])
    for r, q in zip(deg_rows, qs):
        r["fdr"] = q
        r["significant"] = "true" if (abs(r["log2fc"]) >= 1.0 and q < 0.05) else "false"
    sig = {r["gene"] for r in deg_rows if r["significant"] == "true"}
    n_all = len(genes)
    enr_rows = []
    for pname in sorted(pathways):
        pgenes = [g for g in pathways[pname] if g in set(genes)]
        overlap = len(sig & set(pgenes))
        p = hypergeom_sf(overlap, n_all, len(pgenes), len(sig))
        enr_rows.append({"pathway": pname, "pathway_size": len(pgenes), "overlap": overlap, "pvalue": p})
    eqs = bh_fdr([r["pvalue"] for r in enr_rows])
    for r, q in zip(enr_rows, eqs):
        r["qvalue"] = q
        r["enriched"] = "true" if (r["overlap"] >= 2 and q < 0.05) else "false"
    cands = [r for r in enr_rows if r["overlap"] >= 2]
    top = min(cands, key=lambda r: (r["pvalue"], r["pathway"])) if cands else None
    summary = {
        "n_genes": n_all,
        "n_sig_up": sum(1 for r in deg_rows if r["significant"] == "true" and r["log2fc"] > 0),
        "n_sig_down": sum(1 for r in deg_rows if r["significant"] == "true" and r["log2fc"] < 0),
        "top_pathway": top["pathway"] if top else "",
        "top_pathway_qvalue": top["qvalue"] if top else 0.0,
    }
    return deg_rows, enr_rows, summary


def _fmt_deg(rows):
    return to_csv([
        {"gene": r["gene"], "log2fc": f"{r['log2fc']:.4f}", "pvalue": f"{r['pvalue']:.6g}",
         "fdr": f"{r['fdr']:.6g}", "significant": r["significant"]}
        for r in rows
    ], ["gene", "log2fc", "pvalue", "fdr", "significant"])


def _fmt_enr(rows):
    return to_csv([
        {"pathway": r["pathway"], "pathway_size": r["pathway_size"], "overlap": r["overlap"],
         "pvalue": f"{r['pvalue']:.6g}", "qvalue": f"{r['qvalue']:.6g}", "enriched": r["enriched"]}
        for r in rows
    ], ["pathway", "pathway_size", "overlap", "pvalue", "qvalue", "enriched"])


@cb.tasks_config
def load():
    return [
        cb.Task(
            task_id="rna-de-enrichment",
            description=DESCRIPTION,
            metadata={"difficulty": "hard", "workflow": "D3", "domain": "bioinformatics"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900}},
        )
        for _ in VARIANTS
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    for name in ("counts.csv", "samples.csv", "pathways.json"):
        await session.write_file(f"{IN_DIR}/{name}", (ASSETS / name).read_text(encoding="utf-8"))
    await session.run_command("echo ready > " + IN_DIR + "/READY", check=False)


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    deg_rows, enr_rows, summary = _analyze()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    await session.write_file(f"{OUT_DIR}/deg.csv", _fmt_deg(deg_rows))
    await session.write_file(f"{OUT_DIR}/enrichment.csv", _fmt_enr(enr_rows))
    await session.write_file(f"{OUT_DIR}/summary.json", json.dumps(summary, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    deg_rows, enr_rows, summary = _analyze()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    deg_txt = await _read("deg.csv")
    if deg_txt:
        try:
            got = {r["gene"]: r for r in parse_csv(deg_txt)}
            exp_sig = {r["gene"] for r in deg_rows if r["significant"] == "true"}
            got_sig = {g for g, r in got.items() if str(r.get("significant", "")).strip().lower() == "true"}
            if got_sig == exp_sig:
                score += 0.30
            lfc_ok = all(
                abs(float(got[r["gene"]]["log2fc"]) - r["log2fc"]) <= max(0.02, 0.02 * abs(r["log2fc"]))
                for r in deg_rows if r["gene"] in got and _is_float(got[r["gene"]].get("log2fc"))
            ) and len(got) == len(deg_rows)
            if lfc_ok:
                score += 0.20
            fdr_ok = all(
                abs(float(got[r["gene"]]["fdr"]) - r["fdr"]) <= max(0.005, 0.25 * r["fdr"] + 0.002)
                for r in deg_rows if r["gene"] in got and _is_float(got[r["gene"]].get("fdr"))
            ) and len(got) == len(deg_rows)
            if fdr_ok:
                score += 0.15
        except Exception:
            pass

    enr_txt = await _read("enrichment.csv")
    if enr_txt:
        try:
            got = {r["pathway"]: r for r in parse_csv(enr_txt)}
            ok = len(got) == len(enr_rows)
            for r in enr_rows:
                g = got.get(r["pathway"], {})
                if str(g.get("enriched", "")).strip().lower() != r["enriched"]:
                    ok = False
                if int(float(g.get("overlap", -1))) != r["overlap"]:
                    ok = False
                if abs(float(g.get("qvalue", -1)) - r["qvalue"]) > max(0.01, 0.05 * r["qvalue"] + 0.002):
                    ok = False
            if ok:
                score += 0.20
        except Exception:
            pass

    sum_txt = await _read("summary.json")
    if sum_txt:
        try:
            got = json.loads(sum_txt)
            if (got.get("n_genes") == summary["n_genes"]
                    and got.get("n_sig_up") == summary["n_sig_up"]
                    and got.get("n_sig_down") == summary["n_sig_down"]
                    and got.get("top_pathway") == summary["top_pathway"]
                    and abs(float(got.get("top_pathway_qvalue", -1)) - summary["top_pathway_qvalue"]) <= 0.01):
                score += 0.15
        except Exception:
            pass
    return [round(score, 3)]


def _is_float(x):
    try:
        float(x)
        return True
    except Exception:
        return False
