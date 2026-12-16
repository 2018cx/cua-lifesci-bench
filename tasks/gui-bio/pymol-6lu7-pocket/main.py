"""GUI-centered bioinformatics task: PyMOL binding-pocket analysis of SARS-CoV-2 Mpro (6LU7)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import png_info  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.1'

DESCRIPTION = (
    "你是一名结构生物学研究员，主要使用 **PyMOL 图形界面** 分析 SARS-CoV-2 主蛋白酶 6LU7 的配体结合口袋并出图（少量 PyMOL 命令/脚本用于距离测量是允许的）。\n"
    "输入：/home/cua/data/6LU7.pdb（真实 PDB 结构：蛋白在 chain A，N3 类抑制剂配体在 chain C）。\n\n"
    "任务步骤：\n"
    "1. 在 PyMOL 中打开 6LU7.pdb，确认蛋白（chain A）与配体（chain C）的表示方式，给配体一个清晰可辨的显示（如 sticks）。\n"
    "2. 找出 chain A 中任意重原子与 chain C 配体任意重原子最小距离 ≤ 4.5 Å 的全部残基（结合口袋）。\n"
    "3. 把这些残基导出为 /home/cua/out/pocket_residues.csv，表头为 chain,resnum,resname,min_dist，按 resnum 升序；min_dist 为残基到配体的最小距离（Å，保留两位小数）。\n"
    "4. 在 PyMOL 中把口袋残基着色（如红色/橙色）并显示侧链，配体用另一种颜色，设置白色背景与合适视角，输出至少 1000x750 的清晰 PNG 到 /home/cua/out/pocket.png。\n"
    "5. 保存 PyMOL 会话文件到 /home/cua/out/pocket.pse（必须包含 6LU7 结构）。\n"
    "6. 写出 /home/cua/out/summary.json：{\"n_pocket_residues\": 口袋残基数, \"closest_residue\": 距离配体最近的残基（如 CYS145 格式）, \"ligand_chain\": 配体所在链}。\n"
    "所有交付物写到 /home/cua/out/。"
)


def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))


@cb.tasks_config
def load():
    return [cb.Task(task_id='pymol-6lu7-pocket', description=DESCRIPTION,
                    metadata={'software': 'PyMOL', 'workflow': 'D1,D6', 'domain': 'bioinformatics-gui'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]


@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_bytes(f'{IN_DIR}/6LU7.pdb', (ASSETS / '6LU7.pdb').read_bytes())


@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    lines = ['chain,resnum,resname,min_dist']
    for r in e['residues']:
        lines.append('%s,%d,%s,%.2f' % (r['chain'], r['resnum'], r['resname'], r['min_dist']))
    await session.write_file(f'{OUT_DIR}/pocket_residues.csv', '\n'.join(lines) + '\n')
    await session.write_file(f'{OUT_DIR}/summary.json', json.dumps({'n_pocket_residues': e['n_pocket_residues'], 'closest_residue': e['closest_residue'], 'ligand_chain': e['ligand_chain']}, indent=2) + '\n')
    pml = [
        f'load {IN_DIR}/6LU7.pdb, complex',
        'select ligand, chain C',
        'select pocket, (chain A) within 4.5 of ligand',
        'hide everything',
        'show cartoon, complex and polymer.protein',
        'show sticks, ligand',
        'show lines, pocket',
        'color grey80, complex and polymer.protein',
        'color red, pocket',
        'color cyan, ligand',
        'set bg_rgb, white',
        'orient ligand',
        'zoom ligand, 6',
        f'png {OUT_DIR}/pocket.png, width=1200, height=900, dpi=150, ray=1',
        f'save {OUT_DIR}/pocket.pse',
    ]
    await session.write_file('/tmp/solve_pocket.pml', '\n'.join(pml) + '\n')
    await session.run_command('pymol -cq /tmp/solve_pocket.pml > /tmp/pymol_solve.log 2>&1', check=False)


@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); score = 0.0
    exp = {r['resnum']: r for r in e['residues']}
    async def _read(name):
        try:
            if await session.file_exists(f'{OUT_DIR}/{name}'):
                return await session.read_file(f'{OUT_DIR}/{name}')
        except Exception:
            pass
        return None
    txt = await _read('pocket_residues.csv')
    if txt:
        try:
            rows = parse_csv(txt)
            got = {}
            for r in rows:
                try:
                    num = int(float(str(r.get('resnum', '')).strip()))
                    got[num] = (str(r.get('resname', '')).strip().upper(), float(r.get('min_dist', '')))
                except Exception:
                    pass
            inter = set(got) & set(exp)
            union = set(got) | set(exp)
            jac = len(inter) / len(union) if union else 0.0
            if jac >= 0.9:
                score += 0.30
            elif jac >= 0.7:
                score += 0.15
            if inter:
                names_ok = sum(1 for n in inter if got[n][0] == exp[n]['resname']) / len(inter)
                dist_ok = sum(1 for n in inter if abs(got[n][1] - exp[n]['min_dist']) <= 0.4) / len(inter)
                if names_ok >= 0.95 and dist_ok >= 0.90:
                    score += 0.20
                elif names_ok >= 0.8 and dist_ok >= 0.7:
                    score += 0.10
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/pocket.png'):
            b = await session.read_bytes(f'{OUT_DIR}/pocket.png')
            info = png_info(b)
            if info and info[0] >= 1000 and info[1] >= 750 and len(b) >= 15000:
                score += 0.20
            elif info and info[0] >= 600 and info[1] >= 450 and len(b) >= 8000:
                score += 0.10
    except Exception:
        pass
    try:
        if await session.file_exists(f'{OUT_DIR}/pocket.pse'):
            b = await session.read_bytes(f'{OUT_DIR}/pocket.pse')
            if len(b) >= 30000 and (b.startswith(b'}q') or b.startswith(b'\x80')) and (b'ATOM' in b or b'CYS' in b or b'6LU7' in b):
                score += 0.15
    except Exception:
        pass
    s_txt = await _read('summary.json')
    if s_txt:
        try:
            got = json.loads(s_txt)
            if int(got.get('n_pocket_residues', -1)) == e['n_pocket_residues'] and str(got.get('closest_residue', '')).upper() == e['closest_residue'].upper() and str(got.get('ligand_chain', '')).upper() == e['ligand_chain'].upper():
                score += 0.15
            elif str(got.get('closest_residue', '')).upper() == e['closest_residue'].upper() and str(got.get('ligand_chain', '')).upper() == e['ligand_chain'].upper():
                score += 0.08
        except Exception:
            pass
    return [round(score, 3)]