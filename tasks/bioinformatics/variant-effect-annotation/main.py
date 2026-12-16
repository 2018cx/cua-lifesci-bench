"""LifeSci-CUA bioinformatics task T4/T5: TP53 variant mapping and effect annotation."""

from __future__ import annotations

import json
import re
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

DESCRIPTION = """你是一名临床基因组学研究员。输入数据在 /home/cua/data/：
- protein.fasta：人 TP53 蛋白序列（UniProt P04637，393 aa）
- domains.csv：domain,start,end（1-based 闭区间）
- variants.csv：variant_id,hgvs_p（如 p.R175H、p.R213*、p.G279G）
- aa_properties.csv：aa,hydropathy,volume,charge

请完成端到端变异注释（可用 Python 3 标准库）：
1. 解析 protein.fasta 得到序列（去掉 > 开头的注释行）。
2. 解析 hgvs_p 为 ref / position / alt（如 p.R175H → R,175,H；p.R213* → R,213,*）。若序列第 position 位不等于 ref，则 consequence="mismatch"、priority="invalid"、delta_score=0。
3. 否则 consequence：alt==ref → "synonymous"；alt=="*" → "stop_gained"；否则 "missense"。
4. 计算 delta_score = |Δhydropathy| + |Δvolume|/100 + |Δcharge|（alt 与 ref 属性差的绝对值；synonymous 为 0；alt=="*" 时 delta_score 记 0）。
5. domain：position 落入 domains.csv 某个 [start,end] 区间则为该 domain 名，否则 "other"（区间不重叠）。
6. priority：stop_gained → high；否则 missense 且 domain=="DNA-binding" 且 delta_score>=2.0 → high；否则 missense 且 delta_score>=0.5 → medium；其余 → low；mismatch → invalid。

交付物（写到 /home/cua/out/）：
- variant_annotations.csv：列 variant,position,ref,alt,consequence,domain,delta_score,priority（按 position 升序、variant 字母序；共 13 行）
- prioritized.json：{"n_high": int, "high_priority": [variant 名列表，按 delta_score 降序、variant 字母序]}
- summary.json：{"n_variants": 13, "n_high": int, "top_variant": delta_score 最大的 variant（并列按字母序）}
数值保留至少 4 位小数。"""


def _load():
    lines = (ASSETS / "protein.fasta").read_text(encoding="utf-8").splitlines()
    seq = "".join(l.strip() for l in lines if not l.startswith(">"))
    domains = parse_csv((ASSETS / "domains.csv").read_text(encoding="utf-8"))
    variants = parse_csv((ASSETS / "variants.csv").read_text(encoding="utf-8"))
    aa_rows = parse_csv((ASSETS / "aa_properties.csv").read_text(encoding="utf-8"))
    aa = {r["aa"]: {"h": float(r["hydropathy"]), "v": float(r["volume"]), "c": float(r["charge"])} for r in aa_rows}
    return seq, domains, variants, aa


def _analyze():
    seq, domains, variants, aa = _load()
    rows = []
    for v in variants:
        hgvs = v["hgvs_p"].strip()
        m = re.match(r"^p\.([A-Z])(\d+)([A-Z*])$", hgvs)
        if not m:
            continue
        ref, pos_s, alt = m.group(1), m.group(2), m.group(3)
        pos = int(pos_s)
        domain = next((d["domain"] for d in domains if int(d["start"]) <= pos <= int(d["end"])), "other")
        if pos < 1 or pos > len(seq) or seq[pos - 1] != ref:
            rows.append({"variant": hgvs, "position": pos, "ref": ref, "alt": alt, "consequence": "mismatch",
                         "domain": domain, "delta_score": 0.0, "priority": "invalid"})
            continue
        if alt == ref:
            conseq, ds = "synonymous", 0.0
        elif alt == "*":
            conseq, ds = "stop_gained", 0.0
        else:
            conseq = "missense"
            a, b = aa[ref], aa[alt]
            ds = abs(a["h"] - b["h"]) + abs(a["v"] - b["v"]) / 100.0 + abs(a["c"] - b["c"])
        if conseq == "stop_gained":
            pri = "high"
        elif conseq == "missense" and domain == "DNA-binding" and ds >= 2.0:
            pri = "high"
        elif conseq == "missense" and ds >= 0.5:
            pri = "medium"
        else:
            pri = "low"
        rows.append({"variant": hgvs, "position": pos, "ref": ref, "alt": alt, "consequence": conseq,
                     "domain": domain, "delta_score": ds, "priority": pri})
    rows.sort(key=lambda r: (r["position"], r["variant"]))
    high = sorted([r for r in rows if r["priority"] == "high"], key=lambda r: (-r["delta_score"], r["variant"]))
    top = min(rows, key=lambda r: (-r["delta_score"], r["variant"])) if rows else None
    prioritized = {"n_high": len(high), "high_priority": [r["variant"] for r in high]}
    summary = {"n_variants": len(rows), "n_high": len(high), "top_variant": top["variant"] if top else ""}
    return rows, prioritized, summary


def _fmt_rows(rows):
    return to_csv([
        {"variant": r["variant"], "position": r["position"], "ref": r["ref"], "alt": r["alt"],
         "consequence": r["consequence"], "domain": r["domain"], "delta_score": f"{r['delta_score']:.4f}",
         "priority": r["priority"]}
        for r in rows
    ], ["variant", "position", "ref", "alt", "consequence", "domain", "delta_score", "priority"])


@cb.tasks_config
def load():
    return [
        cb.Task(
            task_id="variant-effect-annotation",
            description=DESCRIPTION,
            metadata={"difficulty": "hard", "workflow": "T4,T5", "domain": "bioinformatics"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900}},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    for name in ("protein.fasta", "domains.csv", "variants.csv", "aa_properties.csv"):
        await session.write_file(f"{IN_DIR}/{name}", (ASSETS / name).read_text(encoding="utf-8"))


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    rows, prioritized, summary = _analyze()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    await session.write_file(f"{OUT_DIR}/variant_annotations.csv", _fmt_rows(rows))
    await session.write_file(f"{OUT_DIR}/prioritized.json", json.dumps(prioritized, indent=2) + "\n")
    await session.write_file(f"{OUT_DIR}/summary.json", json.dumps(summary, indent=2) + "\n")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    rows, prioritized, summary = _analyze()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    a_txt = await _read("variant_annotations.csv")
    if a_txt:
        try:
            got = {r["variant"]: r for r in parse_csv(a_txt)}
            ok_fields = len(got) == len(rows)
            for e in rows:
                g = got.get(e["variant"])
                if not g:
                    ok_fields = False
                    continue
                if g.get("consequence") != e["consequence"] or g.get("domain") != e["domain"] or g.get("priority") != e["priority"]:
                    ok_fields = False
                elif abs(float(g.get("delta_score", -9)) - e["delta_score"]) > 0.002:
                    ok_fields = False
            if ok_fields:
                score += 0.55
        except Exception:
            pass

    p_txt = await _read("prioritized.json")
    if p_txt:
        try:
            got = json.loads(p_txt)
            if got.get("n_high") == prioritized["n_high"] and got.get("high_priority") == prioritized["high_priority"]:
                score += 0.30
        except Exception:
            pass

    s_txt = await _read("summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            if got.get("n_variants") == summary["n_variants"] and got.get("top_variant") == summary["top_variant"] and got.get("n_high") == summary["n_high"]:
                score += 0.15
        except Exception:
            pass
    return [round(score, 3)]
