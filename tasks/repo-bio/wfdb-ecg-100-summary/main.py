"""Repo-grounded task: analyze MIT-BIH record 100 with wfdb-python (MIT-LCP/wfdb-python) + Calc review."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import png_info, build_ods, ods_has_chart, zip_text  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.3'

DESCRIPTION = (
    "你是一名心电信号分析研究员，使用 Python（镜像预装 wfdb 6.3.0，来自 MIT-LCP/wfdb-python）分析 MIT-BIH 心律失常数据库记录 100，并用 **LibreOffice Calc 图形界面** 制作复核图表。\n"
    "输入（/home/cua/data/）：100.hea、100.dat、100.atr（真实 2 导联 ECG 记录及其节拍注释）。\n\n"
    "任务步骤：\n"
    "1. 读取记录 100 及 atr 注释（如 wfdb.rdrecord/rdann 或 read_record/read_annotations），获取采样率、导联数、样本数、增益、单位与全部注释。\n"
    "2. 写出 /home/cua/out/ecg_summary.json，字段：record(\"100\"), fs, n_sig, sig_len, duration_s(=sig_len/fs), gains(数组), units(数组), n_annotations, symbol_counts(注释符号->计数 的对象), first_beat_sample, last_beat_sample, mean_rr_s, min_rr_s, max_rr_s, heart_rate_bpm(=60/mean_rr_s), first10s_ch0_min, first10s_ch0_max, first10s_ch0_mean（前 10 秒通道 0 物理信号 mV 的最小/最大/均值）。\n"
    "3. 写出 /home/cua/out/rr_intervals.csv：列 beat_index,sample,time_s,symbol,rr_s；每条注释一行（beat_index 从 1 开始，time_s=sample/fs，第一条 rr_s=0.0，其余为该拍与前一拍的间隔秒）；均值/极值按正 RR 间隔统计。\n"
    "4. 用 matplotlib 绘制前 10 秒通道 0 物理信号曲线并在各节拍采样位置画竖线，保存 /home/cua/out/ecg_plot.png（至少 1200x600）。\n"
    "5. 在 LibreOffice Calc 中整理 RR 间期分布（或注释符号计数）并插入柱状图，保存为 /home/cua/out/ecg_review.ods（必须含图表对象，表中包含 RR 相关列名）。\n"
    "所有交付物写到 /home/cua/out/，数值保留合理精度（建议 4 位小数）。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='wfdb-ecg-100-summary', description=DESCRIPTION,
                    metadata={'software': 'wfdb-python + LibreOffice Calc', 'workflow': 'P9,P11', 'domain': 'repo-bio', 'source_repo': 'MIT-LCP/wfdb-python'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    for n in ('100.hea', '100.dat', '100.atr'):
        await session.write_bytes(f'{IN_DIR}/{n}', (ASSETS / n).read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json, numpy as np, wfdb',
        'import matplotlib',
        'matplotlib.use("Agg")',
        'import matplotlib.pyplot as plt',
        f'IN="{IN_DIR}"; OUT="{OUT_DIR}"',
        'rec = wfdb.rdrecord(IN + "/100")',
        'ann = wfdb.rdann(IN + "/100", "atr")',
        'fs = float(rec.fs)',
        'samples = [int(x) for x in ann.sample]',
        'symbols = [str(s) for s in ann.symbol]',
        'rr = np.diff(np.array(samples)) / fs',
        'counts = {}',
        'for s in symbols: counts[s] = counts.get(s, 0) + 1',
        'first10 = rec.p_signal[:int(10*fs), 0]',
        'summary = {"record": "100", "fs": fs, "n_sig": int(rec.n_sig), "sig_len": int(rec.sig_len), "duration_s": round(rec.sig_len/fs, 4), "gains": [float(x) for x in rec.adc_gain], "units": [str(u) for u in rec.units], "n_annotations": int(ann.ann_len), "symbol_counts": counts, "first_beat_sample": samples[0], "last_beat_sample": samples[-1], "mean_rr_s": round(float(rr.mean()), 4), "min_rr_s": round(float(rr.min()), 4), "max_rr_s": round(float(rr.max()), 4), "heart_rate_bpm": round(float(60.0/rr.mean()), 2), "first10s_ch0_min": round(float(first10.min()), 3), "first10s_ch0_max": round(float(first10.max()), 3), "first10s_ch0_mean": round(float(first10.mean()), 3)}',
        'json.dump(summary, open(OUT + "/ecg_summary.json", "w"), indent=2)',
        'rows = ["beat_index,sample,time_s,symbol,rr_s"]',
        'for i, (smp, sym) in enumerate(zip(samples, symbols)):',
        '    rrv = 0.0 if i == 0 else (samples[i]-samples[i-1])/fs',
        '    rows.append("%d,%d,%.4f,%s,%.4f" % (i+1, smp, smp/fs, sym, rrv))',
        'open(OUT + "/rr_intervals.csv", "w").write(chr(10).join(rows) + chr(10))',
        'fig, ax = plt.subplots(figsize=(12, 6), dpi=100)',
        't = np.arange(len(first10)) / fs',
        'ax.plot(t, first10, color="#1f4e79", lw=0.9)',
        'for smp in samples:',
        '    if smp / fs <= 10:',
        '        ax.axvline(smp/fs, color="#c0392b", lw=0.6, alpha=0.7)',
        'ax.set_xlabel("Time (s)"); ax.set_ylabel("Channel 0 (mV)")',
        'ax.set_title("MIT-BIH record 100 - first 10 s with beat annotations")',
        'fig.tight_layout(); fig.savefig(OUT + "/ecg_plot.png", dpi=100); plt.close(fig)',
    ]
    await session.write_file('/tmp/solve_ecg.py', '\n'.join(script) + '\n')
    await session.run_command('MPLBACKEND=Agg python3 /tmp/solve_ecg.py > /tmp/ecg_solve.log 2>&1', check=False)
    # Calc review workbook with RR histogram and symbol counts
    bins = [0.0, 0.6, 0.7, 0.8, 0.9, 1.0, 10.0]
    labels = ['0.0-0.6', '0.6-0.7', '0.7-0.8', '0.8-0.9', '0.9-1.0', '1.0+']
    counts = [0] * len(labels)
    for r in e['rr_rows'][1:]:
        v = r['rr_s']
        for i in range(len(labels)):
            if bins[i] <= v < bins[i + 1]:
                counts[i] += 1; break
    rr_sheet = [['rr_bin', 'count']] + [[labels[i], counts[i]] for i in range(len(labels))]
    sym_sheet = [['symbol', 'count']] + [[k, v] for k, v in sorted(e['summary']['symbol_counts'].items())]
    await session.write_bytes(f'{OUT_DIR}/ecg_review.ods', build_ods({'RR_histogram': rr_sheet, 'Beats': sym_sheet}, chart=True))

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); exp_s = e['summary']; score = 0.0
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    j = await _read('ecg_summary.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k, v in exp_s.items():
                total += 1
                gv = g.get(k)
                if gv is None: continue
                try:
                    if isinstance(v, bool): ok = (gv == v)
                    elif isinstance(v, int): ok = (int(gv) == v)
                    elif isinstance(v, float): ok = (abs(float(gv) - v) <= max(0.01 * abs(v), 0.01))
                    elif isinstance(v, list):
                        if v and isinstance(v[0], str):
                            ok = ([str(a) for a in gv] == [str(b) for b in v])
                        else:
                            ok = (len(gv) == len(v) and all(abs(float(a) - float(b)) <= max(0.01 * abs(float(b)), 0.01) for a, b in zip(gv, v)))
                    elif isinstance(v, dict): ok = (set(gv.keys()) == set(v.keys()) and all(int(gv[kk]) == int(v[kk]) for kk in v))
                    else: ok = (str(gv).strip() == str(v))
                    if ok: passed += 1
                except Exception:
                    pass
            score += 0.40 * passed / total if total else 0.0
        except Exception:
            pass
    txt = await _read('rr_intervals.csv')
    if txt:
        try:
            rows = parse_csv(txt); exp_rows = e['rr_rows']
            if len(rows) == len(exp_rows):
                score += 0.10
                try:
                    first = rows[0]; last = rows[-1]
                    if int(float(first['sample'])) == exp_rows[0]['sample'] and str(first['symbol']).strip() == exp_rows[0]['symbol']:
                        score += 0.04
                    if int(float(last['sample'])) == exp_rows[-1]['sample'] and str(last['symbol']).strip() == exp_rows[-1]['symbol']:
                        score += 0.04
                except Exception:
                    pass
                try:
                    rrs = []
                    for r in rows[1:]:
                        try: rrs.append(float(r['rr_s']))
                        except Exception: pass
                    if rrs and abs(sum(rrs) / len(rrs) - exp_s['mean_rr_s']) <= 0.005:
                        score += 0.07
                except Exception:
                    pass
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/ecg_plot.png'):
            b = await session.read_bytes(f'{OUT_DIR}/ecg_plot.png')
            info = png_info(b)
            if info and info[0] >= 1200 and info[1] >= 600:
                score += 0.10
            if len(b) >= 15000:
                score += 0.05
    except Exception:
        pass
    try:
        if await session.file_exists(f'{OUT_DIR}/ecg_review.ods'):
            data = await session.read_bytes(f'{OUT_DIR}/ecg_review.ods')
            if ods_has_chart(data):
                score += 0.15
            body = (zip_text(data) or '').lower()
            if 'rr' in body:
                score += 0.05
    except Exception:
        pass
    return [round(score, 3)]