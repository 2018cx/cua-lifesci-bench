"""LifeSci-CUA bioinformatics task T2/T3: constraint + tissue specificity target triage."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from runners.bioinfo_lib import parse_csv, tau_specificity, to_csv  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
IN_DIR, OUT_DIR = "/home/cua/data", "/home/cua/out"

DESCRIPTION = """你是一名靶点遗传学与表达评估研究员。输入数据在 /home/cua/data/：
- constraint.csv：18 个基因的 gnomAD 约束指标（gene, oe_lof, oe_lof_upper, pLI, missense_z）
- expression.csv：同一批基因在 5 个组织（Liver, Lung, Heart, Brain, Kidney）的 TPM

请完成端到端分析（可用 Python 3 标准库）：
1. 对每个基因计算组织特异性指数 Tau：tau = Σ_i(1 - x_i / x_max) / (n - 1)，其中 x_i 为各组织 TPM，x_max 为最大 TPM，n=5；若 x_max=0 则 tau=0。
2. max_tissue = TPM 最大的组织（并列取组织名字母序靠前者），max_tpm = 该组织 TPM，liver_tpm = Liver 组织 TPM。
3. 准入条件（eligible=true 当且仅当同时满足）：oe_lof_upper <= 0.35 且 liver_tpm >= 1.0 且 tau >= 0.6。
4. 候选靶点列表：仅 eligible 基因，按 oe_lof_upper 升序、tau 降序、基因名字母序排序，rank 从 1 开始。

交付物（写到 /home/cua/out/）：
- target_specificity.csv：列 gene,oe_lof_upper,max_tissue,max_tpm,liver_tpm,tau,eligible（全部 18 个基因，按 gene 字母序）
- candidates.json：{"n_eligible": int, "candidates": [{"rank": int, "gene": str, "oe_lof_upper": float, "tau": float}, ...]}
- summary.json：{"top_candidate": 排名第一的基因名, "n_candidates": int}
数值保留至少 4 位小数。"""


def _load():
    cons = parse_csv((ASSETS / "constraint.csv").read_text(encoding="utf-8"))
    expr = parse_csv((ASSETS / "expression.csv").read_text(encoding="utf-8"))
    return cons, expr


def _analyze():
    cons, expr = _load()
    expr_by = {r["gene"]: r for r in expr}
    tissues = [k for k in expr[0].keys() if k != "gene"]
    rows = []
    for c in cons:
        g = c["gene"]
        e = expr_by[g]
        tpms = {t: float(e[t]) for t in tissues}
        xmax = max(tpms.values())
        max_tissue = sorted(tissues, key=lambda t: (-tpms[t], t))[0]
        tau = tau_specificity([tpms[t] for t in tissues])
        liver = tpms.get("Liver", 0.0)
        loeuf = float(c["oe_lof_upper"])
        eligible = loeuf <= 0.35 and liver >= 1.0 and tau >= 0.6
        rows.append({
            "gene": g, "oe_lof_upper": loeuf, "max_tissue": max_tissue, "max_tpm": tpms[max_tissue],
            "liver_tpm": liver, "tau": tau, "eligible": "true" if eligible else "false",
        })
    rows.sort(key=lambda r: r["gene"])
    cands = sorted([r for r in rows if r["eligible"] == "true"], key=lambda r: (r["oe_lof_upper"], -r["tau"], r["gene"]))
    cand_list = [
        {"rank": i + 1, "gene": r["gene"], "oe_lof_upper": round(r["oe_lof_upper"], 4), "tau": round(r["tau"], 4)}
        for i, r in enumerate(cands)
    ]
    candidates = {"n_eligible": len(cands), "candidates": cand_list}
    summary = {"top_candidate": cands[0]["gene"] if cands else "", "n_candidates": len(cands)}
    return rows, candidates, summary


def _fmt_rows(rows):
    return to_csv([
        {"gene": r["gene"], "oe_lof_upper": f"{r['oe_lof_upper']:.4f}", "max_tissue": r["max_tissue"],
         "max_tpm": f"{r['max_tpm']:.4f}", "liver_tpm": f"{r['liver_tpm']:.4f}", "tau": f"{r['tau']:.4f}",
         "eligible": r["eligible"]}
        for r in rows
    ], ["gene", "oe_lof_upper", "max_tissue", "max_tpm", "liver_tpm", "tau", "eligible"])


@cb.tasks_config
def load():
    return [
        cb.Task(
            task_id="target-constraint-specificity",
            description=DESCRIPTION,
            metadata={"difficulty": "hard", "workflow": "T2,T3", "domain": "bioinformatics"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900}},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    for name in ("constraint.csv", "expression.csv"):
        await session.write_file(f"{IN_DIR}/{name}", (ASSETS / name).read_text(encoding="utf-8"))


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    rows, candidates, summary = _analyze()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    await session.write_file(f"{OUT_DIR}/target_specificity.csv", _fmt_rows(rows))
    await session.write_file(f"{OUT_DIR}/candidates.json", json.dumps(candidates, indent=2) + "\n")
    await session.write_file(f"{OUT_DIR}/summary.json", json.dumps(summary, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    rows, candidates, summary = _analyze()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    t_txt = await _read("target_specificity.csv")
    if t_txt:
        try:
            got = {r["gene"]: r for r in parse_csv(t_txt)}
            exp_elig = {r["gene"] for r in rows if r["eligible"] == "true"}
            got_elig = {g for g, r in got.items() if str(r.get("eligible", "")).strip().lower() == "true"}
            if got_elig == exp_elig:
                score += 0.35
            tau_ok = len(got) == len(rows) and all(
                abs(float(got[r["gene"]]["tau"]) - r["tau"]) <= 0.005 for r in rows if r["gene"] in got
            )
            if tau_ok:
                score += 0.25
        except Exception:
            pass

    c_txt = await _read("candidates.json")
    if c_txt:
        try:
            got = json.loads(c_txt)
            gl = got.get("candidates", [])
            if got.get("n_eligible") == candidates["n_eligible"] and len(gl) == len(candidates["candidates"]):
                ok = True
                for g, e in zip(gl, candidates["candidates"]):
                    if g.get("gene") != e["gene"] or abs(float(g.get("oe_lof_upper", -9)) - e["oe_lof_upper"]) > 0.001:
                        ok = False
                if ok:
                    score += 0.25
        except Exception:
            pass

    s_txt = await _read("summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            if got.get("top_candidate") == summary["top_candidate"] and got.get("n_candidates") == summary["n_candidates"]:
                score += 0.15
        except Exception:
            pass
    return [round(score, 3)]
