"""GUI-centered task: build a 4-slide study report deck in LibreOffice Impress."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.gui_viz_lib import build_odp, zip_names, zip_text, has_number_close  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.1'

DESCRIPTION = (
    "你是一名科研项目汇报人，主要使用 **LibreOffice Impress 图形界面** 制作一套研究汇报幻灯片（可少量脚本辅助整理文字）。\n"
    "输入（/home/cua/data/）：study_brief.json（项目标题、使用工具、关键结果数字）；figure.png（需要在结果页插入的汇总图）。\n\n"
    "请在 Impress 中制作并保存 /home/cua/out/study_deck.odp，至少 4 页：\n"
    "1. 封面页：项目标题 + 副标题；\n"
    "2. 背景与方法页：说明使用的软件工具（ImageJ、PyMOL、IGV、LibreOffice 等）；\n"
    "3. 结果页：插入 /home/cua/data/figure.png 图片，并写出关键结果：top target 名称与 composite 值、准入靶点数 n_eligible、两组 median OS（210 与 145 天）、log-rank p 值、两组 response rate（小数或百分数）、ADMET 排名第一的 target/drug 及 score；\n"
    "4. 结论与下一步页：总结并给出后续计划。\n"
    "要求：所有关键数字必须与 study_brief.json 一致；结果页必须嵌入 figure.png；保存为 ODP 格式。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

def _brief():
    return json.loads((ASSETS / 'study_brief.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='impress-study-deck', description=DESCRIPTION,
                    metadata={'software': 'LibreOffice Impress', 'workflow': 'T8,P11', 'domain': 'bioinformatics-gui'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_file(f'{IN_DIR}/study_brief.json', (ASSETS / 'study_brief.json').read_text(encoding='utf-8'))
    await session.write_bytes(f'{IN_DIR}/figure.png', (ASSETS / 'figure.png').read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    b = _brief(); r = b['results']
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    slides = [
        [b['project_title'], 'Integrated GUI Bioinformatics Study Report'],
        ['Background and Methods', 'Tools: ' + ', '.join(b['tools']), 'Workflow: image quantification, structural analysis, variant review, spreadsheet modeling and reporting'],
        ['Key Results', 'Top target: %s (composite %.4f), eligible targets: %d' % (r['top_target'], r['top_composite'], r['n_eligible_targets']), 'Median OS: treatment %d days vs control %d days; log-rank p = %.4f' % (r['median_os_treatment_days'], r['median_os_control_days'], r['logrank_p']), 'Response rate: treatment %.1f%% vs control %.1f%%' % (100 * r['response_rate_treatment'], 100 * r['response_rate_control']), 'ADMET top: %s / %s score %.4f' % (r['admet_top_target'], r['admet_top_drug'], r['admet_top_score'])],
        ['Conclusions and Next Steps', 'Integrated evidence supports %s as the lead target' % r['top_target'], 'Next: validate in independent cohorts and expand compound testing'],
    ]
    odp = build_odp(slides, image_png=(ASSETS / 'figure.png').read_bytes())
    await session.write_bytes(f'{OUT_DIR}/study_deck.odp', odp)

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); score = 0.0
    try:
        if await session.file_exists(f'{OUT_DIR}/study_deck.odp'):
            data = await session.read_bytes(f'{OUT_DIR}/study_deck.odp')
            body = zip_text(data) or ''
            names = zip_names(data)
            if body:
                pages = body.count('<draw:page ')+body.count('<draw:page>')
                if pages >= e['min_slides']:
                    score += 0.30
                elif pages >= 3:
                    score += 0.15
                for val in e['numbers']:
                    tol = 1.0 if val >= 100 else 0.02
                    if has_number_close(body, val, tol, pct=True):
                        score += 0.40 / len(e['numbers'])
                if any(n.startswith('Pictures/') for n in names):
                    score += 0.15
                kw = sum(1 for k in e['keywords'] if k in body)
                score += 0.10 * kw / len(e['keywords'])
                if len(data) >= 10000:
                    score += 0.05
    except Exception:
        pass
    return [round(score, 3)]