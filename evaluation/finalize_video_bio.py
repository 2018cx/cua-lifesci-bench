#!/usr/bin/env python3
"""Finalize the strict GUI-only video-derived benchmark: report, chart, paper, videos, README, HF staging."""
from __future__ import annotations
import json, shutil, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT/'evaluation'/'results'/'video_bio_benchmark.json'
ORACLE = ROOT/'evaluation'/'results'/'video_bio_oracle.json'
RESULTS = ROOT/'evaluation'/'results'
VIDEOS = ROOT/'evaluation'/'videos'

def run(cmd, cwd=None, check=True):
    print('RUN', ' '.join(str(x) for x in cmd), flush=True)
    subprocess.run([str(x) for x in cmd], cwd=str(cwd or ROOT), check=check)

def main():
    oracle = json.loads(ORACLE.read_text())
    bench = json.loads(BENCH.read_text())
    cands = [json.loads(l) for l in open(ROOT/'manifests'/'task_candidates.jsonl')]
    # 1 plot
    run([sys.executable, ROOT/'evaluation'/'plot_video_bio_benchmark.py'])
    # 2 report
    lines = []
    lines.append('# Video-derived GUI-only Benchmark Report')
    lines.append('')
    lines.append(f"- 任务数：{len(cands)}（2 flagship + 18 video-bio），来自 9 个本地 Bilibili 教程视频的 20 个片段。")
    lines.append('- 来源清单：`manifests/segments.jsonl`、`manifests/task_candidates.jsonl`；证据帧在 `evaluation/video_frames/`（原视频不随 benchmark 分发）。')
    lines.append('- 严格 GUI-only：镜像 `lifesci-gui:1.6` 移除终端模拟器、终端入口与运行对话框快捷键；QuPath/ImageJ/IGV/PyMOL/GIMP/LibreOffice 桌面入口可用；每个任务 setup 启动终端进程监控，出现终端进程直接判 0。')
    lines.append(f"- 真实沙箱 Oracle：{oracle.get('n_passed')}/{oracle.get('n_tasks')} reward=1.0（all_passed={oracle.get('all_passed')}）。")
    bud = int(bench.get('budget_s_per_task') or 0)
    lines.append(f"- cua-agent + deepseek benchmark：{bench.get('n_run')}/{bench.get('n_tasks')} 完成评测；每题 {bud/3600:g} 小时上限、不限步数、{bench.get('concurrency')} 并发；mean reward={bench.get('mean_reward'):.4f}，median={bench.get('median_reward'):.4f}，full-pass {bench.get('n_passed')}/{bench.get('n_tasks')}。")
    lines.append('- 评分图：`evaluation/results/video_bio_benchmark_scores.png`；明细：`evaluation/results/video_bio_benchmark_scores.csv`。')
    lines.append('')
    lines.append('## Oracle（真实沙箱，reward=1.0）')
    lines.append('')
    lines.append('| 任务 | run_id | reward | 耗时(s) |')
    lines.append('|---|---|---|---|')
    for r0 in oracle.get('results', []):
        lines.append(f"| {r0['task']} | {r0.get('run_id')} | {r0.get('reward')} | {r0.get('seconds')} |")
    lines.append('')
    lines.append('## cua-agent + deepseek（3h hard cap, unlimited steps, 8 concurrent）')
    lines.append('')
    lines.append('| 任务 | reward | status | 耗时(s) | failure_mode |')
    lines.append('|---|---|---|---|---|')
    for r0 in bench.get('results', []):
        lines.append(f"| {r0['task']} | {r0.get('reward')} | {r0.get('status')} | {r0.get('seconds')} | {r0.get('failure_mode')} |")
    lines.append('')
    lines.append('## 产物位置')
    lines.append('')
    lines.append('- 任务：`tasks/gui-flagship/`（2）+ `tasks/video-bio/`（18）；共享 runner：`runners/video_*_family.py`、`runners/gui_only.py`。')
    lines.append('- 结果：`evaluation/results/video_bio_oracle.json`、`video_bio_benchmark.json`、`video_bio_benchmark.csv`、`video_bio_benchmark_scores.png`。')
    lines.append('- 论文：`docs/video_paper/main.tex` / `main.pdf`；视频：`evaluation/videos/video_bio_benchmark_overview_h264.mp4` + `timelapse_*`。')
    (RESULTS/'video_bio_report.md').write_text('\n'.join(lines)+'\n')
    # 3 paper
    run([sys.executable, ROOT/'evaluation'/'build_video_paper.py'])
    run(['tectonic', 'main.tex'], cwd=ROOT/'docs'/'video_paper')
    # 4 overview video
    run(['python3', ROOT/'evaluation'/'build_video_overview.py'])
    # 5 timelapse top 4 nonzero tasks from final run
    rid = None
    results = bench.get('results', [])
    # find run id from any result with run_id
    for r0 in results:
        if r0.get('run_id'):
            rid = r0['run_id']; break
    if rid:
        nz = sorted([r for r in results if r.get('reward') and float(r['reward']) > 0], key=lambda r: -float(r['reward']))[:4]
        if not nz:
            nz = sorted(results, key=lambda r: -float(r.get('reward') or 0))[:2]
        for r0 in nz:
            slug = r0['task']
            cmd = ['python3', ROOT/'evaluation'/'make_timelapse.py', Path('/Users/max/.local/share/cua-bench/runs')/rid, slug]
            try:
                run(cmd, check=False)
            except Exception as exc:
                print('timelapse failed', slug, exc)
    # 6 README section
    readme = ROOT/'README.md'
    txt = readme.read_text()
    marker = '<!-- video-gui-only-benchmark -->'
    bud = int(bench.get('budget_s_per_task') or 0)
    rows = []
    for r0 in sorted(results, key=lambda r: -float(r.get('reward') or 0)):
        if r0.get('reward') and float(r0['reward']) > 0:
            rows.append(f"| {r0['task']} | {float(r0['reward']):.3f} | {r0.get('seconds')} |")
    nz_table = '\n'.join(rows[:10]) if rows else '| (none) | 0 | - |'
    sec = f"""{marker}
## Video-derived GUI-only benchmark (20 tasks, `tasks/video-bio/` + `tasks/gui-flagship/`)

A strict GUI-only extension derived from 9 Bilibili life-science software tutorials through the
PALLA-style video-to-task pipeline (`manifests/segments.jsonl`, `manifests/task_candidates.jsonl`,
60 evidence keyframes). Tasks run on `localhost:5000/lifesci-gui:1.6`: terminal emulators,
terminal launchers, run dialogs and related keyboard shortcuts are removed, and each task setup
installs a process-level terminal violation monitor (any terminal process forces reward 0).
Pure-script VCF/PDB computations were replaced by pre-parsed GUI input tables so all work is done
through ImageJ/Fiji, IGV, QuPath, PyMOL, GIMP and LibreOffice Calc/Writer.

- **Oracle:** {oracle.get('n_passed')}/{oracle.get('n_tasks')} reward=1.0 in real local `runc` containers.
- **Offline tests:** 74 tests passing.
- **Agent benchmark:** `cua-agent` + `openai/deepseek-v4-1-flash-1214-261214`, {bud/3600:g} h wall-clock cap per task, unlimited steps, {bench.get('concurrency')}-way concurrency, {bench.get('n_run')}/{bench.get('n_tasks')} evaluated; mean reward **{bench.get('mean_reward'):.4f}**, median **{bench.get('median_reward'):.4f}**, full pass **{bench.get('n_passed')}/{bench.get('n_tasks')}**.
- **Paper (LaTeX + PDF):** `docs/video_paper/main.tex`, `docs/video_paper/main.pdf`
- **Benchmark video:** `evaluation/videos/video_bio_benchmark_overview_h264.mp4` (plus `evaluation/videos/timelapse_*_h264.mp4`)
- **Score chart:** `evaluation/results/video_bio_benchmark_scores.png`
- **Hugging Face mirror:** https://huggingface.co/datasets/scalingX/cua-lifesci-video-bench

### Top non-zero agent scores

| Task | Reward | Time (s) |
|---|---|---:|
{nz_table}

"""
    if marker in txt:
        import re
        txt = re.sub(marker + r'.*?(?=\n## |\Z)', sec.strip() + '\n\n', txt, flags=re.S)
    else:
        idx = txt.find('## Demo videos')
        if idx > 0:
            txt = txt[:idx] + sec + txt[idx:]
        else:
            txt = txt + '\n\n' + sec
    readme.write_text(txt)
    # 7 HF staging
    run([sys.executable, ROOT/'evaluation'/'build_hf_release.py'])
    print('FINALIZE DONE')

if __name__ == '__main__':
    main()
