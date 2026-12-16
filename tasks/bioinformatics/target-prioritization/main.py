"""LifeSci-CUA bioinformatics task T1/T8: integrative target prioritization."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from runners.bioinfo_lib import parse_csv, to_csv  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
IN_DIR, OUT_DIR = "/home/cua/data", "/home/cua/out"

DESCRIPTION = """你是一名靶点发现与评估研究员。输入 /home/cua/data/evidence.csv 包含 18 个候选基因的：
gene, gwas_p（GWAS 最小 p 值）, depmap_effect（DepMap CRISPR 效应，越负越依赖）, expression_specificity（0-1 组织特异性）, baseline_expression（正常组织基础表达 TPM）, tractability_score（0-1 可成药性）, safety_penalty（0-1 安全性惩罚，越高越危险）。

请按以下确定性规则完成端到端靶点优先级评价（可用 Python 3 标准库）：
1. 准入过滤：仅保留 baseline_expression >= 1.0 且 safety_penalty <= 0.6 的基因进入排序（其余不进入排名）。
2. 在准入基因集合内，对以下 5 个分量分别做 min-max 归一化到 [0,1]（min-max: (x-min)/(max-min)）：
   G = -log10(gwas_p)；D = -depmap_effect；E = expression_specificity；T = tractability_score；S = safety_penalty。
3. 综合分 composite = 0.35*G_norm + 0.25*D_norm + 0.20*E_norm + 0.20*T_norm - 0.15*S_norm。
4. 按 composite 降序排名（并列按基因名字母序），rank 从 1 开始。
5. 对每个基因计算 4 个正贡献：genetics=0.35*G_norm, dependency=0.25*D_norm, specificity=0.20*E_norm, tractability=0.20*T_norm；top_evidence = 贡献最大的证据名称（并列按 genetics > dependency > specificity > tractability 顺序）。

交付物（写到 /home/cua/out/）：
- target_ranking.csv：列 rank,gene,composite,genetics_score,dependency_score,specificity_score,tractability_score,safety_penalty（仅准入基因；其中各 *_score 列填对应归一化后的 G_norm/D_norm/E_norm/T_norm，safety_penalty 填 S_norm）
- shortlist.json：{"n_eligible": int, "top10": [{"rank": int, "gene": str, "composite": float, "top_evidence": str}, ...]}（按排名取前 10，若不足 10 则全部）
- summary.json：{"top_gene": str, "top_composite": float}
数值保留至少 4 位小数。"""


def _load():
    return parse_csv((ASSETS / "evidence.csv").read_text(encoding="utf-8"))


def _minmax(vals):
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-12:
        return [0.0 for _ in vals]
    return [(v - lo) / (hi - lo) for v in vals]


def _analyze():
    rows = _load()
    elig = [r for r in rows if float(r["baseline_expression"]) >= 1.0 and float(r["safety_penalty"]) <= 0.6]
    G = _minmax([-math.log10(float(r["gwas_p"])) for r in elig])
    D = _minmax([-float(r["depmap_effect"]) for r in elig])
    E = _minmax([float(r["expression_specificity"]) for r in elig])
    T = _minmax([float(r["tractability_score"]) for r in elig])
    S = _minmax([float(r["safety_penalty"]) for r in elig])
    out = []
    for i, r in enumerate(elig):
        contrib = {
            "genetics": 0.35 * G[i],
            "dependency": 0.25 * D[i],
            "specificity": 0.20 * E[i],
            "tractability": 0.20 * T[i],
        }
        comp = sum(contrib.values()) - 0.15 * S[i]
        order = ["genetics", "dependency", "specificity", "tractability"]
        best = max(order, key=lambda k: (contrib[k], -order.index(k)))
        out.append({
            "gene": r["gene"], "composite": comp,
            "genetics_score": G[i], "dependency_score": D[i], "specificity_score": E[i],
            "tractability_score": T[i], "safety_penalty": S[i], "top_evidence": best,
        })
    out.sort(key=lambda x: (-x["composite"], x["gene"]))
    for rank, r in enumerate(out, 1):
        r["rank"] = rank
    top10 = [
        {"rank": r["rank"], "gene": r["gene"], "composite": round(r["composite"], 4), "top_evidence": r["top_evidence"]}
        for r in out[:10]
    ]
    summary = {"top_gene": out[0]["gene"], "top_composite": round(out[0]["composite"], 4)}
    shortlist = {"n_eligible": len(elig), "top10": top10}
    return out, shortlist, summary


def _fmt_rank(rows):
    return to_csv([
        {"rank": r["rank"], "gene": r["gene"], "composite": f"{r['composite']:.4f}",
         "genetics_score": f"{r['genetics_score']:.4f}", "dependency_score": f"{r['dependency_score']:.4f}",
         "specificity_score": f"{r['specificity_score']:.4f}", "tractability_score": f"{r['tractability_score']:.4f}",
         "safety_penalty": f"{r['safety_penalty']:.4f}"}
        for r in rows
    ], ["rank", "gene", "composite", "genetics_score", "dependency_score", "specificity_score",
        "tractability_score", "safety_penalty"])


@cb.tasks_config
def load():
    return [
        cb.Task(
            task_id="target-prioritization",
            description=DESCRIPTION,
            metadata={"difficulty": "hard", "workflow": "T1,T8", "domain": "bioinformatics"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900}},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    await session.write_file(f"{IN_DIR}/evidence.csv", (ASSETS / "evidence.csv").read_text(encoding="utf-8"))


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    ranking, shortlist, summary = _analyze()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    await session.write_file(f"{OUT_DIR}/target_ranking.csv", _fmt_rank(ranking))
    await session.write_file(f"{OUT_DIR}/shortlist.json", json.dumps(shortlist, indent=2) + "\n")
    await session.write_file(f"{OUT_DIR}/summary.json", json.dumps(summary, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    ranking, shortlist, summary = _analyze()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    r_txt = await _read("target_ranking.csv")
    if r_txt:
        try:
            got = parse_csv(r_txt)
            if [r["gene"] for r in got] == [r["gene"] for r in ranking]:
                score += 0.35
                if all(abs(float(g["composite"]) - e["composite"]) <= 0.002 for g, e in zip(got, ranking)):
                    score += 0.20
        except Exception:
            pass

    sl_txt = await _read("shortlist.json")
    if sl_txt:
        try:
            got = json.loads(sl_txt)
            top = got.get("top10", [])
            ok = got.get("n_eligible") == shortlist["n_eligible"] and len(top) == len(shortlist["top10"])
            if ok:
                for g, e in zip(top, shortlist["top10"]):
                    if g.get("gene") != e["gene"] or g.get("top_evidence") != e["top_evidence"]:
                        ok = False
                    if abs(float(g.get("composite", -9)) - e["composite"]) > 0.002:
                        ok = False
            if ok:
                score += 0.30
        except Exception:
            pass

    s_txt = await _read("summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            if got.get("top_gene") == summary["top_gene"] and abs(float(got.get("top_composite", -9)) - summary["top_composite"]) <= 0.002:
                score += 0.15
        except Exception:
            pass
    return [round(score, 3)]
