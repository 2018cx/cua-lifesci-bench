"""LifeSci-CUA bioinformatics task T6: pocket contacts and druggability from 6LU7."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from runners.bioinfo_lib import to_csv  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
IN_DIR, OUT_DIR = "/home/cua/data", "/home/cua/out"

HYDROPHOBIC = {"ALA", "VAL", "LEU", "ILE", "PHE", "TRP", "MET", "PRO"}

DESCRIPTION = """你是一名结构生物学与药物设计研究员。输入 /home/cua/data/6LU7.pdb 是 SARS-CoV-2 主蛋白酶与拟肽抑制剂 N3 的复合物晶体结构（PDB 6LU7）；在该 PDB 文件中 N3 配体位于 C 链（包含 02J/ALA2/VAL3/LEU4/PJE5/0106），蛋白位于 A 链。

请用 Python 3 标准库完成端到端结合口袋分析（不要依赖 ChimeraX/PyMOL）：
1. 配体原子 = PDB 中链 ID 为 C 的所有 ATOM/HETATM 原子（坐标 x,y,z 取第 31-38、39-46、47-54 列）；蛋白残基 = 链 A 的所有 ATOM 残基（按 (resseq, resname) 分组）。
2. 对每个链 A 蛋白残基，计算其所有原子到所有配体原子的最小欧氏距离 min_distance；min_distance <= 4.5 Å 的残基记为口袋残基。
3. 对每个口袋残基统计 hbond_pairs：该残基原子与配体原子中，两端元素均为 N 或 O 且原子间距离 <= 3.5 Å 的原子对数量（元素取 PDB 第 77-78 列去掉空格；若为空则取原子名首字母）。
4. contact_type：hbond_pairs > 0 记为 "hbond"；否则若 resname 属于 {ALA,VAL,LEU,ILE,PHE,TRP,MET,PRO} 记为 "hydrophobic"；否则记为 "polar"。
5. 口袋指标：n_pocket_residues = 口袋残基数；n_hbond_residues = hbond_pairs>0 的残基数；n_hydrophobic_residues = contact_type=="hydrophobic" 的残基数；n_polar_residues = contact_type=="polar" 的残基数；ligand_heavy_atoms = 配体原子总数。
   druggability_score = 0.4*min(1, n_pocket_residues/25) + 0.3*min(1, n_hbond_residues/5) + 0.3*(n_hydrophobic_residues / max(1, n_pocket_residues))；verdict：score>=0.6 为 "high"，>=0.4 为 "medium"，否则 "low"。

交付物（写到 /home/cua/out/）：
- pocket_residues.csv：列 resseq,resname,chain,min_distance,hbond_pairs,contact_type；仅口袋残基，按 min_distance 升序、resseq 升序
- pocket_summary.json：{"n_pocket_residues": int, "n_hbond_residues": int, "n_hydrophobic_residues": int, "n_polar_residues": int, "ligand_heavy_atoms": int, "druggability_score": float, "verdict": "high|medium|low"}
min_distance 保留 3 位小数，druggability_score 保留 4 位小数。"""


def _parse_pdb(text):
    lig, res = [], {}
    for line in text.splitlines():
        if not line.startswith(("ATOM", "HETATM")) or len(line) < 54:
            continue
        try:
            xyz = (float(line[30:38]), float(line[38:46]), float(line[46:54]))
            resseq = int(line[22:26])
        except ValueError:
            continue
        chain = line[21]
        resname = line[17:20].strip()
        atom_name = line[12:16].strip()
        element = line[76:78].strip() if len(line) >= 78 else ""
        if not element:
            element = atom_name[0] if atom_name else ""
        atom = {"xyz": xyz, "element": element.upper(), "name": atom_name}
        if chain == "C":
            lig.append(atom)
        if line.startswith("ATOM") and chain == "A":
            res.setdefault((resseq, resname), []).append(atom)
    return lig, res


def _analyze():
    lig, res = _parse_pdb((ASSETS / "6LU7.pdb").read_text(encoding="utf-8"))
    pocket = []
    for (resseq, resname), atoms in sorted(res.items()):
        dists = []
        hb = 0
        for a in atoms:
            for b in lig:
                d = math.dist(a["xyz"], b["xyz"])
                dists.append(d)
                if d <= 3.5 and a["element"] in ("N", "O") and b["element"] in ("N", "O"):
                    hb += 1
        md = min(dists)
        if md <= 4.5:
            ctype = "hbond" if hb > 0 else ("hydrophobic" if resname in HYDROPHOBIC else "polar")
            pocket.append({"resseq": resseq, "resname": resname, "chain": "A", "min_distance": md,
                           "hbond_pairs": hb, "contact_type": ctype})
    pocket.sort(key=lambda r: (r["min_distance"], r["resseq"]))
    n = len(pocket)
    n_hb = sum(1 for r in pocket if r["hbond_pairs"] > 0)
    n_hyd = sum(1 for r in pocket if r["contact_type"] == "hydrophobic")
    n_pol = sum(1 for r in pocket if r["contact_type"] == "polar")
    score = 0.4 * min(1.0, n / 25.0) + 0.3 * min(1.0, n_hb / 5.0) + 0.3 * (n_hyd / max(1, n))
    verdict = "high" if score >= 0.6 else ("medium" if score >= 0.4 else "low")
    summary = {
        "n_pocket_residues": n, "n_hbond_residues": n_hb, "n_hydrophobic_residues": n_hyd,
        "n_polar_residues": n_pol, "ligand_heavy_atoms": len(lig),
        "druggability_score": round(score, 4), "verdict": verdict,
    }
    return pocket, summary


def _fmt_pocket(rows):
    return to_csv([
        {"resseq": r["resseq"], "resname": r["resname"], "chain": r["chain"],
         "min_distance": f"{r['min_distance']:.3f}", "hbond_pairs": r["hbond_pairs"], "contact_type": r["contact_type"]}
        for r in rows
    ], ["resseq", "resname", "chain", "min_distance", "hbond_pairs", "contact_type"])


@cb.tasks_config
def load():
    return [
        cb.Task(
            task_id="pocket-druggability-6lu7",
            description=DESCRIPTION,
            metadata={"difficulty": "hard", "workflow": "T6", "domain": "bioinformatics"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900}},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    await session.write_file(f"{IN_DIR}/6LU7.pdb", (ASSETS / "6LU7.pdb").read_text(encoding="utf-8"))


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    pocket, summary = _analyze()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    await session.write_file(f"{OUT_DIR}/pocket_residues.csv", _fmt_pocket(pocket))
    await session.write_file(f"{OUT_DIR}/pocket_summary.json", json.dumps(summary, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    pocket, summary = _analyze()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    p_txt = await _read("pocket_residues.csv")
    if p_txt:
        try:
            from runners.bioinfo_lib import parse_csv
            got = parse_csv(p_txt)
            exp_map = {r["resseq"]: r for r in pocket}
            got_map = {}
            for r in got:
                try:
                    got_map[int(float(r["resseq"]))] = r
                except Exception:
                    pass
            if set(got_map) == set(exp_map):
                score += 0.40
                ok = True
                for k, e in exp_map.items():
                    g = got_map[k]
                    if abs(float(g.get("min_distance", -9)) - e["min_distance"]) > 0.01:
                        ok = False
                    if int(float(g.get("hbond_pairs", -9))) != e["hbond_pairs"]:
                        ok = False
                    if g.get("contact_type") != e["contact_type"]:
                        ok = False
                if ok:
                    score += 0.25
        except Exception:
            pass

    s_txt = await _read("pocket_summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            ok = (got.get("n_pocket_residues") == summary["n_pocket_residues"]
                  and got.get("n_hbond_residues") == summary["n_hbond_residues"]
                  and got.get("n_hydrophobic_residues") == summary["n_hydrophobic_residues"]
                  and got.get("ligand_heavy_atoms") == summary["ligand_heavy_atoms"]
                  and got.get("verdict") == summary["verdict"])
            if ok and abs(float(got.get("druggability_score", -9)) - summary["druggability_score"]) <= 0.005:
                score += 0.35
        except Exception:
            pass
    return [round(score, 3)]
