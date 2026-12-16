#!/usr/bin/env python3
"""Build an annotated MP4 from a cua-bench trajectory run directory."""
import argparse, json, glob, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cv2
import numpy as np

def load_font(size, bold=False):
    candidates = [
        '/System/Library/Fonts/Supplemental/Arial Bold.ttf' if bold else '/System/Library/Fonts/Supplemental/Arial.ttf',
        '/Library/Fonts/Arial.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

def fmt_action(st):
    tc = st.get('tool_calls') or []
    parts = []
    for c in tc:
        fn = c.get('function_name', '')
        args = c.get('arguments', {})
        if isinstance(args, dict):
            s = ', '.join('%s=%s' % (k, str(v)[:40]) for k, v in args.items() if k != 'type')
            parts.append('%s(%s)' % (fn, s))
        else:
            parts.append('%s(%s)' % (fn, str(args)[:80]))
    if parts:
        return ' ; '.join(parts)
    msg = st.get('message') or ''
    return str(msg)[:160]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run_dir')
    ap.add_argument('out_mp4')
    ap.add_argument('--seconds-per-frame', type=float, default=1.0)
    ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--max-frames', type=int, default=120)
    args = ap.parse_args()
    run_dir = Path(args.run_dir)
    traj_files = sorted(glob.glob(str(run_dir / '*' / 'trajectory.json')))
    if not traj_files:
        traj_files = sorted(glob.glob(str(run_dir / 'trajectory.json')))
    if not traj_files:
        raise SystemExit('no trajectory.json under ' + str(run_dir))
    traj_path = Path(traj_files[0])
    base = traj_path.parent
    data = json.loads(traj_path.read_text())
    steps = data.get('steps', [])
    reward = None
    try:
        reward = data.get('final_metrics', {}).get('extra', {}).get('reward')
    except Exception:
        pass
    if reward is None:
        res = glob.glob(str(run_dir / '*' / 'result.json'))
        if res:
            try: reward = json.loads(Path(res[0]).read_text()).get('reward')
            except Exception: pass
    model = data.get('agent', {}).get('model_name') or data.get('agent', {}).get('name', 'agent')
    for st in steps:
        if st.get('model_name'):
            model = st['model_name']; break
    task_id = base.name.rsplit('_v', 1)[0]
    frames = []
    for st in steps:
        obs = st.get('observation') or {}
        res = obs.get('results') or []
        for r in res:
            for item in (r.get('content') or []):
                if isinstance(item, dict) and item.get('type') == 'image':
                    p = item.get('source', {}).get('path')
                    if p:
                        ip = base / p
                        if not ip.exists():
                            ip = Path(p)
                        if ip.exists():
                            frames.append((st, ip))
    # deduplicate consecutive identical image paths
    uniq = []
    for st, ip in frames:
        if not uniq or uniq[-1][1] != ip:
            uniq.append((st, ip))
    if args.max_frames and len(uniq) > args.max_frames:
        uniq = uniq[:args.max_frames]
    if not uniq:
        raise SystemExit('no screenshot frames found in trajectory')
    font_main = load_font(18, True)
    font_sub = load_font(14)
    W, H_BAR = 1280, 70
    bar = Image.new('RGB', (W, H_BAR), (22, 24, 30))
    bd = ImageDraw.Draw(bar)
    writer = None
    out = str(args.out_mp4)
    n = len(uniq)
    for idx, (st, ip) in enumerate(uniq):
        im = Image.open(ip).convert('RGB')
        if im.size[0] != W:
            im = im.resize((W, int(im.size[1] * W / im.size[0])))
        canvas = Image.new('RGB', (W, im.size[1] + H_BAR), (22, 24, 30))
        canvas.paste(im, (0, 0))
        bd.rectangle([0, 0, W, H_BAR], fill=(22, 24, 30))
        action = fmt_action(st)
        line1 = ('[%s] step %d/%d  |  %s' % (task_id, idx + 1, n, action))[:150]
        line2 = ('model: %s  |  reward: %s' % (model, reward if reward is not None else 'pending'))[:150]
        bd.text((12, 8), line1, font=font_main, fill=(242, 244, 248))
        bd.text((12, 38), line2, font=font_sub, fill=(160, 200, 230))
        canvas.paste(bar, (0, im.size[1]))
        arr = np.array(canvas)[:, :, ::-1]
        if writer is None:
            h, w = arr.shape[:2]
            writer = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*'mp4v'), args.fps, (w, h))
        reps = max(1, int(round(args.seconds_per_frame * args.fps)))
        for _ in range(reps):
            writer.write(arr)
    writer.release()
    print('wrote', out, 'frames', n, 'reward', reward)

if __name__ == '__main__':
    main()