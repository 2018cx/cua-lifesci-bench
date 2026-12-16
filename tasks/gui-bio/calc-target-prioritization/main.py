"""GUI-centered task: target prioritization in LibreOffice Calc with chart dashboard."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import build_ods, ods_has_chart, zip_text  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.1'

DESCRIPTION = (
    "你是一名靶点发现研究员，主要使用 **LibreOffice Calc 图形界面** 完成靶点优先级评估与可视化（Python/脚本仅用于辅助计算单个分量）。\n"
    "输入：/home/cua/data/evidence.csv，含 18 个候选基因的列：gene, gwas_p（GWAS 最小 p 值）, depmap_effect（DepMap CRISPR 效应，越负越依赖）, expression_specificity（0-1 组织特异性）, baseline_expression（正常组织表达 TPM）, tractability_score（0-1 可成药性）, safety_penalty（0-1 安全性惩罚，越高越危险）。\n\n"
    "评价规则：\n"
    "1. 准入过滤：仅保留 baseline_expression >= 1.0 且 safety_penalty <= 0.6 的基因进入排名。\n"
    "2. 在准入基因集合内，对 G=-log10(gwas_p)、D=-depmap_effect、E=expression_specificity、T=tractability_score、S=safety_penalty 分别做 min-max 归一化到 [0,1]。\n"
    "3. composite = 0.35*G_norm + 0.25*D_norm + 0.20*E_norm + 0.20*T_norm - 0.15*S_norm；按 composite 降序（并列按基因名字母序）排名，rank 从 1 开始。\n"
    "4. top_evidence = 四个正贡献（genetics=0.35*G_norm, dependency=0.25*D_norm, specificity=0.20*E_norm, tractability=0.20*T_norm）中最大者的名称，并列按 genetics > dependency > specificity > tractability 顺序。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- target_ranking.csv：列 rank,gene,composite,genetics_score,dependency_score,specificity_score,tractability_score,safety_penalty（仅准入基因；各 *_score 为对应归一化值，safety_penalty 为 S_norm），数值至少 4 位小数。\n"
    "- target_dashboard.ods：在 Calc 中打开该表并插入柱状图（以基因为分类、composite 为数值）保存，必须包含图表对象。\n"
    "- shortlist.json：{\"n_eligible\": int, \"top10\": [{\"rank\": int, \"gene\": str, \"composite\": float, \"top_evidence\": str}, ...]}（按排名取前 10）。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='calc-target-prioritization', description=DESCRIPTION,
                    metadata={'software': 'LibreOffice Calc', 'workflow': 'T1,T8', 'domain': 'bioinformatics-gui'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_file(f'{IN_DIR}/evidence.csv', (ASSETS / 'evidence.csv').read_text(encoding='utf-8'))

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    cols = ['rank', 'gene', 'composite', 'genetics_score', 'dependency_score', 'specificity_score', 'tractability_score', 'safety_penalty']
    rows = ['rank,gene,composite,genetics_score,dependency_score,specificity_score,tractability_score,safety_penalty']
    for r in e['ranking']:
        vals = []
        for c in cols:
            v = r[c]
            vals.append('%.4f' % v if isinstance(v, float) else str(v))
        rows.append(','.join(vals))
    await session.write_file(f'{OUT_DIR}/target_ranking.csv', '\n'.join(rows) + '\n')
    sheet = [['gene', 'composite']] + [[r['gene'], r['composite']] for r in e['ranking']]
    await session.write_bytes(f'{OUT_DIR}/target_dashboard.ods', build_ods({'Ranking': [[c for c in cols]] + [[r[c] for c in cols] for r in e['ranking']], 'Chart': sheet}, chart=True))
    await session.write_file(f'{OUT_DIR}/shortlist.json', json.dumps(e['shortlist'], indent=2) + '\n')

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); ranking = e['ranking']; score = 0.0
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    txt = await _read('target_ranking.csv')
    if txt:
        try:
            got = parse_csv(txt)
            if [r.get('gene') for r in got] == [r['gene'] for r in ranking]:
                score += 0.25
                if all(abs(float(g['composite']) - r['composite']) <= 0.002 for g, r in zip(got, ranking)):
                    score += 0.08
                if all(abs(float(g['genetics_score']) - r['genetics_score']) <= 0.003 and abs(float(g['safety_penalty']) - r['safety_penalty']) <= 0.003 for g, r in zip(got, ranking)):
                    score += 0.02
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/target_dashboard.ods'):
            data = await session.read_bytes(f'{OUT_DIR}/target_dashboard.ods')
            if ods_has_chart(data):
                score += 0.20
                body = zip_text(data) or ''
                if ranking[0]['gene'] in body:
                    score += 0.10
    except Exception:
        pass
    j = await _read('shortlist.json')
    if j:
        try:
            g = json.loads(j)
            exp_sl = e['shortlist']
            if int(g.get('n_eligible', -1)) == exp_sl['n_eligible']:
                score += 0.10
            gt = g.get('top10', [])
            if len(gt) == len(exp_sl['top10']) and all(str(a.get('gene')) == b['gene'] and int(a.get('rank')) == b['rank'] and str(a.get('top_evidence')) == b['top_evidence'] for a, b in zip(gt, exp_sl['top10'])):
                score += 0.25
            elif len(gt) == len(exp_sl['top10']) and all(str(a.get('gene')) == b['gene'] for a, b in zip(gt, exp_sl['top10'])):
                score += 0.12
        except Exception:
            pass
    return [round(score, 3)]