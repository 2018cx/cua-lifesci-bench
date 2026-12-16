"""LifeSci-CUA bioinformatics task P9/P11: cohort Kaplan-Meier, log-rank, response/safety."""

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

DESCRIPTION = """你是一名临床研究统计师。输入 /home/cua/data/patients.csv 为 60 例患者（control 30 例，treatment 30 例）：
patient_id, arm, age, sex, biomarker(positive/negative), response(yes/no), os_time_days, os_event(1=死亡/事件, 0=删失), ae_grade3(1=发生>=3级不良事件)。

请完成端到端分析（可用 Python 3 标准库）：
1. 对每个 arm 构建 Kaplan-Meier 曲线：从 t=0 时 survival=1.0 开始；对每个出现事件的唯一时间点 t（按升序）：at_risk = 该 arm 中 os_time_days >= t 的患者数；events = 该 arm 中 os_time_days == t 且 os_event == 1 的患者数；survival *= (1 - events/at_risk)。输出 km_curve.csv 包含每个 arm 的 t=0 行及每个事件时间行（列 arm,time_days,at_risk,events,survival）。
2. median OS = survival <= 0.5 的最早事件时间；若不存在则为 null。S(180) = 所有 time_days <= 180 的事件点更新后的 survival（无事件则为 1.0）。
3. log-rank 检验（比较 treatment 与 control）：对合并后的每个唯一事件时间 t，n1/n2 为两 arm 中 time>=t 的人数，d1/d2 为 time==t 且 event==1 的人数，d=d1+d2，n=n1+n2；O1 += d1，E1 += n1*d/n，V += n1*n2*d*(n-d)/(n^2*(n-1))（n>1 时）。statistic = (O1 - E1)^2 / V，pvalue = erfc(sqrt(statistic/2))（1 自由度卡方近似，erfc 为互补误差函数）。
4. response_rate 与 ae3_rate = 该 arm 中 response=="yes"（或 ae_grade3==1）的人数 / 该 arm 总人数。
5. 亚组缓解率：按 biomarker × arm 分组统计 n、responders、response_rate。

交付物（写到 /home/cua/out/）：
- km_curve.csv：列 arm,time_days,at_risk,events,survival
- km_summary.json：{"median_os_treatment": int|null, "median_os_control": int|null, "surv_180_treatment": float, "surv_180_control": float, "logrank_stat": float, "logrank_p": float, "response_rate_treatment": float, "response_rate_control": float, "ae3_rate_treatment": float, "ae3_rate_control": float}
- subgroup_response.csv：列 biomarker,arm,n,responders,response_rate（按 biomarker 字母序、arm 字母序）
数值保留至少 4 位小数。"""


def _load():
    return parse_csv((ASSETS / "patients.csv").read_text(encoding="utf-8"))


def _km_curve(rows):
    times = sorted({int(r["os_time_days"]) for r in rows if int(r["os_event"]) == 1})
    n = len(rows)
    s = 1.0
    curve = [{"time_days": 0, "at_risk": n, "events": 0, "survival": 1.0}]
    for t in times:
        at_risk = sum(1 for r in rows if int(r["os_time_days"]) >= t)
        events = sum(1 for r in rows if int(r["os_time_days"]) == t and int(r["os_event"]) == 1)
        s *= (1.0 - events / at_risk)
        curve.append({"time_days": t, "at_risk": at_risk, "events": events, "survival": s})
    return curve


def _median(curve):
    for row in curve:
        if row["time_days"] > 0 and row["survival"] <= 0.5:
            return row["time_days"]
    return None


def _surv_at(curve, t):
    s = 1.0
    for row in curve:
        if row["time_days"] <= t:
            s = row["survival"]
    return s


def _analyze():
    rows = _load()
    arms = sorted({r["arm"] for r in rows})
    curves = {a: _km_curve([r for r in rows if r["arm"] == a]) for a in arms}
    km_rows = []
    for a in arms:
        for row in curves[a]:
            km_rows.append({"arm": a, **row})
    # log-rank (arm1 = treatment if exists else arms[0], arm2 = control)
    a1 = "treatment" if "treatment" in arms else arms[0]
    a2 = "control" if "control" in arms else arms[1]
    r1 = [r for r in rows if r["arm"] == a1]
    r2 = [r for r in rows if r["arm"] == a2]
    times = sorted({int(r["os_time_days"]) for r in rows if int(r["os_event"]) == 1})
    O1 = sum(1 for r in r1 if int(r["os_event"]) == 1)
    E1 = 0.0
    V = 0.0
    for t in times:
        n1 = sum(1 for r in r1 if int(r["os_time_days"]) >= t)
        n2 = sum(1 for r in r2 if int(r["os_time_days"]) >= t)
        d1 = sum(1 for r in r1 if int(r["os_time_days"]) == t and int(r["os_event"]) == 1)
        d2 = sum(1 for r in r2 if int(r["os_time_days"]) == t and int(r["os_event"]) == 1)
        d = d1 + d2
        n = n1 + n2
        if n > 0:
            E1 += n1 * d / n
        if n > 1:
            V += n1 * n2 * d * (n - d) / (n * n * (n - 1))
    stat = ((O1 - E1) ** 2 / V) if V > 0 else 0.0
    pval = math.erfc(math.sqrt(stat / 2.0))
    def rate(rs, col, yes):
        return sum(1 for r in rs if str(r[col]) == yes) / len(rs) if rs else 0.0
    summary = {
        "median_os_treatment": _median(curves.get("treatment", [])),
        "median_os_control": _median(curves.get("control", [])),
        "surv_180_treatment": _surv_at(curves.get("treatment", []), 180),
        "surv_180_control": _surv_at(curves.get("control", []), 180),
        "logrank_stat": stat,
        "logrank_p": pval,
        "response_rate_treatment": rate(r1, "response", "yes"),
        "response_rate_control": rate(r2, "response", "yes"),
        "ae3_rate_treatment": rate(r1, "ae_grade3", "1"),
        "ae3_rate_control": rate(r2, "ae_grade3", "1"),
    }
    sub_rows = []
    for bio in sorted({r["biomarker"] for r in rows}):
        for arm in arms:
            sub = [r for r in rows if r["biomarker"] == bio and r["arm"] == arm]
            resp = sum(1 for r in sub if r["response"] == "yes")
            sub_rows.append({"biomarker": bio, "arm": arm, "n": len(sub), "responders": resp,
                             "response_rate": resp / len(sub) if sub else 0.0})
    return km_rows, summary, sub_rows


def _fmt_km(rows):
    return to_csv([
        {"arm": r["arm"], "time_days": r["time_days"], "at_risk": r["at_risk"], "events": r["events"],
         "survival": f"{r['survival']:.4f}"}
        for r in rows
    ], ["arm", "time_days", "at_risk", "events", "survival"])


def _fmt_summary(s):
    return json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}, indent=2) + "\n"


def _fmt_sub(rows):
    return to_csv([
        {"biomarker": r["biomarker"], "arm": r["arm"], "n": r["n"], "responders": r["responders"],
         "response_rate": f"{r['response_rate']:.4f}"}
        for r in rows
    ], ["biomarker", "arm", "n", "responders", "response_rate"])


@cb.tasks_config
def load():
    return [
        cb.Task(
            task_id="clinical-cohort-survival",
            description=DESCRIPTION,
            metadata={"difficulty": "hard", "workflow": "P9,P11", "domain": "bioinformatics"},
            computer={"provider": "native", "setup_config": {"os_type": "linux", "width": 1280, "height": 900}},
        )
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    await session.write_file(f"{IN_DIR}/patients.csv", (ASSETS / "patients.csv").read_text(encoding="utf-8"))


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    km_rows, summary, sub_rows = _analyze()
    await session.run_command("mkdir -p " + OUT_DIR, check=False)
    await session.write_file(f"{OUT_DIR}/km_curve.csv", _fmt_km(km_rows))
    await session.write_file(f"{OUT_DIR}/km_summary.json", _fmt_summary(summary))
    await session.write_file(f"{OUT_DIR}/subgroup_response.csv", _fmt_sub(sub_rows))


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    km_rows, summary, sub_rows = _analyze()
    score = 0.0

    async def _read(name):
        try:
            if await session.file_exists(f"{OUT_DIR}/{name}"):
                return await session.read_file(f"{OUT_DIR}/{name}")
        except Exception:
            pass
        return None

    k_txt = await _read("km_curve.csv")
    if k_txt:
        try:
            got = parse_csv(k_txt)
            ok = len(got) == len(km_rows)
            for g, e in zip(sorted(got, key=lambda x: (x["arm"], int(float(x["time_days"])))),
                            sorted(km_rows, key=lambda x: (x["arm"], x["time_days"]))):
                if g.get("arm") != e["arm"] or int(float(g.get("time_days", -1))) != e["time_days"]:
                    ok = False
                elif int(float(g.get("at_risk", -1))) != e["at_risk"] or int(float(g.get("events", -1))) != e["events"]:
                    ok = False
                elif abs(float(g.get("survival", -9)) - e["survival"]) > 0.005:
                    ok = False
            if ok:
                score += 0.25
        except Exception:
            pass

    s_txt = await _read("km_summary.json")
    if s_txt:
        try:
            got = json.loads(s_txt)
            ok = (got.get("median_os_treatment") == summary["median_os_treatment"]
                  and got.get("median_os_control") == summary["median_os_control"])
            for k in ("surv_180_treatment", "surv_180_control", "response_rate_treatment", "response_rate_control",
                      "ae3_rate_treatment", "ae3_rate_control"):
                if abs(float(got.get(k, -9)) - summary[k]) > 0.01:
                    ok = False
            if abs(float(got.get("logrank_stat", -9)) - summary["logrank_stat"]) > max(0.05, 0.05 * summary["logrank_stat"]):
                ok = False
            if abs(float(got.get("logrank_p", -9)) - summary["logrank_p"]) > max(0.005, 0.05 * summary["logrank_p"]):
                ok = False
            if ok:
                score += 0.50
        except Exception:
            pass

    u_txt = await _read("subgroup_response.csv")
    if u_txt:
        try:
            got = parse_csv(u_txt)
            ok = len(got) == len(sub_rows)
            for g, e in zip(sorted(got, key=lambda x: (x["biomarker"], x["arm"])),
                            sorted(sub_rows, key=lambda x: (x["biomarker"], x["arm"]))):
                if (g.get("biomarker") != e["biomarker"] or g.get("arm") != e["arm"]
                        or int(float(g.get("n", -1))) != e["n"] or int(float(g.get("responders", -1))) != e["responders"]):
                    ok = False
                elif abs(float(g.get("response_rate", -9)) - e["response_rate"]) > 0.005:
                    ok = False
            if ok:
                score += 0.25
        except Exception:
            pass
    return [round(score, 3)]
