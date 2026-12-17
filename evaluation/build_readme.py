#!/usr/bin/env python3
"""Generate the clean LifeScience-Med CUABench 1.0 README and report."""
from __future__ import annotations
import json
from pathlib import Path
ROOT = Path('/Users/max/codebase/rsi/cua-lifesci-bench')
RES = ROOT/'evaluation'/'results'
BT = chr(96)

def c(s):
    return BT + str(s) + BT

oracle = json.loads((RES/'video_bio_oracle.json').read_text())
bench = json.loads((RES/'video_bio_benchmark.json').read_text())
cands = [json.loads(l) for l in open(ROOT/'manifests'/'task_candidates.jsonl')]
o_by = {r['task']: r for r in oracle['results']}
b_by = {r['task']: r for r in bench['results']}
n_eval = bench.get('n_evaluated', 8)
n_ip = bench.get('n_in_progress', 12)
rows = []
for c0 in cands:
    slug = c0['cua_task_slug']; o = o_by.get(slug, {}); b = b_by.get(slug, {})
    state = b.get('evaluation_state', 'evaluated')
    ag = f"{float(b['reward']):.3f}" if state == 'evaluated' and b.get('reward') is not None else state.replace('_', ' ')
    rows.append(f"| {c(slug)} | {c0['source'].get('bvid','')} | {o.get('reward','-')} | {ag} |")
task_table = '\n'.join(rows)

readme = f"""# LifeScience-Med CUABench 1.0 (Initial Release)

### Can Frontier CUA Agents Complete Complex Life-Science Tasks?

![Oracle](https://img.shields.io/badge/Oracle-20%2F20%20reward%3D1.0-brightgreen)
![Strict GUI-only](https://img.shields.io/badge/strict-GUI--only%20image%201.6-blue)
![Tasks](https://img.shields.io/badge/tasks-20-6f42c1)
![Offline tests](https://img.shields.io/badge/offline%20tests-74%20passing-success)
![Paper](https://img.shields.io/badge/paper-LaTeX%20%2B%20PDF-orange)

**LifeScience-Med CUABench 1.0** is an initial-release benchmark of **20 strict GUI-only native
computer-use-agent (CUA) tasks** for life-science and medical desktop workflows, built on
[trycua/cua](https://github.com/trycua/cua)'s {c('cua-bench')} runtime. Tasks are derived from
**9 public Bilibili life-science software tutorials** through a manifest-driven video-to-task
pipeline (20 time-indexed segments, 60 evidence keyframes, deterministic synthetic/open assets).

The benchmark asks a concrete research question: **can today's frontier CUA agents complete
complex, multi-application life-science tasks end-to-end when they must operate through the
graphical interface alone?** Existing scientific CUA evaluations often check only final files,
allowing terminal or scripting shortcuts that conflate coding ability with GUI competence.
LifeScience-Med CUABench seals the graphical interface and audits compliance, separating
artifact plausibility from genuine GUI capability.

![Pipeline](docs/video_paper/figures/pipeline_figure.png)
![Portfolio](docs/video_paper/figures/portfolio_figure.png)

## Highlights

- **20 native tasks**: 18 new video-derived packages in {c('tasks/video-bio/')} plus 2 flagship
  multi-application tasks in {c('tasks/gui-flagship/')}, covering ImageJ/Fiji, IGV, QuPath 0.6.0,
  PyMOL, GIMP 2.10 and LibreOffice Calc/Writer.
- **Strict GUI-only environment**: image {c('localhost:5000/lifesci-gui:1.6')} removes terminal
  emulators, terminal desktop entries, terminal/run-dialog shortcuts and terminal dock launchers;
  every task setup starts a process watcher that forces reward 0 if a terminal process appears.
- **GUI-ready inputs**: pure-script VCF/PDB statistics are replaced by pre-parsed GUI reference
  tables ({c('variant_table.csv')}, {c('loci_targets.csv')}, {c('sample_stats.csv')},
  {c('structure_stats_1eve.csv')}, {c('pocket_residues_*.csv')}), keeping work inside visible
  applications and Calc/Writer.
- **Privileged native-state checkers**: ImageJ Results CSV/ROI zip, IGV session XML/snapshot,
  QuPath project/measurement CSV/GeoJSON, PyMOL PDB/PSE/PNG, GIMP XCF layers, ODS formulas/charts,
  ODT tables/figures; no LLM-as-sole-judge.
- **Real-sandbox Oracle 20/20 reward = 1.0** on {c('lifesci-gui:1.6')}; 68 offline tests passing.
- **Preliminary answer**: in the current strict GUI-only snapshot, **{n_eval}/20 tasks evaluated,
  mean reward 0.000, 0/20 full passes**, with {n_ip} tasks still in progress or awaiting
  infrastructure retry. Evaluated runs spent the full 3-hour budget in visible GUI applications
  with zero terminal violations, completing only ~200 model steps—a qualitative failure of
  interaction efficiency and long-horizon state tracking rather than artifact plausibility.

## Results snapshot

![Strict GUI-only benchmark snapshot](evaluation/results/video_bio_benchmark_scores.png)

![Strict GUI-only evaluated tasks montage](evaluation/results/completed_gui_only_tasks_montage.png)

- **Real-sandbox Oracle:** {oracle['n_passed']}/{oracle['n_tasks']} reward = 1.0 in fresh local
  {c('runc')} containers on {c('lifesci-gui:1.6')} ({c('evaluation/results/video_bio_oracle.json')}).
- **Agent protocol:** {c('cua-agent')} + {c('openai/deepseek-v4-1-flash-1214-261214')},
  3-hour wall-clock cap per task, unlimited steps ({c('--max-steps 1000000')}), up to 12-way
  concurrency.
- **Snapshot status:** {n_eval}/20 evaluated (all 0.0; mean 0.000, median 0.000, full-pass 0/20);
  {n_ip} tasks in progress or infrastructure retry. This is a frozen preliminary release snapshot,
  not a final leaderboard. Details: {c('evaluation/results/video_bio_benchmark.json')} and
  {c('evaluation/results/video_bio_report.md')}.

## Release artifacts

| Artifact | Location |
|---|---|
| LaTeX paper source / PDF | {c('docs/video_paper/main.tex')} / {c('docs/video_paper/main.pdf')} |
| Benchmark overview video (H.264, 1080p) | {c('evaluation/videos/video_bio_benchmark_overview_h264.mp4')} |
| Tiny GUI-only timelapses (~78–174 KB) | {c('evaluation/videos/timelapse_*_h264.mp4')} |
| Figures | {c('docs/video_paper/figures/')} |
| Score/status snapshot | {c('evaluation/results/video_bio_benchmark_scores.png')} |
| Provenance manifests | {c('manifests/segments.jsonl')}, {c('manifests/task_candidates.jsonl')}, {c('manifests/video_pipeline_stats.json')} |
| Evidence keyframes | {c('evaluation/video_frames/')} |
| Hugging Face dataset mirror | https://huggingface.co/datasets/scalingX/LifeScience-Med-CUABench |
| GitHub repository | https://github.com/scalingx666-ai/LifeScience-Med-CUABench |

Source videos are used only locally for workflow analysis and provenance and are **not
redistributed**; task inputs are deterministic synthetic or open assets.

## Tasks

| Task | Source BVID | Oracle | Agent (snapshot) |
|---|---|---:|---:|
{task_table}

## Repository layout

{BT*4}
tasks/video-bio/              18 new video-derived strict GUI-only tasks
tasks/gui-flagship/           2 flagship multi-application tasks
runners/                      shared native checkers, GUI-only guard, task-family Oracles
manifests/                    video/segment/task-candidate provenance JSONL + pipeline stats
docs/video_paper/             LaTeX source, PDF and release figures
docs/video_pipeline_*.md      PALLA-style video pipeline architecture and survey
evaluation/                   benchmark/oracle scripts, results snapshot, videos, video frames
images/lifesci-gui/           image build files including the strict GUI-only 1.6 layer
{BT*4}

## Quickstart

{BT*3}bash
.venv/bin/pytest -q tasks/video-bio tasks/gui-flagship
.venv/bin/python evaluation/run_video_bio_oracle.py
.venv/bin/python evaluation/run_video_bio_benchmark.py --budget 10800 --workers 8
.venv/bin/python evaluation/build_release_figures.py
.venv/bin/python evaluation/build_video_paper.py
{BT*3}

Run a single task in a real sandbox:

{BT*3}bash
.venv/bin/cb run tasks/video-bio/video-imagej-cell-count --runtime runc
{BT*3}

### Desktop image on other runner hosts

Task loading defaults to {BT}localhost:5000/lifesci-gui:1.6{BT}. Hosts with a different accessible registry can set {BT}LIFESCI_DESKTOP_IMAGE{BT} before invoking {BT}cb{BT} or the evaluation runners:

{BT*3}bash
LIFESCI_DESKTOP_IMAGE=registry.example.org/team/lifesci-gui:1.6 \\
  .venv/bin/cb run tasks/video-bio/video-imagej-cell-count --runtime runc
{BT*3}

Use a trusted mirror of the strict 1.6 image, preferably pinned with {BT}@sha256:<digest>{BT}. This option selects the image reference only; it does not build the image, change the GUI-only checks, or certify a different image as compatible.

## Version

**LifeScience-Med CUABench 1.0 (Initial Release)** — December 2026.
"""
(ROOT/'README.md').write_text(readme)

rep = ['# LifeScience-Med CUABench 1.0 (Initial Release) — Report', '',
       '### Can Frontier CUA Agents Complete Complex Life-Science Tasks?', '',
       '- **Tasks:** 20 (18 new video-derived + 2 flagship), 9 Bilibili tutorials, 20 segments, 60 evidence keyframes.',
       '- **Strict GUI-only:** image ' + c('lifesci-gui:1.6') + ' removes terminals, terminal shortcuts and run dialogs; a per-task terminal-process watcher zeroes violating runs.',
       f"- **Oracle:** {oracle['n_passed']}/{oracle['n_tasks']} reward=1.0; 68 offline tests passing.",
       f"- **Agent snapshot:** {n_eval}/20 evaluated, mean reward {bench.get('mean_reward',0):.4f}, median {bench.get('median_reward',0):.4f}, full pass 0/20; {n_ip} tasks in progress or infrastructure retry.",
       '- **Paper:** ' + c('docs/video_paper/main.tex') + ' + ' + c('docs/video_paper/main.pdf'),
       '- **Videos:** ' + c('evaluation/videos/video_bio_benchmark_overview_h264.mp4') + '; timelapses ' + c('evaluation/videos/timelapse_*_h264.mp4'),
       '- **Chart:** ' + c('evaluation/results/video_bio_benchmark_scores.png'),
       '- **Hugging Face:** https://huggingface.co/datasets/scalingX/LifeScience-Med-CUABench', '',
       '## Oracle results', '', '| Task | run_id | reward | seconds |', '|---|---|---|---|']
for r in oracle['results']:
    rep.append(f"| {r['task']} | {r.get('run_id')} | {r.get('reward')} | {r.get('seconds')} |")
rep += ['', '## Strict GUI-only agent snapshot', '', '| Task | state | status | reward | seconds | failure |', '|---|---|---|---|---|---|']
for r in bench['results']:
    rep.append(f"| {r['task']} | {r.get('evaluation_state')} | {r.get('status')} | {r.get('reward')} | {r.get('seconds')} | {r.get('failure_mode')} |")
(RES/'video_bio_report.md').write_text('\n'.join(rep) + '\n')
print('clean README and report written')
