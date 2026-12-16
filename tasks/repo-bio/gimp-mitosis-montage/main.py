"""Repo-grounded task: scikit-image human_mitosis pipeline + GIMP annotated montage."""
from __future__ import annotations
import json, struct, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.gui_viz_lib import png_info  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.3'

DESCRIPTION = (
    "你是一名生物图像分析研究员，使用 Python（镜像预装 scikit-image 0.26.0）复现 scikit-image 仓库示例 plot_human_mitosis.py 的有丝分裂指数流程，并用 **GIMP 图形界面** 制作带标注的多面板图。\n"
    "输入：/home/cua/data/human_mitosis.png（512x512 8-bit 灰度图，来自 scikit-image 示例数据 human_mitosis）。\n\n"
    "分析步骤（必须与 scikit-image 示例流程一致）：\n"
    "1. thresholds = threshold_multiotsu(image, classes=3)；cells = image > thresholds[0]；dividing = image > thresholds[1]；用 measure.label 得到连通域数 naive_cells、naive_dividing，计算 naive_mi = naive_dividing/naive_cells。\n"
    "2. 取固定阈值 125：dividing2 = image > 125；smoother = rank.mean(img_as_ubyte(dividing2), disk(4))；binary = smoother > 20；cleaned_dividing = measure.label(binary).max()。\n"
    "3. 对 cells 做距离变换 + peak_local_max(min_distance=7, exclude_border=False) 作 marker，再用 watershed 分割，得到 segmented_cells（最大值）。mitotic_index_final = cleaned_dividing/segmented_cells。\n"
    "4. 写出 /home/cua/out/mitosis_metrics.json：{\"thresholds\":[t0,t1], \"naive_dividing\": int, \"naive_cells\": int, \"naive_mi\": float, \"cleaned_dividing\": int, \"segmented_cells\": int, \"mitotic_index_final\": float}（小数保留 4 位）。\n"
    "5. 用 Python 生成三张 520x520 子图：panel_A.png（原图 RGB 缩放）、panel_B.png（阈值分割/有丝分裂区域高亮）、panel_C.png（watershed 彩色分割结果）；保存到 /home/cua/out/。\n"
    "6. 在 GIMP 中创建 1200x1200 白色画布，按 2x2 排版：A 左上 (40,40)、B 右上 (640,40)、C 左下 (40,640)，各缩放 520x520，并在各子图左上角标注 A/B/C，右下角添加图注文字；保存 /home/cua/out/figure_panel.xcf 并导出 /home/cua/out/figure_panel.png。\n"
    "7. 写出 /home/cua/out/panel_report.json：{\"canvas_width\":1200,\"canvas_height\":1200,\"panels\":[{\"label\":\"A\",\"source\":\"panel_A.png\",\"x\":40,\"y\":40,\"width\":520,\"height\":520}, ...]}。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='gimp-mitosis-montage', description=DESCRIPTION,
                    metadata={'software': 'scikit-image + GIMP', 'workflow': 'D6,T8', 'domain': 'repo-bio', 'source_repo': 'scikit-image/scikit-image'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_bytes(f'{IN_DIR}/human_mitosis.png', (ASSETS / 'human_mitosis.png').read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json, numpy as np',
        'from PIL import Image',
        'from scipy import ndimage as ndi',
        'import skimage as ski',
        f'IN="{IN_DIR}"; OUT="{OUT_DIR}"',
        'image = np.array(Image.open(IN+"/human_mitosis.png"))',
        'thresholds = ski.filters.threshold_multiotsu(image, classes=3)',
        'cells = image > thresholds[0]; dividing = image > thresholds[1]',
        'labeled_cells = ski.measure.label(cells); labeled_dividing = ski.measure.label(dividing)',
        'dividing2 = image > 125',
        'smoother = ski.filters.rank.mean(ski.util.img_as_ubyte(dividing2), ski.morphology.disk(4))',
        'binary = smoother > 20; cleaned = ski.measure.label(binary)',
        'distance = ndi.distance_transform_edt(cells)',
        'coords = ski.feature.peak_local_max(distance, min_distance=7, exclude_border=False)',
        'mask = np.zeros(distance.shape, dtype=bool); mask[tuple(coords.T)] = True',
        'markers = ski.measure.label(mask)',
        'seg = ski.segmentation.watershed(-distance, markers, mask=cells)',
        'metrics = {"thresholds": [round(float(thresholds[0]),4), round(float(thresholds[1]),4)], "naive_dividing": int(labeled_dividing.max()), "naive_cells": int(labeled_cells.max()), "naive_mi": round(float(labeled_dividing.max()/labeled_cells.max()),4), "cleaned_dividing": int(cleaned.max()), "segmented_cells": int(seg.max()), "mitotic_index_final": round(float(cleaned.max()/seg.max()),4)}',
        'json.dump(metrics, open(OUT+"/mitosis_metrics.json","w"), indent=2)',
        'def save_panel(arr, name):',
        '    im = Image.fromarray(arr).convert("RGB").resize((520,520), Image.LANCZOS)',
        '    im.save(OUT+"/"+name)',
        'save_panel(image, "panel_A.png")',
        'rgb = np.stack([image,image,image], axis=-1).astype(np.uint8)',
        'rgb[dividing] = [220, 40, 40]',
        'rgb[cells & (~dividing)] = [40, 90, 170]',
        'save_panel(rgb, "panel_B.png")',
        'colored = ski.color.label2rgb(seg, image=image, bg_label=0, alpha=0.35)',
        'colored = (np.clip(colored,0,1)*255).astype(np.uint8)',
        'save_panel(colored, "panel_C.png")',
    ]
    await session.write_file('/tmp/solve_mitosis.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_mitosis.py > /tmp/mitosis_solve.log 2>&1', check=False)
    layout = e['layout']
    await session.write_file(f'{OUT_DIR}/panel_report.json', json.dumps(layout, indent=2) + '\n')
    scm = [
        '(let* ((img (car (gimp-image-new 1200 1200 RGB)))',
        '       (bg (car (gimp-layer-new img 1200 1200 RGBA-IMAGE "Background" 100 NORMAL-MODE))))',
        '  (gimp-image-insert-layer img bg 0 -1)',
        '  (gimp-context-set-background (list 255 255 255))',
        '  (gimp-drawable-fill bg BACKGROUND-FILL)',
        '  (gimp-context-set-foreground (list 25 25 25))',
    ]
    for pnl in layout['panels']:
        scm += [
            '  (let* ((ly (car (gimp-file-load-layer RUN-NONINTERACTIVE img "%s/%s"))))' % (OUT_DIR, pnl['source']),
            '    (gimp-image-insert-layer img ly 0 -1)',
            '    (gimp-layer-scale ly %d %d TRUE)' % (pnl['width'], pnl['height']),
            '    (gimp-layer-set-offsets ly %d %d))' % (pnl['x'], pnl['y']),
            '  (gimp-text-fontname img -1 %d %d "%s" 0 TRUE 52 PIXELS "Sans Bold")' % (pnl['x'] + 16, pnl['y'] + 12, pnl['label']),
        ]
    scm += [
        '  (gimp-text-fontname img -1 670 700 "Figure: human mitosis review" 0 TRUE 30 PIXELS "Sans Bold")',
        '  (gimp-text-fontname img -1 670 760 "A: raw nuclei image" 0 TRUE 24 PIXELS "Sans")',
        '  (gimp-text-fontname img -1 670 805 "B: threshold classes" 0 TRUE 24 PIXELS "Sans")',
        '  (gimp-text-fontname img -1 670 850 "C: watershed segmentation" 0 TRUE 24 PIXELS "Sans")',
        '  (let* ((flat (car (gimp-image-flatten img))))',
        '    (gimp-xcf-save RUN-NONINTERACTIVE img flat "%s/figure_panel.xcf" "%s/figure_panel.xcf")' % (OUT_DIR, OUT_DIR),
        '    (file-png-save-defaults RUN-NONINTERACTIVE img flat "%s/figure_panel.png" "%s/figure_panel.png"))' % (OUT_DIR, OUT_DIR),
        '  (gimp-image-delete img))',
    ]
    await session.write_file('/tmp/build_mitosis_panel.scm', '\n'.join(scm) + '\n')
    await session.run_command('timeout 150 gimp -i -b "$(cat /tmp/build_mitosis_panel.scm)" -b "(gimp-quit 0)" > /tmp/gimp_mitosis.log 2>&1', check=False)

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); m = e['metrics']; layout = e['layout']; score = 0.0
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    j = await _read('mitosis_metrics.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k, v in m.items():
                total += 1; gv = g.get(k)
                if gv is None: continue
                ok = False
                try:
                    if isinstance(v, list): ok = len(gv) == len(v) and all(abs(float(a) - float(b)) <= 0.5 for a, b in zip(gv, v))
                    elif isinstance(v, int): ok = int(gv) == v
                    elif isinstance(v, float): ok = abs(float(gv) - v) <= max(0.02 * abs(v), 0.002)
                except Exception:
                    pass
                if ok: passed += 1
            score += 0.35 * passed / total if total else 0.0
        except Exception:
            pass
    j = await _read('panel_report.json')
    if j:
        try:
            g = json.loads(j)
            if int(g.get('canvas_width', -1)) == 1200 and int(g.get('canvas_height', -1)) == 1200:
                score += 0.05
            gp = {str(p.get('label', '')).strip().upper(): p for p in g.get('panels', [])}
            ok = 0
            for ep in layout['panels']:
                p = gp.get(ep['label'])
                if p and str(p.get('source', '')).strip() == ep['source'] and all(abs(float(p.get(k, -999)) - ep[k]) <= 2 for k in ('x', 'y', 'width', 'height')):
                    ok += 1
            score += 0.10 * ok / len(layout['panels'])
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/figure_panel.png'):
            b = await session.read_bytes(f'{OUT_DIR}/figure_panel.png')
            info = png_info(b)
            if info == (1200, 1200):
                score += 0.12
            if len(b) >= 30000:
                score += 0.08
    except Exception:
        pass
    try:
        if await session.file_exists(f'{OUT_DIR}/figure_panel.xcf'):
            b = await session.read_bytes(f'{OUT_DIR}/figure_panel.xcf')
            if b[:8] == b'gimp xcf':
                score += 0.10
                nul = b.find(b'\x00')
                if nul > 0 and len(b) >= nul + 9:
                    w, h = struct.unpack('>II', b[nul + 1:nul + 9])
                    if (w, h) == (1200, 1200):
                        score += 0.10
                if len(b) >= 80000:
                    score += 0.10
    except Exception:
        pass
    return [round(score, 3)]