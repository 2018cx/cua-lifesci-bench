"""GUI-centered task: ADMET dashboard + repurposing in LibreOffice Calc."""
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
    "你是一名药物发现数据科学家，主要使用 **LibreOffice Calc 图形界面** 整合药物性质、靶点亲和力与疾病关联数据，并制作图表仪表板（Python/脚本仅用于辅助计算）。\n"
    "输入（/home/cua/data/）：drug_properties.csv（drug_id, drug_name, mw, logp, hbd, hba）；drug_target_affinity.csv（drug_id, target, affinity_nm）；target_disease.csv（target, disease_assoc 0-1）。\n\n"
    "分析规则：\n"
    "1. 每条亲和力记录 pChEMBL = 9 - log10(affinity_nm)。\n"
    "2. 每个药物：primary_target = 亲和力最小（nM 最小）的靶点；best_affinity_nm = 该值；pchembl = 9 - log10(best_affinity_nm)；selectivity_fold = 第二小亲和力 / 最小亲和力（按靶点去重排序；只有一个靶点记 0）。\n"
    "3. druglike = true 当且仅当 mw <= 500 且 logp <= 5 且 hbd <= 5 且 hba <= 10。\n"
    "4. 重定位候选：仅在 druglike 药物中，为每个靶点选出对该靶点 pChEMBL 最高的药物（并列按 drug_id 字母序）；score = pChEMBL * disease_assoc；按 score 降序、target 字母序、drug_id 字母序排名（rank 从 1 开始）。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- drug_profile.csv：列 drug_id,drug_name,primary_target,best_affinity_nm,pchembl,selectivity_fold,druglike（按 drug_id 升序，8 行）。\n"
    "- repurposing_candidates.csv：列 rank,target,drug_id,drug_name,pchembl,disease_assoc,score。\n"
    "- admet_dashboard.ods：在 Calc 中整理药物/候选数据并插入柱状图（如各候选靶点 score 或药物 pchembl），必须包含图表对象。\n"
    "- summary.json：{\"n_drugs\": int, \"n_druglike\": int, \"top_target\": str, \"top_drug\": str, \"top_score\": float}。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='calc-drug-admet-dashboard', description=DESCRIPTION,
                    metadata={'software': 'LibreOffice Calc', 'workflow': 'P1,P3', 'domain': 'bioinformatics-gui'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    for n in ('drug_properties.csv', 'drug_target_affinity.csv', 'target_disease.csv'):
        await session.write_file(f'{IN_DIR}/{n}', (ASSETS / n).read_text(encoding='utf-8'))

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    pc = ['drug_id', 'drug_name', 'primary_target', 'best_affinity_nm', 'pchembl', 'selectivity_fold', 'druglike']
    lines = [','.join(pc)]
    for r in e['profile']:
        vals = []
        for c in pc:
            v = r[c]
            vals.append(('%.4f' % v) if isinstance(v, float) else str(v))
        lines.append(','.join(vals))
    await session.write_file(f'{OUT_DIR}/drug_profile.csv', '\n'.join(lines) + '\n')
    cc = ['rank', 'target', 'drug_id', 'drug_name', 'pchembl', 'disease_assoc', 'score']
    lines = [','.join(cc)]
    for r in e['candidates']:
        vals = []
        for c in cc:
            v = r[c]
            vals.append(('%.4f' % v) if isinstance(v, float) else str(v))
        lines.append(','.join(vals))
    await session.write_file(f'{OUT_DIR}/repurposing_candidates.csv', '\n'.join(lines) + '\n')
    sheet = [['target', 'score']] + [[r['target'], r['score']] for r in e['candidates']]
    await session.write_bytes(f'{OUT_DIR}/admet_dashboard.ods', build_ods({'Profile': [[c for c in pc]] + [[r[c] for c in pc] for r in e['profile']], 'Candidates': [[c for c in cc]] + [[r[c] for c in cc] for r in e['candidates']], 'Chart': sheet}, chart=True))
    await session.write_file(f'{OUT_DIR}/summary.json', json.dumps(e['summary'], indent=2) + '\n')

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
    txt = await _read('drug_profile.csv')
    if txt:
        try:
            got = parse_csv(txt); exp = e['profile']
            if len(got) == len(exp) and all(str(g['drug_id']) == r['drug_id'] and str(g.get('primary_target', '')).strip() == r['primary_target'] and str(g.get('druglike', '')).strip().lower() == r['druglike'] and abs(float(g['pchembl']) - r['pchembl']) <= 0.01 and abs(float(g['selectivity_fold']) - r['selectivity_fold']) <= max(0.02 * r['selectivity_fold'], 0.02) for g, r in zip(got, exp)):
                score += 0.35
            elif len(got) == len(exp) and all(str(g['drug_id']) == r['drug_id'] and abs(float(g.get('pchembl', -99)) - r['pchembl']) <= 0.05 for g, r in zip(got, exp)):
                score += 0.17
        except Exception:
            pass
    txt = await _read('repurposing_candidates.csv')
    if txt:
        try:
            got = parse_csv(txt); exp = e['candidates']
            if len(got) == len(exp) and all(int(float(g['rank'])) == r['rank'] and str(g['target']) == r['target'] and str(g['drug_id']) == r['drug_id'] and abs(float(g['score']) - r['score']) <= 0.02 for g, r in zip(got, exp)):
                score += 0.30
            elif len(got) == len(exp) and all(str(g['target']) == r['target'] for g, r in zip(got, exp)):
                score += 0.12
        except Exception:
            pass
    j = await _read('summary.json')
    if j:
        try:
            g = json.loads(j); exp = e['summary']
            if int(g.get('n_drugs', -1)) == exp['n_drugs'] and int(g.get('n_druglike', -1)) == exp['n_druglike'] and g.get('top_target') == exp['top_target'] and g.get('top_drug') == exp['top_drug'] and abs(float(g.get('top_score', -1)) - exp['top_score']) <= 0.02:
                score += 0.15
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/admet_dashboard.ods'):
            data = await session.read_bytes(f'{OUT_DIR}/admet_dashboard.ods')
            if ods_has_chart(data):
                score += 0.15
                body = zip_text(data) or ''
                if e['summary']['top_target'] in body:
                    score += 0.05
    except Exception:
        pass
    return [round(score, 3)]