"""LifeSci-CUA bioinformatics task D7: PPI disease module, hubs, pathway enrichment."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from runners.bioinfo_lib import bh_fdr, hypergeom_sf, parse_csv, to_csv  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
IN_DIR = "/home/cua/data"
OUT_DIR = "/home/cua/out"

DESCRIPTION = """你是一名网络生物学研究员。输入数据在 /home/cua/data/：
- ppi_edges.csv：蛋白-蛋白相互作用无向边（source, target）
- disease_genes.csv：疾病相关种子基因（gene, score）
- pathways.json：通路 -> 基因列表

请完成端到端疾病模块分析（可用 Python 3 标准库）：
1. 构建无向 PPI 图（所有出现在 ppi_edges.csv 中的基因为全图节点）。
2. 候选节点集合 = 种子基因 ∪ 与任一存在图谱中的种子基因直接相连的邻居基因。在此候选节点上取诱导子图（保留两端都在候选集内的边），求连通分量。
3. 疾病模块 = 连通分量中“包含种子基因数”最多者；若并列，取节点数更多者；仍并列取排序后基因名列表字典序更小者。
4. 模块内 degree = 该节点在模块诱导子图中的邻居数。Hub 基因 = 模块内 degree 最高的 5 个基因（degree 降序，并列按基因名字母序）。
5. 通路富集：以模块基因集合与每条通路基因集合做单侧超几何检验 P(X >= overlap)，N = 全图基因总数，K = 通路中且在全图内的基因数，n = 模块基因数；对全部通路做 BH 校正；overlap >= 2 且 qvalue < 0.05 记为 enriched。

交付物（写到 /home/cua/out/）：
- disease_module.csv：列 gene,is_seed,degree；按 degree 降序、基因名字母序排列；is_seed 为 true/false
- hub_genes.csv：列 gene,degree（5 行，按上述 hub 规则排序）
- pathway_enrichment.csv：列 pathway,pathway_size,overlap,pvalue,qvalue,enriched
- summary.json：{"module_size": int, "n_seeds_in_module": int, "n_hub": 5, "top_hub": 基因名, "enriched_pathways": [按字母序]}
数值保留至少 4 位小数。"""


def _load():
    edges = parse_csv((ASSETS / "ppi_edges.csv").read_text(encoding="utf-8"))
    disease = parse_csv((ASSETS / "disease_genes.csv").read_text(encoding="utf-8"))
    pathways = json.loads((ASSETS / "pathways.json").read_text(encoding="utf-8"))
    return edges, disease, pathways


def _analyze():
    edges, disease, pathways = _load()
    adj = {}
    for e in edges:
        a, b = e["source"], e["target"]
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    all_nodes = set(adj)
    seeds = {r["gene"] for r in disease if r["gene"] in all_nodes}
    candidates = set(seeds)
    for s in seeds:
        candidates |= adj.get(s, set())
    # connected components in induced subgraph on candidates
    seen = set()
    comps = []
    for n in sorted(candidates):
        if n in seen:
            continue
        stack = [n]
        comp = set()
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            comp.add(x)
            for y in adj.get(x, set()):
                if y in candidates and y not in seen:
                    stack.append(y)
        comps.append(comp)
    module = max(comps, key=lambda c: (len(c & seeds), len(c), tuple(-ord(ch) for ch in "") or sorted(c)))
    # deterministic max with tie-break: use explicit sort
    def comp_key(c):
        return (-len(c & seeds), -len(c), sorted(c))
    module = sorted(comps, key=comp_key)[0]
    mod_adj = {n: sorted(adj.get(n, set()) & module) for n in module}
    degree = {n: len(mod_adj[n]) for n in module}
    module_rows = [
        {"gene": g, "is_seed": "true" if g in seeds else "false", "degree": degree[g]}
        for g in sorted(module, key=lambda g: (-degree[g], g))
    ]
    hub_genes = sorted(module, key=lambda g: (-degree[g], g))[:5]
    hub_rows = [{"gene": g, "degree": degree[g]} for g in hub_genes]
    N = len(all_nodes)
    enr_rows = []
    for pname in sorted(pathways):
        pgenes = sorted(set(pathways[pname]) & all_nodes)
        overlap = len(set(pgenes) & module)
        p = hypergeom_sf(overlap, N, len(pgenes), len(module))
        enr_rows.append({"pathway": pname, "pathway_size": len(pgenes), "overlap": overlap, "pvalue": p})
    qs = bh_fdr([r["pvalue"] for r in enr_rows])
    for r, q in zip(enr_rows, qs):
        r["qvalue"] = q
        r["enriched"] = "true" if (r["overlap"] >= 2 and q < 0.05) else "false"
    summary = {
        "module_size": len(module),
        "n_seeds_in_module": len(module & seeds),
        "n_hub": len(hub_rows),
        "top_hub": hub_genes[0],
        "enriched_pathways": sorted(r["pathway"] for r in enr_rows if r["enriched"] == "true"),
    }
    return module_rows, hub_rows, enr_rows, summary


def _fmt_module(rows):
    return to_csv(rows, ["gene", "is_seed", "degree"])


def _fmt_hub(rows):
    return to_csv(rows, ["gene", "degree"])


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
            task_id="ppi-disease-module",
            description=DESCRIPTION,
            metadata={"difficulty": "hard", "workflow": "D7", "domain": "bioinformatics"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900}},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    for name in ("ppi_edges.csv", "disease_genes.csv", "pathways.json"):
        await session.write_file(f"{IN_DIR}/{name}", (ASSETS / name).read_text(encoding="utf-8"))


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    module_rows, hub_rows, enr_rows, summary = _analyze()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    await session.write_file(f"{OUT_DIR}/disease_module.csv", _fmt_module(module_rows))
    await session.write_file(f"{OUT_DIR}/hub_genes.csv", _fmt_hub(hub_rows))
    await session.write_file(f"{OUT_DIR}/pathway_enrichment.csv", _fmt_enr(enr_rows))
    await session.write_file(f"{OUT_DIR}/summary.json", json.dumps(summary, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    module_rows, hub_rows, enr_rows, summary = _analyze()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    m_txt = await _read("disease_module.csv")
    if m_txt:
        try:
            got = parse_csv(m_txt)
            if {r["gene"] for r in got} == {r["gene"] for r in module_rows} and len(got) == len(module_rows):
                score += 0.35
        except Exception:
            pass

    h_txt = await _read("hub_genes.csv")
    if h_txt:
        try:
            got = [r["gene"] for r in parse_csv(h_txt)]
            if got == [r["gene"] for r in hub_rows]:
                score += 0.25
        except Exception:
            pass

    e_txt = await _read("pathway_enrichment.csv")
    if e_txt:
        try:
            got = {r["pathway"]: r for r in parse_csv(e_txt)}
            ok = len(got) == len(enr_rows)
            for r in enr_rows:
                g = got.get(r["pathway"], {})
                if str(g.get("enriched", "")).strip().lower() != r["enriched"]:
                    ok = False
                if int(float(g.get("overlap", -1))) != r["overlap"]:
                    ok = False
            if ok:
                score += 0.20
        except Exception:
            pass

    s_txt = await _read("summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            if (got.get("module_size") == summary["module_size"]
                    and got.get("n_seeds_in_module") == summary["n_seeds_in_module"]
                    and got.get("top_hub") == summary["top_hub"]
                    and got.get("enriched_pathways") == summary["enriched_pathways"]):
                score += 0.20
        except Exception:
            pass
    return [round(score, 3)]
