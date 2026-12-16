"""Repo-grounded task: lung cancer survival analysis from lifelines dataset + Calc/Writer."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import png_info, build_ods, build_odt, ods_has_chart, zip_text, has_number_close  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.3'

DESCRIPTION = (
    "你是一名临床生存分析研究员，使用镜像预装的 lifelines 0.30.3 分析其仓库自带真实肺癌队列数据 lung.csv（来自 CamDavidsonPilon/lifelines），并用 **LibreOffice Calc + Writer 图形界面** 制作图表与报告。\n"
    "输入：/home/cua/data/lung.csv（228 例患者，列 inst,time,status,age,sex(1=male,2=female),ph.ecog,ph.karno,pat.karno,meal.cal,wt.loss；time 为生存天数，status 1=事件）。\n\n"
    "请按以下确定性步骤分析：\n"
    "1. 用 KaplanMeierFitter 分别拟合 overall（全部患者）、male（sex==1）、female（sex==2）的 KM 曲线；取 median_survival_time_ 与 predict(365)（保留 4 位小数）。\n"
    "2. 对 male vs female 做 log-rank 检验（lifelines.statistics.logrank_test），记录 test_statistic 与 p_value（保留 4 位与 6 位小数）。\n"
    "3. 构建完整病例 Cox 模型：列 time,status,age,male(sex==1 为 1 否则 0),ph.ecog，dropna 后 CoxPHFitter(penalizer=0.0) 拟合；记录变量 age、male、ph.ecog 的 coef、exp(coef) hazard_ratio、p 值，以及 concordance_index_ 与 log_likelihood_。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- km_summary.json：字段 n_patients, n_events, n_male, n_female, median_overall, surv_365_overall, n_events_male, median_male, surv_365_male, n_events_female, median_female, surv_365_female, logrank_stat, logrank_p, cox_n, cox(对象: age/male/ph.ecog 各含 coef,hazard_ratio,p_value), cox_concordance, cox_log_likelihood。\n"
    "- sex_survival.csv：列 group,n,events,median_survival,survival_365；三行依次 overall、male、female。\n"
    "- cox_model.csv：列 variable,coef,hazard_ratio,p_value；三行依次 age、male、ph.ecog。\n"
    "- survival_plot.png：用 matplotlib 绘制 male/female 两条 KM 曲线（至少 1000x600）。\n"
    "- survival_report.ods：Calc 中含分组汇总表与柱状图（如各组 median survival），必须含图表对象。\n"
    "- survival_report.odt：Writer 中撰写研究小结，必须包含 overall/male/female 的 median OS、log-rank p 值、male 的 hazard ratio、ph.ecog 的 hazard ratio 与 concordance。\n"
    "数值保留合理精度（建议 4 位小数）。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='lifelines-lung-survival-report', description=DESCRIPTION,
                    metadata={'software': 'lifelines + LibreOffice Calc/Writer', 'workflow': 'P9,P11', 'domain': 'repo-bio', 'source_repo': 'CamDavidsonPilon/lifelines'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_file(f'{IN_DIR}/lung.csv', (ASSETS / 'lung.csv').read_text(encoding='utf-8'))

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp(); s = e
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json, pandas as pd, numpy as np',
        'import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt',
        'from lifelines import KaplanMeierFitter, CoxPHFitter',
        'from lifelines.statistics import logrank_test',
        f'IN="{IN_DIR}"; OUT="{OUT_DIR}"',
        'df = pd.read_csv(IN+"/lung.csv")',
        'kmf = KaplanMeierFitter(); kmf.fit(df["time"], df["status"])',
        'out = {"n_patients": int(len(df)), "n_events": int(df["status"].sum()), "n_male": int((df["sex"]==1).sum()), "n_female": int((df["sex"]==2).sum())}',
        'out["median_overall"] = float(kmf.median_survival_time_)',
        'out["surv_365_overall"] = round(float(kmf.predict(365)), 4)',
        'fits = {}',
        'for name, sval in (("male",1),("female",2)):',
        '    sub = df[df["sex"]==sval]',
        '    k = KaplanMeierFitter(); k.fit(sub["time"], sub["status"]); fits[name] = (k, sub)',
        '    out["median_"+name] = float(k.median_survival_time_)',
        '    out["surv_365_"+name] = round(float(k.predict(365)), 4)',
        '    out["n_events_"+name] = int(sub["status"].sum())',
        'm, f = fits["male"][1], fits["female"][1]',
        'lr = logrank_test(m["time"], f["time"], event_observed_A=m["status"], event_observed_B=f["status"])',
        'out["logrank_stat"] = round(float(lr.test_statistic), 4)',
        'out["logrank_p"] = round(float(lr.p_value), 6)',
        'cox_df = df[["time","status","age","sex","ph.ecog"]].dropna().copy()',
        'cox_df["male"] = (cox_df["sex"]==1).astype(int)',
        'cox_df = cox_df[["time","status","age","male","ph.ecog"]]',
        'cph = CoxPHFitter(penalizer=0.0); cph.fit(cox_df, duration_col="time", event_col="status")',
        'sm = cph.summary',
        'out["cox_n"] = int(len(cox_df))',
        'out["cox"] = {v: {"coef": round(float(sm.loc[v,"coef"]),4), "hazard_ratio": round(float(sm.loc[v,"exp(coef)"]),4), "p_value": round(float(sm.loc[v,"p"]),6)} for v in ("age","male","ph.ecog")}',
        'out["cox_concordance"] = round(float(cph.concordance_index_), 4)',
        'out["cox_log_likelihood"] = round(float(cph.log_likelihood_), 4)',
        'json.dump(out, open(OUT+"/km_summary.json","w"), indent=2)',
        'lines = ["group,n,events,median_survival,survival_365"]',
        'lines.append("overall,%d,%d,%.1f,%.4f" % (out["n_patients"], out["n_events"], out["median_overall"], out["surv_365_overall"]))',
        'lines.append("male,%d,%d,%.1f,%.4f" % (out["n_male"], out["n_events_male"], out["median_male"], out["surv_365_male"]))',
        'lines.append("female,%d,%d,%.1f,%.4f" % (out["n_female"], out["n_events_female"], out["median_female"], out["surv_365_female"]))',
        'open(OUT+"/sex_survival.csv","w").write(chr(10).join(lines)+chr(10))',
        'lines = ["variable,coef,hazard_ratio,p_value"]',
        'for v in ("age","male","ph.ecog"):',
        '    c = out["cox"][v]; lines.append("%s,%.4f,%.4f,%.6f" % (v, c["coef"], c["hazard_ratio"], c["p_value"]))',
        'open(OUT+"/cox_model.csv","w").write(chr(10).join(lines)+chr(10))',
        'fig, ax = plt.subplots(figsize=(10,6), dpi=100)',
        'for name, color in (("male","#1f4e79"),("female","#c0392b")):',
        '    k = fits[name][0]; sf = k.survival_function_.iloc[:,0]',
        '    ax.plot(sf.index, sf.values, label=name, color=color, lw=2)',
        'ax.set_xlabel("Days"); ax.set_ylabel("Survival probability"); ax.set_title("Lung cancer KM survival by sex")',
        'ax.legend(); fig.tight_layout(); fig.savefig(OUT+"/survival_plot.png", dpi=100); plt.close(fig)',
    ]
    await session.write_file('/tmp/solve_lifelines.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_lifelines.py > /tmp/lifelines_solve.log 2>&1', check=False)
    rows = [['group', 'n', 'events', 'median_survival', 'survival_365'],
            ['overall', s['n_patients'], s['n_events'], s['median_overall'], s['surv_365_overall']],
            ['male', s['n_male'], s['n_events_male'], s['median_male'], s['surv_365_male']],
            ['female', s['n_female'], s['n_events_female'], s['median_female'], s['surv_365_female']]]
    await session.write_bytes(f'{OUT_DIR}/survival_report.ods', build_ods({'Survival': rows}, chart=True))
    paras = [
        'Lung Cancer Survival Analysis Report',
        'Overall median OS: %.1f days; male: %.1f days; female: %.1f days.' % (s['median_overall'], s['median_male'], s['median_female']),
        'Log-rank p-value (male vs female): %.6f (statistic %.4f).' % (s['logrank_p'], s['logrank_stat']),
        'Cox model male hazard ratio: %.4f; ph.ecog hazard ratio: %.4f; concordance: %.4f.' % (s['cox']['male']['hazard_ratio'], s['cox']['ph.ecog']['hazard_ratio'], s['cox_concordance']),
        '365-day survival overall: %.4f; male: %.4f; female: %.4f.' % (s['surv_365_overall'], s['surv_365_male'], s['surv_365_female']),
    ]
    await session.write_bytes(f'{OUT_DIR}/survival_report.odt', build_odt(paras))

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); score = 0.0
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
    j = await _read('km_summary.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k, v in e.items():
                total += 1; gv = g.get(k)
                if gv is None: continue
                ok = False
                try:
                    if isinstance(v, dict):
                        ok = set(gv.keys()) == set(v.keys()) and all(abs(float(gv[vv]['coef']) - v[vv]['coef']) <= 0.002 and abs(float(gv[vv]['hazard_ratio']) - v[vv]['hazard_ratio']) <= 0.005 and abs(float(gv[vv]['p_value']) - v[vv]['p_value']) <= max(0.01 * abs(v[vv]['p_value']), 0.001) for vv in v)
                    elif isinstance(v, float): ok = abs(float(gv) - v) <= max(0.01 * abs(v), 0.002)
                    elif isinstance(v, int) and not isinstance(v, bool): ok = int(gv) == v
                    else: ok = str(gv).strip() == str(v)
                except Exception:
                    pass
                if ok: passed += 1
            score += 0.35 * passed / total if total else 0.0
        except Exception:
            pass
    txt = await _read('sex_survival.csv')
    if txt:
        try:
            rows = parse_csv(txt)
            exp_rows = [
                {'group': 'overall', 'n': e['n_patients'], 'events': e['n_events'], 'median_survival': e['median_overall'], 'survival_365': e['surv_365_overall']},
                {'group': 'male', 'n': e['n_male'], 'events': e['n_events_male'], 'median_survival': e['median_male'], 'survival_365': e['surv_365_male']},
                {'group': 'female', 'n': e['n_female'], 'events': e['n_events_female'], 'median_survival': e['median_female'], 'survival_365': e['surv_365_female']},
            ]
            if [r.get('group') for r in rows] == ['overall', 'male', 'female'] and all(int(float(g['n'])) == r['n'] and int(float(g['events'])) == r['events'] and abs(float(g['median_survival']) - r['median_survival']) <= 1.0 and abs(float(g['survival_365']) - r['survival_365']) <= 0.01 for g, r in zip(rows, exp_rows)):
                score += 0.10
        except Exception:
            pass
    txt = await _read('cox_model.csv')
    if txt:
        try:
            rows = parse_csv(txt)
            if [r.get('variable') for r in rows] == ['age', 'male', 'ph.ecog'] and all(abs(float(r['coef']) - e['cox'][v]['coef']) <= 0.002 and abs(float(r['hazard_ratio']) - e['cox'][v]['hazard_ratio']) <= 0.005 and abs(float(r['p_value']) - e['cox'][v]['p_value']) <= max(0.01 * abs(e['cox'][v]['p_value']), 0.001) for r, v in zip(rows, ['age', 'male', 'ph.ecog'])):
                score += 0.10
        except Exception:
            pass
    png = await _bytes('survival_plot.png')
    if png:
        try:
            info = png_info(png)
            if info and info[0] >= 1000 and info[1] >= 600:
                score += 0.05
            if len(png) >= 10000:
                score += 0.05
        except Exception:
            pass
    ods = await _bytes('survival_report.ods')
    if ods:
        try:
            if ods_has_chart(ods):
                score += 0.10
            body = zip_text(ods) or ''
            if 'female' in body.lower() or 'male' in body.lower():
                score += 0.05
        except Exception:
            pass
    odt = await _bytes('survival_report.odt')
    if odt:
        try:
            body = zip_text(odt) or ''
            if body:
                checks = 0
                if has_number_close(body, e['median_male'], 1.0): checks += 1
                if has_number_close(body, e['median_female'], 1.0): checks += 1
                if has_number_close(body, e['logrank_p'], 0.01): checks += 1
                if has_number_close(body, e['cox']['male']['hazard_ratio'], 0.03): checks += 1
                if has_number_close(body, e['cox_concordance'], 0.01): checks += 1
                score += 0.20 * checks / 5
        except Exception:
            pass
    return [round(score, 3)]