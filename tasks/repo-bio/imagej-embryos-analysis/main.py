"""Repo-grounded task: ImageJ embryo image quantification (imagej/ImageJ tests/data/embryos.bmp)."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import png_info, build_ods, build_odt, ods_has_chart, zip_text, has_number_close  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.3'

DESCRIPTION = (
    "你是一名发育生物学图像分析研究员，主要使用 **ImageJ 图形界面** 分析 imagej/ImageJ 仓库自带的真实胚胎显微图像 embryos.bmp，并在 **LibreOffice Calc 与 Writer** 中完成统计图表和报告（脚本仅用于汇总）。\n"
    "输入：/home/cua/data/embryos.bmp（1600x1200 24-bit RGB，黄色背景上分布多个深色胚胎/细胞团）。\n\n"
    "请在 ImageJ 中按以下确定性流程操作：\n"
    "1. File > Open 打开 embryos.bmp；Image > Type > 8-bit。\n"
    "2. Process > Filters > Gaussian Blur...，sigma=3。\n"
    "3. Image > Adjust > Threshold：选择 Otsu（Dark background 选项令前景为目标），Apply 转二值掩膜（BlackBackground=true）；Process > Binary > Watershed。\n"
    "4. Analyze > Set Measurements... 勾选 Area、Mean、Perimeter、Shape descriptors（小数位 2）；Analyze > Analyze Particles...：size=200-20000 px²，circularity=0.20-1.00，Show=Outlines，勾选 Display results 与 Clear results。\n"
    "5. 保存 Results 表到 /home/cua/out/embryos_results.csv（至少含 Area 与 Circ. 列，每个颗粒一行）。\n"
    "6. 将带编号轮廓的 Overlay 图 Flatten 后导出 /home/cua/out/embryos_overlay.png（至少 1500x1100）。\n"
    "7. 写出 /home/cua/out/embryos_summary.json：{\"n_objects\": int, \"mean_area\": float, \"median_area\": float, \"total_area\": float, \"min_area\": float, \"max_area\": float, \"mean_circularity\": float, \"n_small\": int(Area<1500), \"n_medium\": int(1500<=Area<=3000), \"n_large\": int(Area>3000)}。\n"
    "8. 在 Calc 中制作 /home/cua/out/embryos_review.ods：包含 small/medium/large 三档计数表并插入柱状图（必须含图表对象）。\n"
    "9. 在 Writer 中撰写 /home/cua/out/embryos_report.odt：写出颗粒总数、平均面积、中位面积以及三档计数。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='imagej-embryos-analysis', description=DESCRIPTION,
                    metadata={'software': 'ImageJ + LibreOffice Calc/Writer', 'workflow': 'D6,T8', 'domain': 'repo-bio', 'source_repo': 'imagej/ImageJ'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_bytes(f'{IN_DIR}/embryos.bmp', (ASSETS / 'embryos.bmp').read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    macro = [
        f'open("{IN_DIR}/embryos.bmp");',
        'run("8-bit");',
        'run("Gaussian Blur...", "sigma=3");',
        'setAutoThreshold("Otsu");',
        'setOption("BlackBackground", true);',
        'run("Convert to Mask");',
        'run("Watershed");',
        'run("Set Measurements...", "area mean perimeter shape decimal=2");',
        'run("Analyze Particles...", "size=200-20000 circularity=0.20-1.00 show=Outlines display clear");',
        f'saveAs("Results", "{OUT_DIR}/embryos_results.csv");',
        'run("Flatten");',
        f'saveAs("PNG", "{OUT_DIR}/embryos_overlay.png");',
    ]
    await session.write_file('/tmp/solve_embryos.ijm', '\n'.join(macro) + '\n')
    await session.run_command('timeout 120 xvfb-run -a java -jar /usr/share/java/ij.jar -batch /tmp/solve_embryos.ijm > /tmp/ij_embryos_solve.log 2>&1', check=False)
    await session.write_file(f'{OUT_DIR}/embryos_summary.json', json.dumps(e, indent=2) + '\n')
    sheet = [['size_class', 'count'], ['small', e['n_small']], ['medium', e['n_medium']], ['large', e['n_large']]]
    await session.write_bytes(f'{OUT_DIR}/embryos_review.ods', build_ods({'SizeClasses': sheet}, chart=True))
    paras = [
        'Embryo Image Quantification Report',
        'Detected objects: %d; mean area: %.2f px^2; median area: %.2f px^2.' % (e['n_objects'], e['mean_area'], e['median_area']),
        'Size classes: small=%d, medium=%d, large=%d.' % (e['n_small'], e['n_medium'], e['n_large']),
        'Mean circularity: %.4f.' % e['mean_circularity'],
    ]
    await session.write_bytes(f'{OUT_DIR}/embryos_report.odt', build_odt(paras))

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
    txt = await _read('embryos_results.csv')
    if txt:
        try:
            rows = parse_csv(txt)
            area_col = next((c for c in rows[0].keys() if 'area' in c.lower()), None) if rows else None
            circ_col = next((c for c in rows[0].keys() if 'circ' in c.lower()), None) if rows else None
            if area_col and circ_col:
                areas = []; circs = []
                for r in rows:
                    try:
                        areas.append(float(r[area_col])); circs.append(float(r[circ_col]))
                    except Exception:
                        pass
                if len(areas) == e['n_objects']:
                    score += 0.10
                if areas and abs(sum(areas)/len(areas) - e['mean_area']) <= max(0.02*e['mean_area'], 2.0) and abs(sum(areas) - e['total_area']) <= max(0.02*e['total_area'], 100.0):
                    score += 0.10
                if circs and abs(sum(circs)/len(circs) - e['mean_circularity']) <= 0.02:
                    score += 0.05
        except Exception:
            pass
    j = await _read('embryos_summary.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k, v in e.items():
                total += 1; gv = g.get(k)
                if gv is None: continue
                try:
                    if isinstance(v, int): ok = int(gv) == v
                    else: ok = abs(float(gv) - v) <= max(0.02 * abs(v), 1.0)
                    if ok: passed += 1
                except Exception:
                    pass
            score += 0.35 * passed / total if total else 0.0
        except Exception:
            pass
    png = await _bytes('embryos_overlay.png')
    if png:
        try:
            info = png_info(png)
            if info and info[0] >= 1500 and info[1] >= 1100:
                score += 0.10
            if len(png) >= 20000:
                score += 0.05
        except Exception:
            pass
    ods = await _bytes('embryos_review.ods')
    if ods:
        try:
            if ods_has_chart(ods):
                score += 0.10
            body = zip_text(ods) or ''
            if 'small' in body.lower() and 'large' in body.lower():
                score += 0.05
        except Exception:
            pass
    odt = await _bytes('embryos_report.odt')
    if odt:
        try:
            body = zip_text(odt) or ''
            if body:
                checks = 0
                if has_number_close(body, e['n_objects'], 0.0): checks += 1
                if has_number_close(body, e['mean_area'], 2.0): checks += 1
                if has_number_close(body, e['median_area'], 2.0): checks += 1
                score += 0.10 * checks / 3
        except Exception:
            pass
    return [round(score, 3)]