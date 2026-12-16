"""GUI-centered task: clinical survival analysis with LibreOffice Calc + Writer report."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import build_ods, build_odt, ods_has_chart, zip_text, has_number_close  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.1'

DESCRIPTION = (
    "你是一名临床研究统计师，主要使用 **LibreOffice Calc 与 Writer 图形界面** 完成队列分析、作图和撰写报告（Python/脚本仅用于辅助计算）。\n"
    "输入：/home/cua/data/patients.csv，60 例患者（control 30 例，treatment 30 例），列：patient_id, arm, age, sex, biomarker(positive/negative), response(yes/no), os_time_days, os_event(1=事件/死亡, 0=删失), ae_grade3(1=发生>=3级不良事件)。\n\n"
    "分析要求：\n"
    "1. 对每个 arm 构建 Kaplan-Meier 曲线：t=0 时 survival=1.0；对每个出现事件的唯一时间点 t（升序）：at_risk = 该 arm 中 os_time_days >= t 的人数；events = 该 arm 中 os_time_days == t 且 os_event == 1 的人数；survival *= (1 - events/at_risk)。\n"
    "2. median OS = survival <= 0.5 的最早事件时间（不存在为 null）；S(180) = time_days <= 180 的事件点更新后的 survival（无事件则 1.0）。\n"
    "3. log-rank 检验（treatment vs control）：合并每个唯一事件时间 t，n1/n2 为两 arm 中 time >= t 的人数，d1/d2 为 time == t 且 event == 1 的人数，d=d1+d2，n=n1+n2；O1 += d1，E1 += n1*d/n，V += n1*n2*d*(n-d)/(n^2*(n-1))（n>1 时）；statistic = (O1-E1)^2/V，pvalue = erfc(sqrt(statistic/2))。\n"
    "4. response_rate 与 ae3_rate = 对应比例；亚组 response_rate 按 biomarker x arm 统计。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- km_curve.csv：列 arm,time_days,at_risk,events,survival（含 t=0 行，数值至少 4 位小数）。\n"
    "- km_summary.json：键 median_os_treatment, median_os_control, surv_180_treatment, surv_180_control, logrank_stat, logrank_p, response_rate_treatment, response_rate_control, ae3_rate_treatment, ae3_rate_control。\n"
    "- subgroup_response.csv：列 biomarker,arm,n,responders,response_rate（按 biomarker、arm 字母序）。\n"
    "- clinical_report.ods：在 Calc 中整理数据并插入图表（KM 曲线或各 arm 缓解率对比柱状图），必须含图表对象。\n"
    "- clinical_report.odt：在 Writer 中撰写 1 页研究小结，必须写出两组 median OS、log-rank p 值、两组 response rate（小数或百分数）以及两组 >=3 级不良事件发生率。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='calc-clinical-survival-report', description=DESCRIPTION,
                    metadata={'software': 'LibreOffice Calc+Writer', 'workflow': 'P9,P11', 'domain': 'bioinformatics-gui'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_file(f'{IN_DIR}/patients.csv', (ASSETS / 'patients.csv').read_text(encoding='utf-8'))

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp(); s = e['summary']
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    lines = ['arm,time_days,at_risk,events,survival']
    for r in e['km_rows']:
        lines.append('%s,%d,%d,%d,%.4f' % (r['arm'], r['time_days'], r['at_risk'], r['events'], r['survival']))
    await session.write_file(f'{OUT_DIR}/km_curve.csv', '\n'.join(lines) + '\n')
    await session.write_file(f'{OUT_DIR}/km_summary.json', json.dumps(s, indent=2) + '\n')
    sub = ['biomarker,arm,n,responders,response_rate']
    for r in e['subgroup']:
        sub.append('%s,%s,%d,%d,%.4f' % (r['biomarker'], r['arm'], r['n'], r['responders'], r['response_rate']))
    await session.write_file(f'{OUT_DIR}/subgroup_response.csv', '\n'.join(sub) + '\n')
    sheets = {
        'KM': [['arm', 'time_days', 'at_risk', 'events', 'survival']] + [[r['arm'], r['time_days'], r['at_risk'], r['events'], r['survival']] for r in e['km_rows']],
        'Response': [['arm', 'response_rate', 'ae3_rate'], ['treatment', s['response_rate_treatment'], s['ae3_rate_treatment']], ['control', s['response_rate_control'], s['ae3_rate_control']]],
    }
    await session.write_bytes(f'{OUT_DIR}/clinical_report.ods', build_ods(sheets, chart=True))
    paras = [
        'Clinical Cohort Survival Report',
        'Median OS treatment: %s days; control: %s days.' % (s['median_os_treatment'], s['median_os_control']),
        'Log-rank p-value: %.4f (statistic %.4f).' % (s['logrank_p'], s['logrank_stat']),
        'Response rate treatment: %.1f%%; control: %.1f%%.' % (100 * s['response_rate_treatment'], 100 * s['response_rate_control']),
        'Grade >=3 AE rate treatment: %.1f%%; control: %.1f%%.' % (100 * s['ae3_rate_treatment'], 100 * s['ae3_rate_control']),
        'S(180) treatment: %.4f; control: %.4f.' % (s['surv_180_treatment'], s['surv_180_control']),
    ]
    await session.write_bytes(f'{OUT_DIR}/clinical_report.odt', build_odt(paras))

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); s = e['summary']; score = 0.0
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    async def _bytes(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_bytes(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    txt = await _read('km_curve.csv')
    if txt:
        try:
            got = parse_csv(txt)
            exp = e['km_rows']
            if len(got) == len(exp) and all(str(g['arm']) == r['arm'] and int(float(g['time_days'])) == r['time_days'] and int(float(g['events'])) == r['events'] for g, r in zip(got, exp)):
                score += 0.15
                if all(abs(float(g['survival']) - r['survival']) <= 0.01 for g, r in zip(got, exp)):
                    score += 0.10
        except Exception:
            pass
    j = await _read('km_summary.json')
    if j:
        try:
            g = json.loads(j); ok = 0; total = 0
            for k, v in s.items():
                total += 1
                gv = g.get(k)
                if gv is None: continue
                if isinstance(v, int) and not isinstance(v, bool):
                    if int(gv) == v: ok += 1
                elif isinstance(v, float):
                    if abs(float(gv) - v) <= max(0.02 * abs(v), 0.01): ok += 1
            score += 0.25 * ok / total if total else 0.0
        except Exception:
            pass
    st = await _read('subgroup_response.csv')
    if st:
        try:
            got = parse_csv(st); exp = e['subgroup']
            if len(got) == len(exp) and all(str(g['biomarker']) == r['biomarker'] and str(g['arm']) == r['arm'] and int(float(g['n'])) == r['n'] and int(float(g['responders'])) == r['responders'] and abs(float(g['response_rate']) - r['response_rate']) <= 0.005 for g, r in zip(got, exp)):
                score += 0.15
        except Exception:
            pass
    ods = await _bytes('clinical_report.ods')
    if ods:
        try:
            if ods_has_chart(ods):
                score += 0.10
                body = zip_text(ods) or ''
                if 'treatment' in body.lower() and ('KM' in body or 'Response' in body or 'survival' in body.lower()):
                    score += 0.05
        except Exception:
            pass
    odt = await _bytes('clinical_report.odt')
    if odt:
        try:
            body = zip_text(odt) or ''
            if body:
                checks = 0
                if has_number_close(body, s['median_os_treatment'], 1.0): checks += 1
                if has_number_close(body, s['median_os_control'], 1.0): checks += 1
                if has_number_close(body, s['logrank_p'], 0.01): checks += 1
                if has_number_close(body, s['response_rate_treatment'], 0.02, pct=True): checks += 1
                if has_number_close(body, s['response_rate_control'], 0.02, pct=True): checks += 1
                score += 0.20 * checks / 5
        except Exception:
            pass
    return [round(score, 3)]