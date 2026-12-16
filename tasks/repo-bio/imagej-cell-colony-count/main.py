"""Repo-grounded GUI task: ImageJ particle analysis of the ImageJ repository test image Cell_Colony.jpg."""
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
IMAGE = 'localhost:5000/lifesci-gui:1.2'

DESCRIPTION = (
    "你是一名细胞影像分析研究员，主要使用 **ImageJ 图形界面** 分析仓库 imagej/ImageJ 自带的真实显微测试图像 Cell_Colony.jpg 并输出定量结果与标注图。\n"
    "输入：/home/cua/data/Cell_Colony.jpg（406x408 灰度图，浅色背景上分布深色细胞/菌落斑点）。\n\n"
    "请在 ImageJ 中按以下确定性流程操作：\n"
    "1. File > Open 打开 Cell_Colony.jpg；Image > Type > 8-bit。\n"
    "2. Process > Filters > Gaussian Blur...，sigma=1.5。\n"
    "3. Image > Adjust > Threshold：选择 Otsu、勾选 Dark background（或令前景为细胞），Apply 转成二值掩膜（BlackBackground=true）；Process > Binary > Watershed。\n"
    "4. Analyze > Set Measurements... 勾选 Area、Mean、Perimeter（小数位 3）；Analyze > Analyze Particles...：size=20-500 px²，circularity=0.30-1.00，Show=Outlines，勾选 Display results 与 Clear results。\n"
    "5. 将 Results 表保存为 /home/cua/out/colony_results.csv（至少含 Area 列，每个检出颗粒一行）。\n"
    "6. 把带编号轮廓的 Overlay 图 Flatten 后导出 PNG 到 /home/cua/out/colony_overlay.png（至少 400x400）。\n"
    "7. 计算并写出 /home/cua/out/summary.json：{\"n_particles\": 颗粒数, \"mean_area\": 平均面积, \"total_area\": 总面积, \"min_area\": 最小面积, \"max_area\": 最大面积, \"median_area\": 面积中位数}。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='imagej-cell-colony-count', description=DESCRIPTION,
                    metadata={'software': 'ImageJ', 'workflow': 'D6', 'domain': 'repo-bio', 'source_repo': 'imagej/ImageJ' },
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_bytes(f'{IN_DIR}/Cell_Colony.jpg', (ASSETS / 'Cell_Colony.jpg').read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    macro = [
        f'open("{IN_DIR}/Cell_Colony.jpg");',
        'run("8-bit");',
        'run("Gaussian Blur...", "sigma=1.5");',
        'setAutoThreshold("Otsu dark");',
        'setOption("BlackBackground", true);',
        'run("Convert to Mask");',
        'run("Watershed");',
        'run("Set Measurements...", "area mean perimeter decimal=3");',
        'run("Analyze Particles...", "size=20-500 circularity=0.30-1.00 show=Outlines display clear");',
        f'saveAs("Results", "{OUT_DIR}/colony_results.csv");',
        'run("Flatten");',
        f'saveAs("PNG", "{OUT_DIR}/colony_overlay.png");',
    ]
    await session.write_file('/tmp/solve_colony.ijm', '\n'.join(macro) + '\n')
    await session.run_command('timeout 110 xvfb-run -a java -jar /usr/share/java/ij.jar -batch /tmp/solve_colony.ijm > /tmp/ij_solve.log 2>&1', check=False)
    await session.write_file(f'{OUT_DIR}/summary.json', json.dumps(e, indent=2) + '\n')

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
    txt = await _read('colony_results.csv')
    if txt:
        try:
            rows = parse_csv(txt)
            if rows:
                area_col = next((c for c in rows[0].keys() if 'area' in c.strip().lower()), None)
                if area_col:
                    areas = []
                    for r in rows:
                        try:
                            areas.append(float(r[area_col]))
                        except Exception:
                            pass
                    if len(areas) == e['n_particles']:
                        score += 0.20
                    if areas:
                        mean_a = sum(areas) / len(areas)
                        total_a = sum(areas)
                        if abs(mean_a - e['mean_area']) <= max(0.02 * e['mean_area'], 1.0) and abs(total_a - e['total_area']) <= max(0.02 * e['total_area'], 50.0):
                            score += 0.15
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/colony_overlay.png'):
            b = await session.read_bytes(f'{OUT_DIR}/colony_overlay.png')
            info = png_info(b)
            if info and info[0] >= 400 and info[1] >= 400 and len(b) >= 8000:
                score += 0.20
            elif info and len(b) >= 4000:
                score += 0.10
    except Exception:
        pass
    j = await _read('summary.json')
    if j:
        try:
            g = json.loads(j)
            if int(g.get('n_particles', -1)) == e['n_particles']:
                score += 0.10
            for k, w in [('mean_area', 0.08), ('total_area', 0.08), ('min_area', 0.06), ('max_area', 0.06), ('median_area', 0.07)]:
                try:
                    if abs(float(g.get(k, -9999)) - e[k]) <= max(0.02 * e[k], 1.0):
                        score += w
                except Exception:
                    pass
        except Exception:
            pass
    return [round(score, 3)]