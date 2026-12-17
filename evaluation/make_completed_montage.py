#!/usr/bin/env python3
"""Compose a large evidence montage from real trajectory screenshots of all evaluated strict GUI-only tasks."""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path('/Users/max/codebase/rsi/cua-lifesci-bench')
RUNS = Path('/Users/max/.local/share/cua-bench/runs')
BENCH = ROOT/'evaluation'/'results'/'video_bio_benchmark.json'
OUT = ROOT/'evaluation'/'results'/'completed_gui_only_tasks_montage.png'
FONT_R='/System/Library/Fonts/Supplemental/Arial.ttf'
FONT_B='/System/Library/Fonts/Supplemental/Arial Bold.ttf'

def font(sz, bold=False):
    try: return ImageFont.truetype(FONT_B if bold else FONT_R, sz)
    except Exception: return ImageFont.load_default()

def frames_of(rid, slug):
    d = RUNS/rid/f'{slug}_v0'
    tp = d/'trajectory.json'
    if not tp.exists():
        return [], 0, None
    data = json.loads(tp.read_text())
    steps = data.get('steps') or []
    frames = []
    for i, st in enumerate(steps):
        obs = st.get('observation') or {}
        for rr in (obs.get('results') or []):
            for it in (rr.get('content') or []):
                if isinstance(it, dict) and it.get('type') == 'image':
                    p = (it.get('source') or {}).get('path')
                    if not p:
                        continue
                    ip = path = Path(p)
                    if not path.is_absolute():
                        ip = d/path
                    if not ip.exists():
                        ip = path
                    if ip.exists():
                        frames.append((i+1, ip))
    reward = data.get('final_metrics', {}).get('extra', {}).get('reward')
    return frames, len(steps), reward

def pick(frames, n_total):
    if not frames:
        return []
    def nearest(frac):
        target = int(frac*(max(1, n_total-1)))
        return min(frames, key=lambda x: abs(x[0]-target))
    a = nearest(0.42); b = nearest(0.88)
    if a[1] == b[1]:
        if len(frames) > 1:
            # choose another distinct frame near the end
            b = frames[-1] if frames[-1][1] != a[1] else frames[0]
        else:
            return [a]
    return [a, b]

def main():
    bench = json.loads(BENCH.read_text())
    results = list(bench['results'])
    results_sorted = sorted(results, key=lambda r: (-(float(r.get('reward') or 0)), r['task']))
    cols = 4
    rows = (len(results_sorted) + cols - 1) // cols
    header_h = 150
    cell_w, cell_h = 610, 380
    gap_x, gap_y = 26, 22
    margin = 56
    canvas_w = margin*2 + cols*cell_w + (cols-1)*gap_x
    canvas_h = header_h + rows*cell_h + (rows-1)*gap_y + 80
    img = Image.new('RGB', (canvas_w, canvas_h), (246, 248, 252))
    d = ImageDraw.Draw(img)
    d.rectangle([0,0,canvas_w,8], fill=(224,93,112))
    n_eval = bench.get('n_evaluated', len(results))
    mean_r = float(bench.get('mean_reward') or 0)
    n_nz = bench.get('n_nonzero', sum(1 for r in results if float(r.get('reward') or 0) > 0))
    d.text((margin, 30), 'LifeScience-Med CUABench 1.0 — Strict GUI-Only Evaluated Tasks', font=font(38, True), fill=(22,30,48))
    subtitle = (f'Real trajectory screenshots from the released evaluation: {n_eval}/20 tasks evaluated  ·  mean reward {mean_r:.3f}  ·  '
                f'{n_nz} tasks with non-zero partial credit  ·  3-hour wall-clock cap  ·  zero terminal violations  ·  Oracle 20/20')
    d.text((margin+2, 84), subtitle, font=font(19), fill=(90,104,130))
    fw, fh = 285, 272
    for idx, r in enumerate(results_sorted):
        slug = r['task']; rid = r.get('run_id') or ''
        frames, n_steps, traj_reward = frames_of(rid, slug)
        picked = pick(frames, n_steps)
        reward = r.get('reward')
        if reward is None: reward = traj_reward
        reward = float(reward or 0.0)
        col = idx % cols; row = idx // cols
        x = margin + col*(cell_w+gap_x); y = header_h + row*(cell_h+gap_y)
        d.rounded_rectangle([x, y, x+cell_w, y+cell_h], radius=14, fill=(255,255,255), outline=(210,218,234), width=2)
        name = slug if len(slug) <= 34 else slug[:33] + '…'
        d.text((x+16, y+10), name, font=font(17, True), fill=(24,32,50))
        soft = str(r.get('software') or '')[:30]
        d.text((x+16, y+36), f'{soft}  ·  reward {reward:.3f}  ·  {n_steps} steps', font=font(12), fill=(98,110,134))
        if picked:
            for j, (step, fp) in enumerate(picked[:2]):
                try:
                    im = Image.open(fp).convert('RGB')
                except Exception:
                    continue
                im.thumbnail((fw, fh), Image.LANCZOS)
                px = x + 14 + j*(fw+12); py = y + 62
                img.paste(im, (px + (fw-im.width)//2, py + (fh-im.height)//2))
                d.rectangle([px, py, px+fw, py+fh], outline=(224,230,240), width=2)
                label = ('mid-run' if j == 0 else 'late-run') + f'  ·  step {step}'
                d.rectangle([px, py+fh-22, px+172, py+fh], fill=(24,32,50))
                d.text((px+6, py+fh-19), label, font=font(12, True), fill=(245,247,252))
        else:
            d.text((x+16, y+120), 'trajectory screenshots unavailable', font=font(14), fill=(130,140,160))
    d.text((margin, canvas_h-46), 'Every task was evaluated once under the strict GUI-only image (lifesci-gui:1.6) with a 3-hour wall-clock cap and unlimited steps; screenshots are actual trajectory frames from the selected run for each task.', font=font(15), fill=(98,110,134))
    img.save(OUT, optimize=True)
    print('wrote', OUT, img.size, OUT.stat().st_size)

if __name__ == '__main__':
    main()
