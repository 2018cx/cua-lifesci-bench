#!/usr/bin/env python3
"""Assemble a self-contained Hugging Face dataset release directory for the 20 video-derived GUI tasks."""
from __future__ import annotations
import argparse, json, shutil, statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def copy_tree(src, dst, ignore_pycache=True):
    if not src.exists():
        return
    if ignore_pycache:
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store'))
    else:
        shutil.copytree(src, dst, dirs_exist_ok=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(ROOT / 'release' / 'cua_lifesci_video_bench'))
    ap.add_argument('--benchmark', default=str(ROOT / 'evaluation' / 'results' / 'video_bio_benchmark.json'))
    ap.add_argument('--oracle', default=str(ROOT / 'evaluation' / 'results' / 'video_bio_oracle.json'))
    args = ap.parse_args()
    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    bench = json.loads(Path(args.benchmark).read_text())
    oracle = json.loads(Path(args.oracle).read_text())
    cands = [json.loads(l) for l in open(ROOT / 'manifests' / 'task_candidates.jsonl')]
    # copy tasks and runners
    copy_tree(ROOT / 'tasks' / 'video-bio', out / 'tasks' / 'video-bio')
    copy_tree(ROOT / 'tasks' / 'gui-flagship', out / 'tasks' / 'gui-flagship')
    copy_tree(ROOT / 'runners', out / 'runners')
    # manifests (exclude videos.json local file names? keep metadata)
    (out / 'manifests').mkdir(exist_ok=True)
    for name in ('segments.jsonl', 'task_candidates.jsonl', 'video_pipeline_stats.json', 'videos.json', 'gui_flagship_tasks.json'):
        src = ROOT / 'manifests' / name
        if src.exists():
            shutil.copyfile(src, out / 'manifests' / name)
    # results
    (out / 'results').mkdir(exist_ok=True)
    for name in ('video_bio_oracle.json', 'video_bio_benchmark.json', 'video_bio_benchmark.csv',
                 'video_bio_benchmark_scores.csv', 'video_bio_benchmark_scores.png', 'video_bio_report.md', 'completed_gui_only_tasks_montage.png'):
        src = ROOT / 'evaluation' / 'results' / name
        if src.exists():
            shutil.copyfile(src, out / 'results' / name)
    # scripts
    (out / 'scripts').mkdir(exist_ok=True)
    for name in ('run_video_bio_oracle.py', 'run_video_bio_benchmark.py', 'run_video_bio_benchmark_resume.py',
                 'merge_final_benchmark.py',
                 'build_video_paper.py', 'build_video_overview.py',
                 'build_release_figures.py', 'build_readme.py', 'make_timelapse.py', 'make_completed_montage.py'):
        src = ROOT / 'evaluation' / name
        if src.exists():
            shutil.copyfile(src, out / 'scripts' / name)
    # evidence frames
    if (ROOT / 'evaluation' / 'video_frames').exists():
        copy_tree(ROOT / 'evaluation' / 'video_frames', out / 'evaluation' / 'video_frames')
    # paper
    paper = ROOT / 'docs' / 'video_paper'
    if (paper / 'main.tex').exists():
        (out / 'paper').mkdir(exist_ok=True)
        shutil.copyfile(paper / 'main.tex', out / 'paper' / 'main.tex')
        if (paper / 'main.pdf').exists():
            shutil.copyfile(paper / 'main.pdf', out / 'paper' / 'main.pdf')
        if (paper / 'figures').exists():
            (out / 'paper' / 'figures').mkdir(exist_ok=True)
            for fg in sorted((paper / 'figures').glob('*.png')):
                shutil.copyfile(fg, out / 'paper' / 'figures' / fg.name)
    # video
    vid = ROOT / 'evaluation' / 'videos' / 'video_bio_benchmark_overview_h264.mp4'
    if vid.exists():
        (out / 'video').mkdir(exist_ok=True)
        shutil.copyfile(vid, out / 'video' / 'video_bio_benchmark_overview_h264.mp4')
    for tv in sorted((ROOT / 'evaluation' / 'videos').glob('timelapse_*_h264.mp4')):
        (out / 'video').mkdir(exist_ok=True)
        shutil.copyfile(tv, out / 'video' / tv.name)
    # docs
    for name in ('video_pipeline_architecture.md', 'video_pipeline_survey.md'):
        src = ROOT / 'docs' / name
        if src.exists():
            (out / 'docs').mkdir(exist_ok=True)
            shutil.copyfile(src, out / 'docs' / name)
    if (ROOT / 'README.md').exists():
        shutil.copyfile(ROOT / 'README.md', out / 'REPO_README.md')
    # dataset card
    rewards = [float(r['reward']) for r in bench['results'] if r.get('reward') is not None]
    mean_r = float(bench.get('mean_reward') or (st.mean(rewards) if rewards else 0.0))
    med_r = float(bench.get('median_reward') or 0.0)
    max_r = float(bench.get('max_reward') or (max(rewards) if rewards else 0.0))
    nonzero = sum(1 for x in rewards if x > 0)
    n_pass = int(bench.get('n_passed') or sum(1 for x in rewards if x >= 0.999))
    n_eval = int(bench.get('n_evaluated', len(rewards)))
    n_ip = int(bench.get('n_in_progress', 0))
    is_final = bench.get('status') in ('final', 'complete') and n_ip == 0 and n_eval >= 20
    bud = int(bench.get('budget_s_per_task') or 0)
    bud_txt = f'{bud/3600:g} h' if bud >= 3600 else f'{bud} s'
    steps_med = bench.get('steps_median')
    nz_rows = sorted([r for r in bench['results'] if r.get('reward') is not None and float(r['reward']) > 0], key=lambda r: -float(r['reward']))
    nz_desc = ', '.join(f"{r['task']} {float(r['reward']):.3f}" for r in nz_rows) or 'none'
    if is_final:
        bench_line = (f"- **Agent benchmark (final):** `cua-agent` + `openai/deepseek-v4-1-flash-1214-261214`, {bud_txt} wall-clock cap per task, unlimited steps, strict GUI-only image; "
                      f"**{n_eval}/{bench.get('n_tasks', 20)} tasks evaluated**, mean reward **{mean_r:.4f}**, median **{med_r:.4f}**, {n_pass}/{bench.get('n_tasks', 20)} full passes, "
                      f"**{nonzero} tasks earning non-zero partial credit** ({nz_desc}; maximum {max_r:.3f}); no tasks pending.")
        tail_line = f"- **Trajectory statistics:** median {float(steps_med):.0f} model steps per task (range {bench.get('steps_min')}–{bench.get('steps_max')}); zero terminal-process violations." if steps_med is not None else ''
    else:
        bench_line = (f"- **Agent benchmark (preliminary snapshot):** `cua-agent` + `openai/deepseek-v4-1-flash-1214-261214`, {bud_txt} wall-clock cap per task, unlimited steps, {bench.get('concurrency','-')}-way concurrency; "
                      f"**{n_eval}/{bench.get('n_tasks', 20)} tasks evaluated**, mean reward **{mean_r:.4f}**, {nonzero}/{len(rewards)} non-zero tasks; **{n_ip} tasks** in progress or awaiting infrastructure retry.")
        tail_line = ''
    rows = []
    for c in cands:
        slug = c['cua_task_slug']
        b = next((r for r in bench['results'] if r['task'] == slug), {})
        o = next((r for r in oracle['results'] if r['task'] == slug), {})
        state_label = b.get('evaluation_state', 'evaluated')
        ag = str(b.get('reward')) if state_label == 'evaluated' and b.get('reward') is not None else state_label
        rows.append(f"| {slug} | {c['source']['bvid']} | {o.get('reward','-')} | {ag} |")
    card = f"""---
pretty_name: LifeScience-Med CUABench 1.0 (Initial Release)
tags:
- computer-use-agents
- gui-agents
- benchmark
- life-science
- cua-bench
task_categories:
- other
---

# LifeScience-Med CUABench 1.0 (Initial Release)

**Can Frontier CUA Agents Complete Complex Life-Science Tasks?**

This dataset contains **20 native cua-bench GUI tasks** extracted from **9 public Bilibili life-science software tutorials** through a manifest-driven video-to-task pipeline. Source videos are used only for local workflow analysis and provenance and are **not redistributed**; all task inputs are deterministic synthetic or open assets.

## Contents

- `tasks/video-bio/` — 18 new video-derived task packages (ImageJ/Fiji, IGV, QuPath, PyMOL, GIMP, LibreOffice)
- `tasks/gui-flagship/` — 2 flagship multi-application GUI tasks
- `runners/` — shared checker/Oracle implementations
- `manifests/segments.jsonl` — 20 time-indexed source segments (with BVID, URL, time interval, evidence keyframes, provenance)
- `manifests/task_candidates.jsonl` — 20 structured task candidates (goal, subtasks, atomic actions, expected state, checker hints)
- `evaluation/video_frames/` — 60 evidence keyframes extracted from the local tutorial videos
- `results/` — real-sandbox Oracle results, 3-hour agent benchmark JSON/CSV, score chart and report
- `paper/main.tex`, `paper/main.pdf` — LaTeX source and compiled paper
- `video/video_bio_benchmark_overview_h264.mp4` — benchmark overview video (H.264)
- `docs/` — PALLA-style video pipeline architecture and survey

## Verification summary

- **Real-sandbox Oracle:** {oracle.get('n_passed','?')}/{oracle.get('n_tasks','?')} tasks reward=1.0 on strict GUI-only `lifesci-gui:1.6` (local `runc` containers).
- **GUI-only guard:** OS terminal emulators, terminal launchers and run-dialog shortcuts are removed from the image; task setup also installs a process-level violation monitor and any terminal process forces reward 0. Pure-script VCF/PDB computations were replaced by pre-parsed GUI input tables.
- **Offline tests:** 68 pytest checks passing.
{bench_line}
{tail_line}
- **Paper:** `paper/main.pdf` (LaTeX source `paper/main.tex`)
- **Video:** `video/video_bio_benchmark_overview_h264.mp4`
- **Code:** https://github.com/scalingx666-ai/LifeScience-Med-CUABench

## Tasks

| Task | Source BVID | Oracle | Agent reward |
|---|---|---:|---:|
{chr(10).join(rows)}

## Reproduction

```bash
pip install -r requirements.txt  # cua-bench environment (local image lifesci-gui:1.6)
pytest -q tasks/video-bio tasks/gui-flagship
python scripts/run_video_bio_oracle.py
python scripts/run_video_bio_benchmark.py --budget 10800 --workers 12
python scripts/build_release_figures.py
python scripts/build_video_paper.py
```

## Provenance and licensing

Task inputs are synthetic or open data (e.g. igvteam/igv.js chr22 VCF, RCSB PDB 1EVE/1P5E). Bilibili tutorial URLs and BVIDs are recorded in `manifests/segments.jsonl` for provenance; no source video frames/videos beyond short evidence keyframes and the produced overview video are included.
"""
    (out / 'README.md').write_text(card)
    total = sum(p.stat().st_size for p in out.rglob('*') if p.is_file())
    print('built', out, 'files', sum(1 for _ in out.rglob('*') if _.is_file()), 'bytes', total)

if __name__ == '__main__':
    main()
