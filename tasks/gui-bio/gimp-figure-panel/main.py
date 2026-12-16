"""GUI-centered task: compose a labeled multi-panel figure in GIMP (XCF + PNG)."""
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
IMAGE = 'localhost:5000/lifesci-gui:1.1'

DESCRIPTION = (
    "你是一名科研制图编辑，主要使用 **GIMP 图形界面** 把 3 张实验子图拼成标准多面板图（可用脚本辅助写布局清单）。\n"
    "输入：/home/cua/data/panel_A.png（细胞核荧光示意）、panel_B.png（Western blot 示意）、panel_C.png（结构/通路示意），每张 480x480。\n\n"
    "请在 GIMP 中创建 1200x1200 白色画布并完成 2x2 网格排版：\n"
    "- 左上：panel_A.png，位置 (40,40)，缩放为 520x520，并在左上角标注字母 A；\n"
    "- 右上：panel_B.png，位置 (640,40)，缩放为 520x520，并在该面板左上角标注字母 B；\n"
    "- 左下：panel_C.png，位置 (40,640)，缩放为 520x520，并在该面板左上角标注字母 C；\n"
    "- 右下：添加说明文字（例如 Figure 1 及三行图注，说明 A/B/C 内容）。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- figure_panel.xcf：GIMP 工程文件（1200x1200，包含各子图图层与文字标注）；\n"
    "- figure_panel.png：导出的 1200x1200 PNG 成品图（含 3 张子图和 A/B/C 标签）；\n"
    "- panel_report.json：{\"canvas_width\": 1200, \"canvas_height\": 1200, \"panels\": [{\"label\": \"A\", \"source\": \"panel_A.png\", \"x\": 40, \"y\": 40, \"width\": 520, \"height\": 520}, ...]}，列出 3 个面板的布局。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='gimp-figure-panel', description=DESCRIPTION,
                    metadata={'software': 'GIMP', 'workflow': 'D6,T8', 'domain': 'bioinformatics-gui'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    for n in ('panel_A.png', 'panel_B.png', 'panel_C.png'):
        await session.write_bytes(f'{IN_DIR}/{n}', (ASSETS / n).read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    await session.write_file(f'{OUT_DIR}/panel_report.json', json.dumps(e, indent=2) + '\n')
    scm = [
        '(let* ((img (car (gimp-image-new %d %d RGB)))' % (e['canvas_width'], e['canvas_height']),
        '       (bg (car (gimp-layer-new img %d %d RGBA-IMAGE "Background" 100 NORMAL-MODE))))' % (e['canvas_width'], e['canvas_height']),
        '  (gimp-image-insert-layer img bg 0 -1)',
        '  (gimp-context-set-background (list 255 255 255))',
        '  (gimp-drawable-fill bg BACKGROUND-FILL)',
        '  (gimp-context-set-foreground (list 25 25 25))',
    ]
    for p in e['panels']:
        scm += [
            '  (let* ((ly (car (gimp-file-load-layer RUN-NONINTERACTIVE img "%s/%s"))))' % (IN_DIR, p['source']),
            '    (gimp-image-insert-layer img ly 0 -1)',
            '    (gimp-layer-scale ly %d %d TRUE)' % (p['width'], p['height']),
            '    (gimp-layer-set-offsets ly %d %d))' % (p['x'], p['y']),
            '  (gimp-text-fontname img -1 %d %d "%s" 0 TRUE 52 PIXELS "Sans Bold")' % (p['x'] + 16, p['y'] + 12, p['label']),
        ]
    scm += [
        '  (gimp-text-fontname img -1 670 690 "Figure 1. Multi-panel summary" 0 TRUE 34 PIXELS "Sans Bold")',
        '  (gimp-text-fontname img -1 670 760 "A: nuclei fluorescence" 0 TRUE 26 PIXELS "Sans")',
        '  (gimp-text-fontname img -1 670 810 "B: western blot bands" 0 TRUE 26 PIXELS "Sans")',
        '  (gimp-text-fontname img -1 670 860 "C: structure schematic" 0 TRUE 26 PIXELS "Sans")',
        '  (let* ((flat (car (gimp-image-flatten img))))',
        '    (gimp-xcf-save RUN-NONINTERACTIVE img flat "%s/figure_panel.xcf" "%s/figure_panel.xcf")' % (OUT_DIR, OUT_DIR),
        '    (file-png-save-defaults RUN-NONINTERACTIVE img flat "%s/figure_panel.png" "%s/figure_panel.png"))' % (OUT_DIR, OUT_DIR),
        '  (gimp-image-delete img))',
    ]
    await session.write_file('/tmp/build_panel.scm', '\n'.join(scm) + '\n')
    await session.run_command('timeout 150 gimp -i -b "$(cat /tmp/build_panel.scm)" -b "(gimp-quit 0)" > /tmp/gimp_solve.log 2>&1', check=False)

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
    j = await _read('panel_report.json')
    if j:
        try:
            g = json.loads(j)
            if int(g.get('canvas_width', -1)) == 1200 and int(g.get('canvas_height', -1)) == 1200:
                score += 0.08
            gp = {str(p.get('label', '')).strip().upper(): p for p in g.get('panels', [])}
            ok = 0
            for ep in e['panels']:
                p = gp.get(ep['label'])
                if not p: continue
                if str(p.get('source', '')).strip() == ep['source'] and all(abs(float(p.get(k, -999)) - ep[k]) <= 2 for k in ('x', 'y', 'width', 'height')):
                    ok += 1
            score += 0.22 * ok / len(e['panels'])
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/figure_panel.png'):
            b = await session.read_bytes(f'{OUT_DIR}/figure_panel.png')
            info = png_info(b)
            if info == (1200, 1200):
                score += 0.20
            if len(b) >= 15000:
                score += 0.10
    except Exception:
        pass
    try:
        if await session.file_exists(f'{OUT_DIR}/figure_panel.xcf'):
            b = await session.read_bytes(f'{OUT_DIR}/figure_panel.xcf')
            if b[:8] == b'gimp xcf':
                score += 0.15
                nul = b.find(b'\x00')
                if nul > 0 and len(b) >= nul + 9:
                    w, h = struct.unpack('>II', b[nul + 1:nul + 9])
                    if (w, h) == (1200, 1200):
                        score += 0.15
                if len(b) >= 60000:
                    score += 0.10
    except Exception:
        pass
    return [round(score, 3)]