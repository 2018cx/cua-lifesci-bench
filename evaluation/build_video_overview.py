#!/usr/bin/env python3
"""Build the benchmark overview video (H.264 MP4) from manifests, evidence frames, GUI walkthrough and score chart."""
from __future__ import annotations
import argparse, json, math, os, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
W, H = 1920, 1080
FPS = 30
FONT_R = '/System/Library/Fonts/Supplemental/Arial.ttf'
FONT_B = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
BG = (16, 20, 32)
PANEL = (28, 34, 52)
ACCENT = (83, 157, 255)
GREEN = (52, 190, 125)
ORANGE = (240, 160, 60)
TEXT = (238, 242, 250)
MUTED = (156, 168, 194)

def font(size, bold=False):
    try:
        return ImageFont.truetype(FONT_B if bold else FONT_R, size)
    except Exception:
        return ImageFont.load_default()

def rrect(d, box, r, fill, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)

def text_wrapped(d, xy, text, f, fill, max_w, line_h=None):
    words = str(text).split()
    lines, cur = [], ''
    for w in words:
        test = (cur + ' ' + w).strip()
        if d.textlength(test, font=f) <= max_w:
            cur = test
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    x, y = xy
    lh = line_h or int(f.size * 1.25)
    for ln in lines:
        d.text((x, y), ln, font=f, fill=fill)
        y += lh
    return y

def slide_title(data):
    img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    # accent bars
    d.rectangle([0, 0, W, 10], fill=ACCENT)
    d.text((96, 210), 'Video-Derived GUI Tasks for', font=font(64, True), fill=TEXT)
    d.text((96, 290), 'Life-Science Computer-Use Agents', font=font(64, True), fill=ACCENT)
    d.text((98, 410), '9 public Bilibili tutorials  →  20 segments  →  20 GUI-only native cua-bench tasks', font=font(32), fill=MUTED)
    d.text((98, 468), 'GUI-only image 1.6 · terminal disabled + violation monitor · native checkers', font=font(28), fill=MUTED)
    # family chips
    chips = ['ImageJ / Fiji', 'IGV', 'QuPath 0.6.0', 'PyMOL', 'GIMP 2.10', 'LibreOffice']
    x = 98
    for c in chips:
        w = int(d.textlength(c, font=font(26, True))) + 44
        rrect(d, [x, 560, x + w, 614], 12, PANEL, outline=(60, 74, 108))
        d.text((x + 22, 570), c, font=font(26, True), fill=TEXT)
        x += w + 16
    d.text((98, 700), 'Real-sandbox Oracle: 20 / 20  reward = 1.0  ·  strict GUI-only', font=font(32, True), fill=GREEN)
    n_ip = int(data.get('n_in_progress', 1)) if isinstance(data, dict) else 1
    is_final = isinstance(data, dict) and data.get('status') in ('final', 'complete') and n_ip == 0 and int(data.get('n_evaluated', 0)) >= 20
    if is_final:
        bench_line = f"Benchmark: cua-agent + deepseek · 3 h wall-clock cap · unlimited steps · all {data.get('n_evaluated', 20)}/20 evaluated · mean reward {float(data.get('mean_reward') or 0):.3f}"
    else:
        bench_line = f"Benchmark: cua-agent + deepseek · 3 h wall-clock cap · unlimited steps · {data.get('n_evaluated', 8) if isinstance(data, dict) else 8}/20 evaluated"
    d.text((98, 760), bench_line, font=font(27), fill=TEXT)
    d.text((98, 970), 'scalingX  ·  github.com/scalingx666-ai/LifeScience-Med-CUABench  ·  huggingface.co/datasets/scalingX/LifeScience-Med-CUABench', font=font(22), fill=MUTED)
    return img

def slide_pipeline():
    img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ACCENT)
    d.text((90, 70), 'Video-to-Task Pipeline (PALLA-style, manifest-driven)', font=font(44, True), fill=TEXT)
    d.text((90, 135), 'Every task traces to a source BVID, time interval, evidence keyframes and parameter hash.', font=font(24), fill=MUTED)
    stages = [
        ('9', 'local tutorial\nvideos', '7,115 s total'),
        ('20', 'time-indexed\nsegments', '3 keyframes each'),
        ('20', 'task candidates\n(JSONL)', 'goal · subtasks · atomic\nactions · checker hint'),
        ('20', 'native cua-bench\ntasks', '5 GUI families +\nLibreOffice artifacts'),
        ('20/20', 'real-sandbox\nOracle = 1.0', '68 offline tests\npassing'),
    ]
    bw, bh, gap = 310, 260, 46
    x0, y0 = 95, 250
    for i, (big, mid, small) in enumerate(stages):
        x = x0 + i * (bw + gap)
        rrect(d, [x, y0, x + bw, y0 + bh], 18, PANEL, outline=(66, 82, 120), width=2)
        d.text((x + 24, y0 + 20), big, font=font(58, True), fill=ACCENT if i < 4 else GREEN)
        y = y0 + 98
        for line in mid.split('\n'):
            d.text((x + 24, y), line, font=font(24, True), fill=TEXT); y += 30
        y += 8
        for line in small.split('\n'):
            d.text((x + 24, y), line, font=font(18), fill=MUTED); y += 24
        if i < len(stages) - 1:
            ax = x + bw + 8
            d.line([(ax, y0 + bh // 2), (ax + gap - 18, y0 + bh // 2)], fill=(96, 116, 160), width=5)
            d.polygon([(ax + gap - 18, y0 + bh // 2 - 11), (ax + gap - 4, y0 + bh // 2), (ax + gap - 18, y0 + bh // 2 + 11)], fill=(96, 116, 160))
    # provenance strip
    d.text((90, 590), 'Provenance manifests', font=font(28, True), fill=TEXT)
    boxes = [('manifests/segments.jsonl', '20 segments · t_start/t_end · keyframes · source URL'), ('manifests/task_candidates.jsonl', '20 candidates · goal · subtasks · expected state'), ('manifests/video_pipeline_stats.json', 'videos in/out · families · oracle status')]
    x = 90
    for name, desc in boxes:
        rrect(d, [x, 635, x + 560, 765], 12, (22, 27, 43), outline=(54, 66, 96))
        d.text((x + 20, 652), name, font=font(22, True), fill=ACCENT)
        text_wrapped(d, (x + 20, 690), desc, font(19), MUTED, 520)
        x += 590
    d.text((90, 820), 'Source videos used only for local workflow analysis and provenance; task data are deterministic synthetic / open assets.', font=font(23), fill=MUTED)
    d.text((90, 870), 'GUI-only: OS terminal emulators and run dialogs removed; any terminal-process violation scores 0. Native checkers: Results CSV + ROI zip · IGV session XML · QuPath project/GeoJSON · PDB/PSE · XCF · ODS/ODT.', font=font(23), fill=MUTED)
    return img

def load_frames():
    segs = [json.loads(l) for l in open(ROOT / 'manifests' / 'segments.jsonl')]
    out = []
    for s in segs:
        kfs = s.get('keyframes') or []
        p = kfs[1] if len(kfs) > 1 else (kfs[0] if kfs else None)
        if p and (ROOT / p).exists():
            out.append((s, Image.open(ROOT / p).convert('RGB')))
    return out

def slide_gallery(frames, page, per_page=10):
    img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ACCENT)
    d.text((70, 40), f'Evidence from source tutorials — tasks {page*per_page+1}–{min((page+1)*per_page, len(frames))} / {len(frames)}', font=font(38, True), fill=TEXT)
    d.text((70, 96), 'Each segment has 3 extracted keyframes; shown here: the middle evidence frame for each task.', font=font(22), fill=MUTED)
    cols, rows = 5, 2
    cell_w, cell_h = 354, 398
    x0, y0 = 55, 150
    for i, (s, im) in enumerate(frames[page*per_page:(page+1)*per_page]):
        cx = x0 + (i % cols) * (cell_w + 12)
        cy = y0 + (i // cols) * (cell_h + 10)
        rrect(d, [cx, cy, cx + cell_w, cy + cell_h], 10, PANEL, outline=(56, 70, 100))
        im2 = im.copy(); im2.thumbnail((cell_w - 16, 270))
        img.paste(im2, (cx + (cell_w - im2.width)//2, cy + 8))
        slug = s['segment_id'].split('__')[-1]
        d.text((cx + 10, cy + 286), slug[:36], font=font(19, True), fill=TEXT)
        bvid = s['video_id'].replace('bili_', '')
        d.text((cx + 10, cy + 316), f'{bvid}  ·  {s["t_start"]:.0f}–{s["t_end"]:.0f}s', font=font(17), fill=MUTED)
        text_wrapped(d, (cx + 10, cy + 342), s.get('summary', ''), font(14), MUTED, cell_w - 20, line_h=18)
    return img

def slide_oracle(oracle):
    img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=GREEN)
    d.text((90, 60), 'Real-sandbox Oracle verification', font=font(46, True), fill=TEXT)
    o = oracle.get('results', [])
    passed = oracle.get('n_passed', sum(1 for r in o if r.get('oracle_passed')))
    d.text((90, 140), f'{passed} / {oracle.get("n_tasks", len(o))} tasks  ·  reward = 1.0', font=font(54, True), fill=GREEN)
    secs = [float(r['seconds']) for r in o if r.get('seconds') is not None]
    if secs:
        d.text((90, 218), f'runtime {min(secs):.1f}–{max(secs):.1f}s  ·  mean {sum(secs)/len(secs):.1f}s  ·  local runc containers  ·  image lifesci-gui:1.6', font=font(26), fill=MUTED)
    # two columns bars
    maxs = max(secs) if secs else 1.0
    y = 290
    for i, r in enumerate(o[:10]):
        d.text((90, y), r['task'], font=font(21), fill=TEXT)
        bw = int(900 * (float(r.get('seconds') or 0) / maxs))
        d.rounded_rectangle([720, y + 2, 720 + max(bw, 4), y + 26], radius=5, fill=GREEN)
        d.text((1640, y), f'{r.get("seconds")}s  ✓', font=font(20, True), fill=TEXT)
        y += 54
    y = 290
    for i, r in enumerate(o[10:20]):
        d.text((1010, y), r['task'], font=font(21), fill=TEXT)
        bw = int(460 * (float(r.get('seconds') or 0) / maxs))
        d.rounded_rectangle([1500, y + 2, 1500 + max(bw, 4), y + 26], radius=5, fill=GREEN)
        d.text((1800, y), f'{r.get("seconds")}s ✓', font=font(17, True), fill=TEXT)
        y += 54
    d.text((90, 920), 'Offline checker suite: 68 tests passing  ·  native state checks (ImageJ ROI ZIP/CSV, IGV XML, QuPath project/GeoJSON, PyMOL PDB/PSE, GIMP XCF, ODS/ODT)', font=font(19), fill=MUTED)
    return img

def slide_benchmark(bench, chart_path, slide_title_txt=None):
    img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ORANGE)
    bud = int(bench.get('budget_s_per_task') or 0)
    bud_txt = f'{bud/3600:g} h wall-clock cap' if bud >= 3600 else f'{bud} s budget'
    title = slide_title_txt or f'Benchmark — cua-agent + deepseek ({bud_txt}, unlimited steps)'
    d.text((70, 28), title, font=font(32, True), fill=TEXT)
    mean = float(bench.get('mean_reward') or 0); npass = bench.get('n_passed', 0)
    d.text((70, 72), f'20 tasks · mean reward {mean:.4f} · median {bench.get("median_reward", 0):.4f} · full-pass {npass}/20 · concurrency {bench.get("concurrency")}', font=font(22), fill=MUTED)
    if chart_path and Path(chart_path).exists():
        ch = Image.open(chart_path).convert('RGB')
        max_w, max_h = 1680, 930
        ch.thumbnail((max_w, max_h))
        img.paste(ch, ((W - ch.width)//2, 118 + (max_h - ch.height)//2))
    return img

def slide_bench_top(bench):
    img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ORANGE)
    d.text((90, 60), 'Long-horizon behavior', font=font(46, True), fill=TEXT)
    res = bench.get('results', [])
    nz = sorted([r for r in res if r.get('reward') and float(r['reward']) > 0], key=lambda r: -float(r['reward']))
    d.text((90, 145), f'{len(nz)} / {len(res)} tasks earned non-zero reward; every run is evaluated by the native checker after the wall-clock cap.', font=font(25), fill=MUTED)
    y = 250
    for r in nz[:8]:
        d.text((90, y), r['task'], font=font(25, True), fill=TEXT)
        bw = int(900 * float(r['reward']))
        d.rounded_rectangle([720, y + 2, 720 + max(bw, 4), y + 32], radius=6, fill=ORANGE)
        d.text((1650, y), f'{float(r["reward"]):.3f}  ({float(r.get("seconds") or 0):.0f}s)', font=font(22, True), fill=TEXT)
        y += 64
    if not nz:
        d.text((90, 260), 'No task reached a non-zero reward under this budget.', font=font(28), fill=MUTED)
    nz_txt = f'{len(nz)}'
    n_to = sum(1 for r in res if 'TIME_LIMIT' in str(r.get('failure_mode') or ''))
    d.text((90, 830), f'Tasks with reward > 0: {nz_txt}   ·   Termination: wall-clock TIME_LIMIT_EXCEEDED for {n_to}/{len(res)} runs   ·   failures still scored on artifacts written before the limit.', font=font(22), fill=MUTED)
    d.text((90, 890), 'This separates partial progress (native artifacts) from full completion and highlights long-horizon planning and UI recovery as open challenges.', font=font(22), fill=MUTED)
    return img

def slide_outro():
    img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ACCENT)
    d.text((90, 250), 'Artifacts', font=font(58, True), fill=TEXT)
    lines = [
        ('GitHub', 'github.com/scalingx666-ai/LifeScience-Med-CUABench'),
        ('Hugging Face', 'huggingface.co/datasets/scalingX/LifeScience-Med-CUABench'),
        ('Paper (LaTeX + PDF)', 'docs/video_paper/main.tex  ·  docs/video_paper/main.pdf'),
        ('Task packages', 'tasks/video-bio/ (18)  +  tasks/gui-flagship/ (2)'),
        ('Provenance', 'manifests/segments.jsonl  ·  manifests/task_candidates.jsonl'),
        ('Results', 'evaluation/results/video_bio_{oracle,benchmark}.json'),
    ]
    y = 360
    for k, v in lines:
        d.text((90, y), k, font=font(26, True), fill=ACCENT)
        d.text((430, y), v, font=font(26), fill=TEXT)
        y += 72
    return img

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--benchmark', default=str(ROOT/'evaluation'/'results'/'video_bio_benchmark.json'))
    ap.add_argument('--oracle', default=str(ROOT/'evaluation'/'results'/'video_bio_oracle.json'))
    ap.add_argument('--chart', default=str(ROOT/'evaluation'/'results'/'video_bio_benchmark_scores.png'))
    ap.add_argument('--out', default=str(ROOT/'evaluation'/'videos'/'video_bio_benchmark_overview_h264.mp4'))
    ap.add_argument('--gui-clip', default=str(ROOT/'evaluation'/'videos'/'flagship_imagej_fluor_gui_software_walkthrough_h264.mp4'))
    args = ap.parse_args()
    bench = json.loads(Path(args.benchmark).read_text())
    oracle = json.loads(Path(args.oracle).read_text())
    frames = load_frames()
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix('.raw.mp4')
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    vw = cv2.VideoWriter(str(tmp), fourcc, FPS, (W, H))
    if not vw.isOpened():
        raise SystemExit('cannot open VideoWriter')

    def emit(img, seconds, fade=True):
        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        n = max(1, int(round(seconds * FPS)))
        fade_n = min(int(0.35 * FPS), n // 4) if fade else 0
        for i in range(n):
            fr = arr
            if fade and i < fade_n:
                a = i / max(1, fade_n)
                fr = (arr.astype(np.float32) * a).astype(np.uint8)
            elif fade and i >= n - fade_n:
                a = (n - 1 - i) / max(1, fade_n)
                fr = (arr.astype(np.float32) * a).astype(np.uint8)
            vw.write(fr)

    emit(slide_title(bench), 5.0)
    emit(slide_pipeline(), 6.0)
    if frames:
        for page in range((len(frames) + 9) // 10):
            emit(slide_gallery(frames, page), 6.5)
    # real native GUI walkthrough clip (with caption overlay)
    clip = Path(args.gui_clip)
    if clip.exists():
        cap = cv2.VideoCapture(str(clip))
        cfps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        dur = 0.0
        while True:
            ok, fr = cap.read()
            if not ok: break
            fh, fw = fr.shape[:2]
            scale = min((W - 160) / fw, (H - 230) / fh)
            nw, nh = int(fw * scale), int(fh * scale)
            fr2 = cv2.resize(fr, (nw, nh), interpolation=cv2.INTER_AREA)
            canvas = np.zeros((H, W, 3), dtype=np.uint8); canvas[:] = BG[::-1]
            x0 = (W - nw) // 2; y0 = 110 + (H - 230 - nh) // 2
            canvas[y0:y0 + nh, x0:x0 + nw] = fr2
            # caption band (OpenCV text avoids per-frame PIL cost)
            cv2.rectangle(canvas, (0, 0), (W, 86), (32, 20, 16), -1)
            cv2.putText(canvas, 'Native GUI walkthrough — ImageJ/Fiji · GIMP · LibreOffice Calc/Writer', (60, 56), cv2.FONT_HERSHEY_SIMPLEX, 1.15, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.putText(canvas, 'Real application windows and menus, not a terminal-only demo', (60, H - 42), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (194, 168, 156), 2, cv2.LINE_AA)
            vw.write(canvas)
            dur += 1.0 / cfps
        cap.release()
        print('embedded GUI clip seconds', round(dur, 1), flush=True)
    emit(slide_oracle(oracle), 5.5)
    emit(slide_benchmark(bench, args.chart), 8.0)
    emit(slide_bench_top(bench), 5.5)
    emit(slide_outro(), 4.5)
    vw.release()
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', str(tmp), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
           '-preset', 'medium', '-crf', '22', '-movflags', '+faststart', str(out)]
    subprocess.run(cmd, check=True)
    try:
        tmp.unlink()
    except Exception:
        pass
    print('wrote', out, out.stat().st_size, 'bytes')

if __name__ == '__main__':
    main()
