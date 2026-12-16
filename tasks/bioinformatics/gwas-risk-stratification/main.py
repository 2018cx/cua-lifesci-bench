"""LifeSci-CUA bioinformatics task D2/D8: GWAS risk loci + polygenic risk stratification."""

from __future__ import annotations

import json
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

DESCRIPTION = """你是一名统计遗传学研究员。输入数据在 /home/cua/data/：
- gwas_summary.csv：24 个 SNP 的 GWAS 汇总统计（snp, chr, pos, a1, a2, beta, se, p, maf）
- gene_coords.csv：10 个基因的坐标（gene, chr, start, end）
- cohort_genotypes.csv：20 个患者（P01-P20）在每个 SNP 上的风险等位数（0/1/2）

请完成端到端分析（可用 Python 3 标准库）：
1. 全基因组显著 SNP：p < 5e-8。
2. LD clumping：将显著 SNP 按 p 升序（并列按 pos 升序）排序，依次保留；若某个 SNP 与已保留的 index SNP 位于同一染色体且 |pos 差| <= 250000 bp，则丢弃。保留的 SNP 即 index loci（称为 risk loci）。
3. 对每个 index SNP 映射最近基因：基因区间 [start,end] 包含 SNP 时距离为 0，否则取 SNP 到区间端点的最小绝对距离；取距离最小的基因，并列按基因名字母序。
4. 多基因风险评分：对每个患者 PRS = Σ(beta_i × dosage_i)，求和遍历所有 index SNP。
5. 风险分组：按 PRS 从高到低排序，前 5 名记为 high，后 5 名记为 low，其余记为 intermediate。

交付物（写到 /home/cua/out/）：
- risk_loci.csv：列 snp,chr,pos,p,beta,nearest_gene，按 p 升序
- prs.csv：列 patient_id,prs,risk_group，按患者编号排序
- summary.json：{"n_genomewide": 全基因组显著 SNP 总数, "n_loci": index loci 数, "top_locus_gene": p 最小的 index SNP 的最近基因, "n_high": 5, "n_low": 5, "prs_high_mean": float, "prs_low_mean": float}
数值保留至少 4 位小数。"""


def _load():
    gwas = parse_csv((ASSETS / "gwas_summary.csv").read_text(encoding="utf-8"))
    genes = parse_csv((ASSETS / "gene_coords.csv").read_text(encoding="utf-8"))
    cohort = parse_csv((ASSETS / "cohort_genotypes.csv").read_text(encoding="utf-8"))
    return gwas, genes, cohort


def _nearest_gene(snp_chr: int, pos: int, genes):
    cands = []
    for g in genes:
        if int(g["chr"]) != snp_chr:
            continue
        start, end = int(g["start"]), int(g["end"])
        dist = 0 if start <= pos <= end else min(abs(pos - start), abs(pos - end))
        cands.append((dist, g["gene"]))
    return min(cands)[1] if cands else ""


def _analyze():
    gwas, genes, cohort = _load()
    snps = []
    for r in gwas:
        snps.append({
            "snp": r["snp"], "chr": int(r["chr"]), "pos": int(r["pos"]),
            "p": float(r["p"]), "beta": float(r["beta"]),
        })
    gw = sorted([s for s in snps if s["p"] < 5e-8], key=lambda s: (s["p"], s["pos"]))
    kept = []
    for s in gw:
        if any(k["chr"] == s["chr"] and abs(k["pos"] - s["pos"]) <= 250000 for k in kept):
            continue
        kept.append(s)
    loci = []
    for s in kept:
        loci.append({**s, "nearest_gene": _nearest_gene(s["chr"], s["pos"], genes)})
    chrom_cols = [c for c in cohort[0].keys() if c != "patient_id"]
    prs_rows = []
    for r in cohort:
        score = sum(k["beta"] * float(r.get(k["snp"], 0)) for k in kept)
        prs_rows.append({"patient_id": r["patient_id"], "prs": score})
    order = sorted(range(len(prs_rows)), key=lambda i: (-prs_rows[i]["prs"], prs_rows[i]["patient_id"]))
    n_high = 5
    n_low = 5
    for rank, idx in enumerate(order):
        if rank < n_high:
            grp = "high"
        elif rank >= len(order) - n_low:
            grp = "low"
        else:
            grp = "intermediate"
        prs_rows[idx]["risk_group"] = grp
    high = [r["prs"] for r in prs_rows if r["risk_group"] == "high"]
    low = [r["prs"] for r in prs_rows if r["risk_group"] == "low"]
    top_locus = min(loci, key=lambda s: s["p"])
    summary = {
        "n_genomewide": len(gw),
        "n_loci": len(loci),
        "top_locus_gene": top_locus["nearest_gene"],
        "n_high": n_high,
        "n_low": n_low,
        "prs_high_mean": mean(high),
        "prs_low_mean": mean(low),
    }
    return loci, prs_rows, summary


def _fmt_loci(rows):
    return to_csv([
        {"snp": r["snp"], "chr": r["chr"], "pos": r["pos"], "p": f"{r['p']:.6g}",
         "beta": f"{r['beta']:.4f}", "nearest_gene": r["nearest_gene"]}
        for r in rows
    ], ["snp", "chr", "pos", "p", "beta", "nearest_gene"])


def _fmt_prs(rows):
    return to_csv([
        {"patient_id": r["patient_id"], "prs": f"{r['prs']:.4f}", "risk_group": r["risk_group"]}
        for r in rows
    ], ["patient_id", "prs", "risk_group"])


@cb.tasks_config
def load():
    return [
        cb.Task(
            task_id="gwas-risk-stratification",
            description=DESCRIPTION,
            metadata={"difficulty": "hard", "workflow": "D2,D8", "domain": "bioinformatics"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900}},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    for name in ("gwas_summary.csv", "gene_coords.csv", "cohort_genotypes.csv"):
        await session.write_file(f"{IN_DIR}/{name}", (ASSETS / name).read_text(encoding="utf-8"))


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    loci, prs, summary = _analyze()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    await session.write_file(f"{OUT_DIR}/risk_loci.csv", _fmt_loci(loci))
    await session.write_file(f"{OUT_DIR}/prs.csv", _fmt_prs(prs))
    await session.write_file(f"{OUT_DIR}/summary.json", json.dumps(summary, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    loci, prs, summary = _analyze()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    l_txt = await _read("risk_loci.csv")
    if l_txt:
        try:
            got = parse_csv(l_txt)
            ok = len(got) == len(loci)
            for g, e in zip(got, loci):
                if g.get("snp") != e["snp"] or g.get("nearest_gene") != e["nearest_gene"]:
                    ok = False
                if abs(float(g.get("beta", -99)) - e["beta"]) > 0.001:
                    ok = False
            if ok:
                score += 0.35
        except Exception:
            pass

    p_txt = await _read("prs.csv")
    if p_txt:
        try:
            got = {r["patient_id"]: r for r in parse_csv(p_txt)}
            ok = len(got) == len(prs)
            for e in prs:
                g = got.get(e["patient_id"])
                if not g or g.get("risk_group") != e["risk_group"]:
                    ok = False
                elif abs(float(g.get("prs", -999)) - e["prs"]) > 0.005:
                    ok = False
            if ok:
                score += 0.35
        except Exception:
            pass

    s_txt = await _read("summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            ok = (got.get("n_genomewide") == summary["n_genomewide"]
                  and got.get("n_loci") == summary["n_loci"]
                  and got.get("top_locus_gene") == summary["top_locus_gene"]
                  and got.get("n_high") == 5 and got.get("n_low") == 5)
            if ok:
                score += 0.30
        except Exception:
            pass
    return [round(score, 3)]
