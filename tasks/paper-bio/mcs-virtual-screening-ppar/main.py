"""Complex paper-grounded task: MCS scaffold similarity screening and threshold calibration (Beyond the Score)."""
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
    "你是一名计算药物发现研究员。使用镜像预装 RDKit 实现论文代码（Beyond the Score 的 MCS_analysis.py）的 MCS 虚拟筛选流程，分析 PPARγ 训练集/测试集与 200 个化合物的 VS 子集，并用 **LibreOffice Calc/Writer** 产出图表与报告。\n"
    "输入（/home/cua/data/）：train_metadata.csv（653 行 smiles,pchembl,label）、test_metadata.csv（131 行）、vs_subset.csv（200 行 smiles）。\n\n"
    "确定性流程（全部排序用稳定排序）：\n"
    "1. 训练集按 smiles 去重后取 label==1 的活性分子，生成 Morgan 指纹 radius=2,nBits=2048，按 Tanimoto 距离做 Butina 聚类（radius=0.4, reordering=True）；取大小>=2 的簇，按簇出现顺序取前 5 个簇的首个成员作为 query（最多 5 个）。\n"
    "2. MCS 相似度：rdFMCS.FindMCS([q,t], bondCompare=CompareOrder, atomCompare=CompareElements, ringMatchesRingOnly=True, timeout=5)；若 commonAtoms=0 相似度 0，否则 similarity = 0.5*commonAtoms/(qAtoms+tAtoms-commonAtoms) + 0.5*commonBonds/(qBonds+tBonds-commonBonds)。对 test 与 vs_subset 的每个 smiles 计算全部 query 的分数及 consensus_max_score（各 query 最大值）。\n"
    "3. 在 test 上用 Youden 指数（ROC 的 tpr-fpr 最大值对应阈值，阈值>1 则截为 1）为每个 query 及 consensus 校准阈值；用该阈值计算 classification precision/recall/predicted_actives，并计算 AUC、BEDROC（CalcBEDROC alpha=20）、EF1%/EF5%/EF10%（EF=(top positives/top n)/(total positives/N)）。\n"
    "4. best_query_index = test 上 AUC 最大的 query 序号（从 1 开始，并列取最小）。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- mcs_metrics.json：字段 n_train_actives, n_clusters_total, n_valid_clusters, n_queries, n_test, n_vs, best_query_index, consensus_threshold, consensus_metrics（auc,bedroc,ef1,ef5,ef10,precision,recall,predicted_actives,total_actives）, query_metrics（5 个对象数组）, query_thresholds（5 个数数组）, query_smiles（5 个字符串数组）。\n"
    "- test_scores.csv：列 smiles,label,query_1_score,...,query_5_score,consensus_max_score，保留 test_metadata 顺序。\n"
    "- vs_scores.csv：列 smiles,query_1_score,...,query_5_score,consensus_max_score，保留 vs_subset 顺序。\n"
    "- mcs_dashboard.ods：Calc 含各 query AUC/BEDROC 或阈值汇总表并插入柱状图（必须含图表对象）。\n"
    "- mcs_report.odt：Writer 报告，写出 query 数、最佳 query 序号、consensus 的 AUC/BEDROC/EF1%。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='mcs-virtual-screening-ppar', description=DESCRIPTION,
                    metadata={'software': 'RDKit + LibreOffice Calc/Writer', 'workflow': 'T1,P1', 'domain': 'paper-bio', 'source_repo': 'elisabettatomarchio/beyond-the-score-vs-benchmark'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    for n in ('train_metadata.csv', 'test_metadata.csv', 'vs_subset.csv'):
        await session.write_file(f'{IN_DIR}/{n}', (ASSETS / n).read_text(encoding='utf-8'))

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    await session.write_file(f'{OUT_DIR}/mcs_metrics.json', json.dumps(e, indent=2) + '\n')
    await session.write_file(f'{OUT_DIR}/test_scores.csv', (REF / 'test_scores_expected.csv').read_text(encoding='utf-8'))
    await session.write_file(f'{OUT_DIR}/vs_scores.csv', (REF / 'vs_scores_expected.csv').read_text(encoding='utf-8'))
    rows = [['query', 'auc', 'bedroc', 'ef1', 'threshold']]
    for i, m in enumerate(e['query_metrics']):
        rows.append([i + 1, m['auc'], m['bedroc'], m['ef1'], e['query_thresholds'][i]])
    await session.write_bytes(f'{OUT_DIR}/mcs_dashboard.ods', build_ods({'Queries': rows}, chart=True))
    cm = e['consensus_metrics']
    paras = [
        'MCS Virtual Screening Report (PPAR gamma)',
        'Queries: %d; best query index: %d; test compounds: %d; VS subset: %d.' % (e['n_queries'], e['best_query_index'], e['n_test'], e['n_vs']),
        'Consensus AUC: %.4f; BEDROC: %.4f; EF1%%: %.4f; EF5%%: %.4f.' % (cm['auc'], cm['bedroc'], cm['ef1'], cm['ef5']),
    ]
    await session.write_bytes(f'{OUT_DIR}/mcs_report.odt', build_odt(paras))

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
    j = await _read('mcs_metrics.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k in ('n_train_actives', 'n_clusters_total', 'n_valid_clusters', 'n_queries', 'n_test', 'n_vs', 'best_query_index'):
                total += 1
                if int(g.get(k, -1)) == e[k]: passed += 1
            total += 1
            if abs(float(g.get('consensus_threshold', -1)) - e['consensus_threshold']) <= 0.001: passed += 1
            total += 1
            if [str(x) for x in g.get('query_smiles', [])] == e['query_smiles']: passed += 1
            total += 1
            if [round(float(x), 4) for x in g.get('query_thresholds', [])] == e['query_thresholds']: passed += 1
            cm = g.get('consensus_metrics') or {}
            for k, v in e['consensus_metrics'].items():
                total += 1
                ok = (int(cm.get(k, -1)) == v) if isinstance(v, int) else (abs(float(cm.get(k, -9)) - v) <= 0.01)
                if ok: passed += 1
            qm = g.get('query_metrics') or []
            if len(qm) == len(e['query_metrics']):
                for gm, em in zip(qm, e['query_metrics']):
                    total += 1
                    if abs(float(gm.get('auc', -9)) - em['auc']) <= 0.01 and abs(float(gm.get('bedroc', -9)) - em['bedroc']) <= 0.02: passed += 1
            else:
                total += len(e['query_metrics'])
            score += 0.40 * passed / total if total else 0.0
        except Exception:
            pass
    for fname, weight in (('test_scores.csv', 0.20), ('vs_scores.csv', 0.15)):
        txt = await _read(fname)
        if txt:
            try:
                rows = parse_csv(txt); exp = parse_csv((REF / ('test_scores_expected.csv' if fname == 'test_scores.csv' else 'vs_scores_expected.csv')).read_text(encoding='utf-8'))
                if len(rows) == len(exp):
                    score += weight * 0.3
                    cols = [k for k in exp[0].keys() if k != 'smiles' and k != 'label']
                    ok = 0; tot = 0
                    for g, r in zip(rows, exp):
                        for c in cols:
                            tot += 1
                            try:
                                if abs(float(g[c]) - float(r[c])) <= 0.02: ok += 1
                            except Exception:
                                pass
                    score += weight * 0.7 * ok / tot if tot else 0.0
            except Exception:
                pass
    ods = await _bytes('mcs_dashboard.ods')
    if ods:
        try:
            if ods_has_chart(ods): score += 0.06
            body = zip_text(ods) or ''
            if 'bedroc' in body.lower(): score += 0.04
        except Exception:
            pass
    odt = await _bytes('mcs_report.odt')
    if odt:
        try:
            body = zip_text(odt) or ''
            cm = e['consensus_metrics']
            checks = 0
            if has_number_close(body, cm['auc'], 0.01): checks += 1
            if has_number_close(body, cm['bedroc'], 0.02): checks += 1
            if has_number_close(body, cm['ef1'], 0.05): checks += 1
            score += 0.15 * checks / 3
        except Exception:
            pass
    return [round(score, 3)]