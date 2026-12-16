"""LifeSci-CUA bioinformatics task P1/P3: drug-target selectivity and repurposing."""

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

DESCRIPTION = """你是一名药物发现数据科学家。输入数据在 /home/cua/data/：
- drug_properties.csv：8 个药物的 drug_id, drug_name, mw, logp, hbd, hba
- drug_target_affinity.csv：drug_id, target, affinity_nm（每条为药物-靶点亲和力，nM；同一药物有多个靶点）
- target_disease.csv：target, disease_assoc（0-1 疾病关联证据强度）

请完成端到端分析（可用 Python 3 标准库）：
1. 对每条亲和力记录计算 pChEMBL = 9 - log10(affinity_nm)。
2. 对每个药物：primary_target = 亲和力最小（数值最小 nM）的靶点；best_affinity_nm = 该靶点的亲和力；pchembl = 9 - log10(best_affinity_nm)；selectivity_fold = 第二小亲和力 / 最小亲和力（按靶点去重后排序；若只有一个靶点则记 0）。
3. druglike = true 当且仅当 mw <= 500 且 logp <= 5 且 hbd <= 5 且 hba <= 10。
4. 重定位候选：仅在 druglike 药物中，为每个靶点选出对该靶点 pChEMBL 最高的药物（并列按 drug_id 字母序）；score = pChEMBL × disease_assoc；按 score 降序、target 字母序、drug_id 字母序排名（rank 从 1 开始）。

交付物（写到 /home/cua/out/）：
- drug_profile.csv：列 drug_id,drug_name,primary_target,best_affinity_nm,pchembl,selectivity_fold,druglike（按 drug_id 升序，8 行）
- repurposing_candidates.csv：列 rank,target,drug_id,drug_name,pchembl,disease_assoc,score
- summary.json：{"n_drugs": 8, "n_druglike": int, "top_target": 第一名候选的 target, "top_drug": 第一名候选的 drug_id, "top_score": float}
数值保留至少 4 位小数。"""


def _load():
    props = parse_csv((ASSETS / "drug_properties.csv").read_text(encoding="utf-8"))
    aff = parse_csv((ASSETS / "drug_target_affinity.csv").read_text(encoding="utf-8"))
    td = parse_csv((ASSETS / "target_disease.csv").read_text(encoding="utf-8"))
    return props, aff, td


def _analyze():
    props, aff, td = _load()
    assoc = {r["target"]: float(r["disease_assoc"]) for r in td}
    by_drug = {}
    for r in aff:
        by_drug.setdefault(r["drug_id"], []).append({"target": r["target"], "aff": float(r["affinity_nm"])})
    prof = []
    druglike = {}
    prop_by = {r["drug_id"]: r for r in props}
    for d in sorted(props, key=lambda r: r["drug_id"]):
        did = d["drug_id"]
        rows = sorted(by_drug.get(did, []), key=lambda x: (x["aff"], x["target"]))
        best = rows[0]
        second = rows[1] if len(rows) > 1 else None
        pchembl = 9.0 - math.log10(best["aff"])
        fold = (second["aff"] / best["aff"]) if second else 0.0
        dl = (float(d["mw"]) <= 500 and float(d["logp"]) <= 5 and float(d["hbd"]) <= 5 and float(d["hba"]) <= 10)
        druglike[did] = dl
        prof.append({
            "drug_id": did, "drug_name": d["drug_name"], "primary_target": best["target"],
            "best_affinity_nm": best["aff"], "pchembl": pchembl, "selectivity_fold": fold,
            "druglike": "true" if dl else "false",
        })
    # repurposing candidates: per target, best pChEMBL among druglike drugs
    cands = []
    for target in sorted(assoc):
        best = None
        for did, rows in by_drug.items():
            if not druglike.get(did, False):
                continue
            for r in rows:
                if r["target"] != target:
                    continue
                pc = 9.0 - math.log10(r["aff"])
                if best is None or pc > best["pchembl"] or (pc == best["pchembl"] and did < best["drug_id"]):
                    best = {"target": target, "drug_id": did, "drug_name": prop_by[did]["drug_name"],
                            "pchembl": pc, "disease_assoc": assoc[target], "score": pc * assoc[target]}
        if best:
            cands.append(best)
    cands.sort(key=lambda r: (-r["score"], r["target"], r["drug_id"]))
    for i, r in enumerate(cands, 1):
        r["rank"] = i
    summary = {
        "n_drugs": len(props),
        "n_druglike": sum(1 for v in druglike.values() if v),
        "top_target": cands[0]["target"] if cands else "",
        "top_drug": cands[0]["drug_id"] if cands else "",
        "top_score": round(cands[0]["score"], 4) if cands else 0.0,
    }
    return prof, cands, summary


def _fmt_prof(rows):
    return to_csv([
        {"drug_id": r["drug_id"], "drug_name": r["drug_name"], "primary_target": r["primary_target"],
         "best_affinity_nm": f"{r['best_affinity_nm']:.4f}", "pchembl": f"{r['pchembl']:.4f}",
         "selectivity_fold": f"{r['selectivity_fold']:.4f}", "druglike": r["druglike"]}
        for r in rows
    ], ["drug_id", "drug_name", "primary_target", "best_affinity_nm", "pchembl", "selectivity_fold", "druglike"])


def _fmt_cands(rows):
    return to_csv([
        {"rank": r["rank"], "target": r["target"], "drug_id": r["drug_id"], "drug_name": r["drug_name"],
         "pchembl": f"{r['pchembl']:.4f}", "disease_assoc": f"{r['disease_assoc']:.4f}", "score": f"{r['score']:.4f}"}
        for r in rows
    ], ["rank", "target", "drug_id", "drug_name", "pchembl", "disease_assoc", "score"])


@cb.tasks_config
def load():
    return [
        cb.Task(
            task_id="drug-target-selectivity",
            description=DESCRIPTION,
            metadata={"difficulty": "hard", "workflow": "P1,P3", "domain": "bioinformatics"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900}},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    for name in ("drug_properties.csv", "drug_target_affinity.csv", "target_disease.csv"):
        await session.write_file(f"{IN_DIR}/{name}", (ASSETS / name).read_text(encoding="utf-8"))


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    prof, cands, summary = _analyze()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    await session.write_file(f"{OUT_DIR}/drug_profile.csv", _fmt_prof(prof))
    await session.write_file(f"{OUT_DIR}/repurposing_candidates.csv", _fmt_cands(cands))
    await session.write_file(f"{OUT_DIR}/summary.json", json.dumps(summary, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    prof, cands, summary = _analyze()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    p_txt = await _read("drug_profile.csv")
    if p_txt:
        try:
            got = {r["drug_id"]: r for r in parse_csv(p_txt)}
            ok = len(got) == len(prof)
            for e in prof:
                g = got.get(e["drug_id"])
                if not g:
                    ok = False
                    continue
                if g.get("primary_target") != e["primary_target"] or str(g.get("druglike", "")).lower() != e["druglike"]:
                    ok = False
                elif abs(float(g.get("pchembl", -9)) - e["pchembl"]) > 0.005:
                    ok = False
                elif abs(float(g.get("selectivity_fold", -9)) - e["selectivity_fold"]) > max(0.05, 0.01 * e["selectivity_fold"]):
                    ok = False
            if ok:
                score += 0.35
        except Exception:
            pass

    c_txt = await _read("repurposing_candidates.csv")
    if c_txt:
        try:
            got = parse_csv(c_txt)
            ok = len(got) == len(cands)
            for g, e in zip(got, cands):
                if g.get("target") != e["target"] or g.get("drug_id") != e["drug_id"]:
                    ok = False
                elif abs(float(g.get("score", -9)) - e["score"]) > 0.01:
                    ok = False
            if ok:
                score += 0.35
        except Exception:
            pass

    s_txt = await _read("summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            ok = (got.get("n_drugs") == summary["n_drugs"] and got.get("n_druglike") == summary["n_druglike"]
                  and got.get("top_target") == summary["top_target"] and got.get("top_drug") == summary["top_drug"])
            if ok and abs(float(got.get("top_score", -9)) - summary["top_score"]) <= 0.01:
                score += 0.30
        except Exception:
            pass
    return [round(score, 3)]
