"""Complex paper-grounded task: fixed-budget virtual screening strategy benchmark (Beyond the Score, IJMS)."""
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

STRATEGIES = ['Single QSAR','Single MCS','Single Docking','Best-Rank Fusion (QSAR-MCS)','Best-Rank Fusion (3-Method)','Worst-Rank Fusion (QSAR-MCS)','Worst-Rank Fusion (3-Method)','Consensus (Mean Rank 3M)','Sequential (QSAR -> MCS)','Sequential (MCS -> QSAR)','Sequential (QSAR -> Docking)','Sequential (Docking -> QSAR)','Sequential (MCS -> Docking)','Sequential (Docking -> MCS)','Sequential (3-Stage: QSAR -> MCS -> Docking)','Sequential (3-Stage: QSAR -> Docking -> MCS)','Sequential (3-Stage: MCS -> QSAR -> Docking)','Sequential (3-Stage: MCS -> Docking -> QSAR)','Sequential (3-Stage: Docking -> QSAR -> MCS)','Sequential (3-Stage: Docking -> MCS -> QSAR)']

DESCRIPTION = (
    "你是一名计算药物发现研究员。请基于 paper code（Tomarchio et al., Beyond the Score, IJMS）提供的 5 个靶点虚拟筛选打分数据，在固定实验预算下复现 20 种整合策略的基准比较，并在 **LibreOffice Calc / Writer** 中产出图表和报告。\n"
    "输入：/home/cua/data/training/ 下含 5 个靶点 AChE、EGFR、hERG、HIV1-P、PPARγ；每个靶点有三份打分文件：docking/Enrichment_<T>.csv（smiles,CNN_VS,exp_active）、graph analysis/<T>_graph.csv（smiles,consensus_max_score）、<T>/qsar_pipeline_results/VS_QSAR_predictions.csv（smiles,probability）。\n\n"
    "确定性方法：\n"
    "1. 用 RDKit 将 SMILES 转为 isomeric canonical SMILES（Chem.MolToSmiles(mol, isomericSmiles=True)）后按 smiles 去重；以 docking 文件为左表，依次 inner join MCS、QSAR 文件，得到合并数据集（每靶点应有 50 个 exp_active==1）。\n"
    "2. 记分数 Q=probability、M=consensus_max_score、D=CNN_VS。对每个 cutoff c in {1.0%,5.0%,10.0%}：预算 B = max(1, floor(N_total * c))。\n"
    "3. 定义 rank_min：按分数降序排列，并列分数共享该组起始 rank，后续 rank 按并列组大小递增（如 0.9,0.8,0.8,0.7 -> 1,2,2,4）。\n"
    "4. 20 种策略选择规则：Single QSAR/MCS/Docking = 分数降序取前 B；Best-Rank Fusion (QSAR-MCS)=按 min(rankQ,rankM) 升序取前 B；Best-Rank Fusion (3-Method)=min(rankQ,rankM,rankD) 升序取前 B；Worst-Rank Fusion (QSAR-MCS)=max(rankQ,rankM) 升序取前 B；Worst-Rank Fusion (3-Method)=max(rankQ,rankM,rankD) 升序取前 B；Consensus (Mean Rank 3M)=(rankQ+rankM+rankD)/3 升序取前 B；两阶段 Sequential (A -> B)：先在全体中按 A 降序取前 min(N,2B) 个，再在其中按 B 降序取前 B；三阶段 Sequential (3-Stage: A -> B -> C)：先按 A 取前 min(N,3B)，再按 B 取前 min(剩余数,2B)，最后按 C 取前 B。全部排序使用稳定排序。\n"
    "5. 每个选择集计算 TP=选中且 exp_active==1 的数量，Recall=100*TP/50，Precision=100*TP/B，Selected_N=B。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- strategy_performance.csv：列 Target,Cutoff,Strategy,Budget_B,Selected_N,TP,Recall,Precision，共 300 行；Strategy 必须使用以下 20 个名称：" + str(STRATEGIES) + "\n"
    "- benchmark_summary.json：字段 n_rows,targets,cutoffs,n_strategies,strategies,best_strategy_by_cutoff（每个 cutoff 的 strategy,mean_recall,mean_precision,mean_tp，按各靶点求平均）, best_overall_strategy（跨全部 300 行按各策略求平均的 strategy,mean_recall,mean_precision,mean_tp）；均值保留 4 位。\n"
    "- benchmark_dashboard.ods：Calc 中含各策略平均 Recall 的汇总表与柱状图（必须含图表对象）。\n"
    "- benchmark_report.odt：Writer 报告，须写出 1.0%、5.0%、10.0% 三档的最佳策略名称及其 mean_recall。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='vs-fixed-budget-benchmark', description=DESCRIPTION,
                    metadata={'software': 'RDKit/Python + LibreOffice Calc/Writer', 'workflow': 'T1,P1,D4', 'domain': 'paper-bio', 'source_repo': 'elisabettatomarchio/beyond-the-score-vs-benchmark'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_bytes('/tmp/vs_inputs.tar.gz', (ASSETS / 'vs_inputs.tar.gz').read_bytes())
    await session.run_command(f'tar -xzf /tmp/vs_inputs.tar.gz -C {IN_DIR}', check=False)

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp(); s = e['summary']
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    cols = ['Target', 'Cutoff', 'Strategy', 'Budget_B', 'Selected_N', 'TP', 'Recall', 'Precision']
    lines = [','.join(cols)]
    for r in e['rows']:
        lines.append(','.join(str(r[c]) for c in cols))
    await session.write_file(f'{OUT_DIR}/strategy_performance.csv', '\n'.join(lines) + '\n')
    await session.write_file(f'{OUT_DIR}/benchmark_summary.json', json.dumps(s, indent=2, ensure_ascii=False) + '\n')
    dash = [['cutoff', 'strategy', 'mean_recall', 'mean_precision']]
    for c in s['cutoffs']:
        b = s['best_strategy_by_cutoff'][c]
        dash.append([c, b['strategy'], b['mean_recall'], b['mean_precision']])
    allrows = [['strategy', 'mean_recall', 'mean_precision']]
    for strat in s['strategies']:
        vals = [r for r in e['rows'] if r['Strategy'] == strat]
        mr = round(sum(r['Recall'] for r in vals) / len(vals), 4)
        mp = round(sum(r['Precision'] for r in vals) / len(vals), 4)
        allrows.append([strat, mr, mp])
    await session.write_bytes(f'{OUT_DIR}/benchmark_dashboard.ods', build_ods({'BestByCutoff': dash, 'StrategyMeans': allrows}, chart=True))
    paras = ['Fixed-Budget Virtual Screening Strategy Benchmark', '20 integration strategies across 5 targets and 3 budgets (300 rows).']
    for c in s['cutoffs']:
        b = s['best_strategy_by_cutoff'][c]
        paras.append('Cutoff %s best strategy: %s, mean recall %.4f, mean precision %.4f.' % (c, b['strategy'], b['mean_recall'], b['mean_precision']))
    paras.append('Overall best strategy: %s, mean recall %.4f.' % (s['best_overall_strategy']['strategy'], s['best_overall_strategy']['mean_recall']))
    await session.write_bytes(f'{OUT_DIR}/benchmark_report.odt', build_odt(paras))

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
    txt = await _read('strategy_performance.csv')
    if txt:
        try:
            rows = parse_csv(txt)
            exp = {(r['Target'], r['Cutoff'], r['Strategy']): r for r in e['rows']}
            got = {}
            for r in rows:
                try:
                    got[(str(r['Target']).strip(), str(r['Cutoff']).strip(), str(r['Strategy']).strip())] = r
                except Exception:
                    pass
            inter = set(got) & set(exp)
            if len(got) == len(exp) and set(got) == set(exp):
                score += 0.20
            else:
                score += 0.20 * len(inter) / max(len(exp), 1)
            ok = 0
            for k in inter:
                g, r = got[k], exp[k]
                try:
                    good = int(float(g['Budget_B'])) == r['Budget_B'] and int(float(g['Selected_N'])) == r['Selected_N'] and int(float(g['TP'])) == r['TP'] and abs(float(g['Recall']) - r['Recall']) <= 0.02 and abs(float(g['Precision']) - r['Precision']) <= 0.05
                    if good: ok += 1
                except Exception:
                    pass
            score += 0.30 * ok / max(len(exp), 1)
        except Exception:
            pass
    j = await _read('benchmark_summary.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k, v in s.items():
                total += 1; gv = g.get(k)
                if gv is None: continue
                ok = False
                try:
                    if isinstance(v, dict):
                        if k == 'best_strategy_by_cutoff':
                            ok = all(c in gv and str(gv[c].get('strategy')) == v[c]['strategy'] and abs(float(gv[c].get('mean_recall', -9)) - v[c]['mean_recall']) <= 0.05 and abs(float(gv[c].get('mean_precision', -9)) - v[c]['mean_precision']) <= 0.05 for c in v)
                        else:
                            ok = str(gv.get('strategy')) == v['strategy'] and abs(float(gv.get('mean_recall', -9)) - v['mean_recall']) <= 0.05 and abs(float(gv.get('mean_precision', -9)) - v['mean_precision']) <= 0.05
                    elif isinstance(v, list): ok = ([str(x) for x in gv] == [str(x) for x in v])
                    elif isinstance(v, int): ok = int(gv) == v
                    else: ok = str(gv) == str(v)
                except Exception:
                    pass
                if ok: passed += 1
            score += 0.20 * passed / total if total else 0.0
        except Exception:
            pass
    ods = await _bytes('benchmark_dashboard.ods')
    if ods:
        try:
            if ods_has_chart(ods):
                score += 0.10
            body = zip_text(ods) or ''
            if 'Best-Rank Fusion' in body or 'Single QSAR' in body:
                score += 0.05
        except Exception:
            pass
    odt = await _bytes('benchmark_report.odt')
    if odt:
        try:
            body = zip_text(odt) or ''
            if body:
                checks = 0
                for c in s['cutoffs']:
                    b = s['best_strategy_by_cutoff'][c]
                    if b['strategy'] in body and has_number_close(body, b['mean_recall'], 0.5): checks += 1
                score += 0.15 * checks / 3
        except Exception:
            pass
    return [round(score, 3)]