"""GUI-centered task: map p53 mutation hotspots on 1TSR in PyMOL."""
from __future__ import annotations
import json, sys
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
    "你是一名肿瘤结构生物学研究员，主要使用 **PyMOL 图形界面** 在真实 p53-DNA 复合物结构 1TSR 上标注肿瘤突变热点并出图（少量 PyMOL 命令/脚本用于读取坐标是允许的）。\n"
    "输入：/home/cua/data/1TSR.pdb（p53 核心结构域与 DNA 复合物；蛋白链 A/B/C，DNA 链 E/F）。\n\n"
    "任务步骤：\n"
    "1. 在 PyMOL 中打开 1TSR.pdb，聚焦 chain A 上的 6 个经典突变热点残基：175、245、248、249、273、282。\n"
    "2. 读取这 6 个残基在 chain A 的三字母残基名与 CA 原子坐标，导出 /home/cua/out/hotspots.csv，列为 site,chain,resnum,resname,ca_x,ca_y,ca_z（site 用 R175、G245、R248、R249、R273、R282 格式，坐标保留 3 位小数，按 resnum 升序）。\n"
    "3. 计算每个热点残基 CA 到 DNA 原子（链 E/F）的最小距离，判断哪个热点离 DNA 最近，写入 /home/cua/out/summary.json：{\"pdb_id\": \"1TSR\", \"chain\": \"A\", \"n_hotspots\": 6, \"closest_hotspot_to_dna\": 离 DNA 最近热点的 site 标签}。\n"
    "4. 在 PyMOL 中把 6 个热点残基高亮（如红色球状/棍状），显示蛋白 cartoon 与 DNA，设置白色背景和能同时看到热点与 DNA 的视角，输出至少 1000x750 的 PNG 到 /home/cua/out/hotspot_map.png。\n"
    "5. 保存 PyMOL 会话到 /home/cua/out/hotspot_map.pse（必须包含 1TSR 结构）。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='pymol-tp53-hotspots', description=DESCRIPTION,
                    metadata={'software': 'PyMOL', 'workflow': 'D1,D6', 'domain': 'bioinformatics-gui'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_bytes(f'{IN_DIR}/1TSR.pdb', (ASSETS / '1TSR.pdb').read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    lines = ['site,chain,resnum,resname,ca_x,ca_y,ca_z']
    for r in e['hotspots']:
        lines.append('%s,%s,%d,%s,%.3f,%.3f,%.3f' % (r['site'], r['chain'], r['resnum'], r['resname'], r['ca_x'], r['ca_y'], r['ca_z']))
    await session.write_file(f'{OUT_DIR}/hotspots.csv', '\n'.join(lines) + '\n')
    await session.write_file(f'{OUT_DIR}/summary.json', json.dumps({'pdb_id': e['pdb_id'], 'chain': e['chain'], 'n_hotspots': e['n_hotspots'], 'closest_hotspot_to_dna': e['closest_hotspot_to_dna']}, indent=2) + '\n')
    pml = [
        f'load {IN_DIR}/1TSR.pdb, p53dna',
        'hide everything',
        'show cartoon, chain A',
        'show cartoon, chain E or chain F',
        'color grey80, chain A',
        'color slate, chain E or chain F',
        'select hotspots, chain A and resi 175+245+248+249+273+282',
        'show spheres, hotspots',
        'color red, hotspots',
        'set sphere_scale, 0.35, hotspots',
        'set bg_rgb, white',
        'orient chain A',
        'zoom hotspots, 8',
        f'png {OUT_DIR}/hotspot_map.png, width=1200, height=900, dpi=150, ray=1',
        f'save {OUT_DIR}/hotspot_map.pse',
    ]
    await session.write_file('/tmp/solve_hotspots.pml', '\n'.join(pml) + '\n')
    await session.run_command('pymol -cq /tmp/solve_hotspots.pml > /tmp/pymol_hotspots.log 2>&1', check=False)

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); score = 0.0; exp = {r['site']: r for r in e['hotspots']}
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    txt = await _read('hotspots.csv')
    if txt:
        try:
            got = parse_csv(txt)
            by_site = {}
            for r in got:
                by_site[str(r.get('site', '')).strip().upper()] = r
            if set(by_site) == set(exp):
                score += 0.15
                names = sum(1 for s, r in exp.items() if str(by_site[s].get('resname', '')).strip().upper() == r['resname'] and int(float(by_site[s].get('resnum', -1))) == r['resnum'] and str(by_site[s].get('chain', '')).strip().upper() == 'A')
                score += 0.15 * names / len(exp)
                coords = 0
                for s, r in exp.items():
                    try:
                        d = max(abs(float(by_site[s]['ca_x']) - r['ca_x']), abs(float(by_site[s]['ca_y']) - r['ca_y']), abs(float(by_site[s]['ca_z']) - r['ca_z']))
                        if d <= 0.5: coords += 1
                    except Exception:
                        pass
                score += 0.15 * coords / len(exp)
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/hotspot_map.png'):
            b = await session.read_bytes(f'{OUT_DIR}/hotspot_map.png')
            info = png_info(b)
            if info and info[0] >= 1000 and info[1] >= 750 and len(b) >= 15000:
                score += 0.20
            elif info and info[0] >= 600 and info[1] >= 450 and len(b) >= 8000:
                score += 0.10
    except Exception:
        pass
    try:
        if await session.file_exists(f'{OUT_DIR}/hotspot_map.pse'):
            b = await session.read_bytes(f'{OUT_DIR}/hotspot_map.pse')
            if len(b) >= 30000 and (b.startswith(b'}q') or b.startswith(b'\x80')) and (b'ATOM' in b or b'ARG' in b or b'1TSR' in b):
                score += 0.15
    except Exception:
        pass
    s_txt = await _read('summary.json')
    if s_txt:
        try:
            got = json.loads(s_txt)
            if int(got.get('n_hotspots', -1)) == e['n_hotspots']:
                score += 0.05
            if str(got.get('pdb_id', '')).upper() == '1TSR' and str(got.get('chain', '')).upper() == 'A':
                score += 0.05
            if str(got.get('closest_hotspot_to_dna', '')).upper() == e['closest_hotspot_to_dna'].upper():
                score += 0.10
        except Exception:
            pass
    return [round(score, 3)]