#!/usr/bin/env python3
"""Create compact fast-forward H.264 timelapse videos from finished cua-bench trajectory runs."""
from __future__ import annotations
import argparse, json, os, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FONT_R = '/System/Library/Fonts/Supplemental/Arial.ttf'
FONT_B = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'

def font(size, bold=False):
    try:
        return ImageFont.truetype(FONT_B if bold else FONT_R, size)
    except Exception:
        return ImageFont.load_default()

def fmt_action(st):
    tcs = st.get('tool_calls') or []
    parts = []
    for tc in tcs:
        fn = tc.get('function_name', '')
        args = tc.get('arguments', {})
        if isinstance(args, dict):
            s = ', '.join(f'{k}={str(v)[:36]}' for k, v in args.items() if k != 'type')
            parts.append(f'{fn}({s})' if args else f'{fn}()')
        else:
            parts.append(f'{fn}({str(args)[:60]})')
    if parts:
        return ' ; '.join(parts)
    msg = st.get('message')
    return str(msg)[:100] if msg else ''

def extract(run_variant: Path):
    traj = run_variant / 'trajectory.json'
    data = json.loads(traj.read_text())
    steps = data.get('steps') or []
    reward = None
    try:
        reward = data.get('final_metrics', {}).get('extra', {}).get('reward')
    except Exception:
        pass
    if reward is None:
        try:
            reward = json.loads((run_variant / 'result.json').read_text()).get('reward')
        except Exception:
            pass
    frames = []
    for i, st in enumerate(steps):
        obs = st.get('observation') or {}
        for r in (obs.get('results') or []):
            for item in (r.get('content') or []):
                if isinstance(item, dict) and item.get('type') == 'image':
                    p = item.get('source', {}).get('path')
                    if p:
                        ip = run_variant / p
                        if not ip.exists():
                            ip = Path(p)
                        if ip.exists():
                            frames.append((i + 1, st, ip))
    # dedupe consecutive paths
    uniq = []
    for rec in frames:
        if not uniq or uniq[-1][2] != rec[2]:
            uniq.append(rec)
    # prefer frames carrying an action, but keep chronological even spread
    act = [x for x in uniq if (x[1].get('tool_calls') or [])]
    pool = act if len(act) >= 20 else uniq
    return data, uniq, pool, reward

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run_root', help='cua-bench run root (e.g. .../runs/c7baf045)')
    ap.add_argument('tasks', nargs='+', help='task variant dirs / slugs')
    ap.add_argument('--out-dir', default=str(ROOT / 'evaluation' / 'videos'))
    ap.add_argument('--max-frames', type=int, default=150)
    ap.add_argument('--width', type=int, default=640)
    ap.add_argument('--fps', type=int, default=15)
    ap.add_argument('--seconds-per-frame', type=float, default=0.13)
    args = ap.parse_args()
    run_root = Path(args.run_root)
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    for task_arg in args.tasks:
        rv = run_root / task_arg
        if not rv.exists():
            rv = run_root / f'{task_arg}_v0'
        if not rv.exists():
            print('missing', rv); continue
        data, uniq, pool, reward = extract(rv)
        if not pool:
            print('no frames for', rv); continue
        n = len(pool)
        if n > args.max_frames:
            idxs = sorted(set(round(i * (n - 1) / (args.max_frames - 1)) for i in range(args.max_frames)))
            picked = [pool[i] for i in idxs]
        else:
            picked = pool
        W = args.width
        # sample first image dims for height
        first = Image.open(picked[0][2]).convert('RGB')
        Hc = int(first.height * W / first.width)
        bar_h = 48
        f1 = font(11, True); f2 = font(10)
        tmp = out_dir / f'.{rv.name}.raw.mp4'
        out = out_dir / f'timelapse_{rv.name}_h264.mp4'
        writer = None
        model = (data.get('agent') or {}).get('model_name', 'cua-agent')
        total_steps = len(data.get('steps') or [])
        for j, (stepno, st, ip) in enumerate(picked):
            im = Image.open(ip).convert('RGB').resize((W, Hc), Image.LANCZOS)
            canvas = Image.new('RGB', (W, Hc + bar_h), (18, 20, 28))
            canvas.paste(im, (0, 0))
            d = ImageDraw.Draw(canvas)
            action = fmt_action(st) or '(observe)'
            line1 = f'step {stepno}/{total_steps}  |  {action}'[:115]
            line2 = f'{rv.name.replace("_v0", "")}  |  reward {reward}  |  frame {j+1}/{len(picked)} (fast-forward)'[:115]
            d.text((8, Hc + 5), line1, font=f1, fill=(240, 243, 250))
            d.text((8, Hc + 24), line2, font=f2, fill=(150, 195, 235))
            arr = np.array(canvas)[:, :, ::-1]
            if writer is None:
                writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*'mp4v'), args.fps, (W, Hc + bar_h))
            reps = max(1, int(round(args.seconds_per_frame * args.fps)))
            for _ in range(reps):
                writer.write(arr)
        writer.release()
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(tmp), '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-preset', 'slow', '-crf', '30', '-movflags', '+faststart', str(out)], check=True)
        try: tmp.unlink()
        except Exception: pass
        print('wrote', out, 'size', out.stat().st_size, 'frames', len(picked), 'reward', reward, flush=True)

if __name__ == '__main__':
    main()
