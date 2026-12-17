#!/usr/bin/env python3
"""Render a score chart (PNG) + optional combined CSV from evaluation/results/video_bio_benchmark.json."""
from __future__ import annotations
import csv, json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / 'evaluation' / 'results' / 'video_bio_benchmark.json'
ORACLE = ROOT / 'evaluation' / 'results' / 'video_bio_oracle.json'
PNG = ROOT / 'evaluation' / 'results' / 'video_bio_benchmark_scores.png'


def font(size, bold=False):
    candidates = [
        '/System/Library/Fonts/Supplemental/Arial Bold.ttf' if bold else '/System/Library/Fonts/Supplemental/Arial.ttf',
        '/System/Library/Fonts/Supplemental/Arial.ttf',
        '/Library/Fonts/Arial.ttf',
    ]
    for c in candidates:
        try:
            return ImageFont.truetype(c, size)
        except Exception:
            pass
    return ImageFont.load_default()


def main():
    data = json.loads(BENCH.read_text())
    results = data.get('results', [])
    oracle = {}
    if ORACLE.exists():
        try:
            oracle = {r['task']: r for r in json.loads(ORACLE.read_text()).get('results', [])}
        except Exception:
            oracle = {}
    order = list(results)
    W, H = 1800, 1260
    left, right, top, bottom = 430, 120, 155, 120
    plot_w = W - left - right
    row_h = max(30, (H - top - bottom) // max(len(order), 1))
    img = Image.new('RGB', (W, H), (248, 249, 252))
    d = ImageDraw.Draw(img)
    f_title = font(38, True); f_sub = font(21); f_label = font(20); f_small = font(17); f_val = font(19, True)
    d.text((60, 34), 'Video-derived GUI Benchmark — cua-agent + deepseek', fill=(25, 32, 48), font=f_title)
    bud = int(data.get('budget_s_per_task') or 0)
    bud_txt = f"{bud/3600:g} h wall-clock cap per task" if bud >= 3600 else f"{bud} s wall-clock budget per task"
    sub = (f"{len(results)} tasks · {bud_txt} · unlimited steps · concurrency {data.get('concurrency')} · "
           f"mean reward {data.get('mean_reward', 0):.3f} · passed {data.get('n_passed', 0)}/{data.get('n_tasks', len(results))}")
    d.text((62, 86), sub, fill=(82, 92, 112), font=f_sub)
    # plot area
    x0, x1 = left, left + plot_w
    y_top = top
    grid_color = (214, 220, 232)
    for frac in (0, 0.25, 0.5, 0.75, 1.0):
        x = x0 + int(frac * plot_w)
        d.line([(x, y_top - 8), (x, H - bottom)], fill=grid_color, width=2 if frac in (0, 1) else 1)
        d.text((x - 16, H - bottom + 12), f'{frac:.2f}', fill=(95, 105, 125), font=f_small)
    d.text((x0 + plot_w // 2 - 100, H - bottom + 46), 'Task reward (0–1)', fill=(60, 70, 90), font=f_sub)
    for i, r in enumerate(order):
        slug = r.get('task', '?')
        reward = r.get('reward')
        val = float(reward) if reward is not None else 0.0
        y = y_top + i * row_h
        bar_h = max(16, row_h - 12)
        # label
        label = slug if len(slug) <= 34 else slug[:33] + '…'
        d.text((24, y + (bar_h - 22) // 2), label, fill=(28, 36, 54), font=f_label)
        # background track
        d.rounded_rectangle([x0, y, x1, y + bar_h], radius=5, fill=(228, 233, 242))
        if reward is None:
            bar_color = (190, 196, 208)
        elif val >= 0.999:
            bar_color = (34, 150, 94)
        elif val > 0.5:
            bar_color = (58, 123, 213)
        elif val > 0:
            bar_color = (232, 152, 48)
        else:
            bar_color = (205, 76, 76)
        bw = int(max(2, val * plot_w)) if reward is not None else 4
        d.rounded_rectangle([x0, y, x0 + bw, y + bar_h], radius=5, fill=bar_color)
        txt = 'N/A' if reward is None else f'{val:.3f}'
        secs = r.get('seconds')
        if secs:
            txt += f'  ({secs:.0f}s)'
        d.text((x0 + bw + 10 if bw < plot_w - 130 else x0 + bw - 120, y + (bar_h - 20) // 2), txt,
               fill=(25, 32, 48), font=f_val)
    # footer
    foot = (f"Agent: {data.get('agent')} · Model: {data.get('model')} · Budget: {data.get('budget_s_per_task')}s/task · "
            f"Oracle: {sum(1 for r in oracle.values() if r.get('oracle_passed'))}/{len(oracle) if oracle else 20} reward=1.0")
    d.text((60, H - 46), foot, fill=(95, 105, 125), font=f_small)
    img.save(PNG)
    # combined CSV
    csv_path = ROOT / 'evaluation' / 'results' / 'video_bio_benchmark_scores.csv'
    with open(csv_path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['task', 'agent_reward', 'agent_status', 'agent_seconds', 'oracle_reward', 'oracle_run_id'])
        for r in order:
            o = oracle.get(r['task'], {})
            w.writerow([r['task'], r.get('reward'), r.get('status'), r.get('seconds'), o.get('reward'), o.get('run_id')])
    print('wrote', PNG, csv_path)


if __name__ == '__main__':
    main()
