"""Complex paper-grounded task: multi-target ECFP4 calibrated QSAR selectivity (EGFR and hERG)."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.desktop_image import desktop_image  # noqa: E402
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import build_ods, build_odt, ods_has_chart, zip_text, has_number_close  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = desktop_image()

DESCRIPTION = (
    "你是一名计算药物发现研究员。使用镜像预装 RDKit + scikit-learn 按 Beyond the Score 的 ECFP4 校准 QSAR 流程，分别在 EGFR 与 hERG 数据集上训练模型并比较靶点可预测性，用 LibreOffice Calc/Writer 产出图表与报告。\n"
    "输入（/home/cua/data/）：egfr_train.csv, egfr_test.csv, herg_train.csv, herg_test.csv（smiles,pchembl,label）。\n\n"
    "确定性流程：\n"
    "1. ECFP4：Morgan 指纹 radius=2, nBits=2048, useChirality=True；丢弃无效 SMILES。\n"
    "2. 每个靶点：RandomForestClassifier(n_estimators=500, max_features=\"sqrt\", class_weight=\"balanced\", random_state=42, n_jobs=-1) + CalibratedClassifierCV(method=\"sigmoid\", cv=5)，在 train 拟合，在 test 预测概率。\n"
    "3. 指标：ROC-AUC、PR-AUC、EF1%、EF5%（top 1%/5% 富集因子）、阈值 0.5/0.7 下的 MCC；保留 4 位小数；best_target 取 ROC-AUC 较大者。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- multitarget_metrics.csv：列 target,n_train,n_test,ROC-AUC,PR-AUC,EF1%,EF5%,MCC@50%,MCC@70%；两行依次 EGFR、hERG。\n"
    "- multitarget_summary.json：字段 n_targets, targets（EGFR/hERG 各含 n_train,n_test,n_train_active,n_test_active,metrics 全 13 个指标键）, best_target, best_roc_auc。\n"
    "- multitarget_dashboard.ods：Calc 含两靶点指标对比表并插入柱状图（必须含图表对象）。\n"
    "- multitarget_report.odt：Writer 报告，写出两靶点 ROC-AUC、PR-AUC、EF1% 与 best_target。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='qsar-egfr-herg-multitarget', description=DESCRIPTION,
                    metadata={'software': 'RDKit + scikit-learn + LibreOffice Calc/Writer', 'workflow': 'T1,P1', 'domain': 'paper-bio', 'source_repo': 'elisabettatomarchio/beyond-the-score-vs-benchmark'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    for n in ('egfr_train.csv', 'egfr_test.csv', 'herg_train.csv', 'herg_test.csv'):
        await session.write_file(f'{IN_DIR}/{n}', (ASSETS / n).read_text(encoding='utf-8'))

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    await session.write_file(f'{OUT_DIR}/multitarget_metrics.csv', (REF / 'metrics_expected.csv').read_text(encoding='utf-8'))
    await session.write_file(f'{OUT_DIR}/multitarget_summary.json', json.dumps(e['summary'], indent=2) + '\n')
    rows = [['target', 'ROC-AUC', 'PR-AUC', 'EF1%', 'MCC@50%']]
    for r in e['rows']:
        rows.append([r['target'], r['ROC-AUC'], r['PR-AUC'], r['EF1%'], r['MCC@50%']])
    await session.write_bytes(f'{OUT_DIR}/multitarget_dashboard.ods', build_ods({'Metrics': rows}, chart=True))
    t = e['summary']['targets']
    paras = [
        'Multi-Target ECFP4 QSAR Selectivity Report',
        'EGFR ROC-AUC: %.4f; PR-AUC: %.4f; EF1%%: %.4f.' % (t['EGFR']['metrics']['ROC-AUC'], t['EGFR']['metrics']['PR-AUC'], t['EGFR']['metrics']['EF1%']),
        'hERG ROC-AUC: %.4f; PR-AUC: %.4f; EF1%%: %.4f.' % (t['hERG']['metrics']['ROC-AUC'], t['hERG']['metrics']['PR-AUC'], t['hERG']['metrics']['EF1%']),
        'Best target: %s (ROC-AUC %.4f).' % (e['summary']['best_target'], e['summary']['best_roc_auc']),
    ]
    await session.write_bytes(f'{OUT_DIR}/multitarget_report.odt', build_odt(paras))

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
    txt = await _read('multitarget_metrics.csv')
    if txt:
        try:
            rows = parse_csv(txt); exp = parse_csv((REF / 'metrics_expected.csv').read_text(encoding='utf-8'))
            if [r.get('target') for r in rows] == [r['target'] for r in exp]:
                score += 0.10
                ok = 0; tot = 0
                for g, r in zip(rows, exp):
                    for k in ('n_train', 'n_test'):
                        tot += 1
                        try:
                            if int(float(g[k])) == int(float(r[k])): ok += 1
                        except Exception:
                            pass
                    for k in ('ROC-AUC', 'PR-AUC', 'EF1%', 'EF5%', 'MCC@50%', 'MCC@70%'):
                        tot += 1
                        try:
                            if abs(float(g[k]) - float(r[k])) <= 0.01: ok += 1
                        except Exception:
                            pass
                score += 0.30 * ok / tot if tot else 0.0
        except Exception:
            pass
    j = await _read('multitarget_summary.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            total += 1
            if int(g.get('n_targets', -1)) == e['summary']['n_targets']: passed += 1
            total += 1
            if str(g.get('best_target')) == e['summary']['best_target'] and abs(float(g.get('best_roc_auc', -9)) - e['summary']['best_roc_auc']) <= 0.01: passed += 1
            for name in ('EGFR', 'hERG'):
                gt = (g.get('targets') or {}).get(name) or {}; et = e['summary']['targets'][name]
                for k in ('n_train', 'n_test', 'n_train_active', 'n_test_active'):
                    total += 1
                    if int(gt.get(k, -1)) == et[k]: passed += 1
                gm = gt.get('metrics') or {}
                for k, v in et['metrics'].items():
                    total += 1
                    if k in gm and abs(float(gm[k]) - v) <= 0.01: passed += 1
            score += 0.25 * passed / total if total else 0.0
        except Exception:
            pass
    ods = await _bytes('multitarget_dashboard.ods')
    if ods:
        try:
            if ods_has_chart(ods): score += 0.10
            body = zip_text(ods) or ''
            if 'EGFR' in body and 'hERG' in body: score += 0.05
        except Exception:
            pass
    odt = await _bytes('multitarget_report.odt')
    if odt:
        try:
            body = zip_text(odt) or ''
            checks = 0
            for name in ('EGFR', 'hERG'):
                m = e['summary']['targets'][name]['metrics']
                if has_number_close(body, m['ROC-AUC'], 0.01): checks += 1
                if has_number_close(body, m['PR-AUC'], 0.01): checks += 1
                if has_number_close(body, m['EF1%'], 0.05): checks += 1
            score += 0.20 * checks / 6
        except Exception:
            pass
    return [round(score, 3)]