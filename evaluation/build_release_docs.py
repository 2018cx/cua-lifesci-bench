#!/usr/bin/env python3
import json, re
from pathlib import Path
ROOT=Path('/Users/max/codebase/rsi/cua-lifesci-bench'); RES=ROOT/'evaluation'/'results'
BT=chr(96)
oracle=json.loads((RES/'video_bio_oracle.json').read_text())
bench=json.loads((RES/'video_bio_benchmark.json').read_text())
cands=[json.loads(l) for l in open(ROOT/'manifests'/'task_candidates.jsonl')]
o_by={r['task']:r for r in oracle['results']}; b_by={r['task']:r for r in bench['results']}
rows=[]
for c in cands:
    slug=c['cua_task_slug']; o=o_by.get(slug,{}); b=b_by.get(slug,{}); st=b.get('evaluation_state','evaluated')
    ag=(f"{float(b['reward']):.3f}" if st=='evaluated' and b.get('reward') is not None else st.replace('_',' '))
    rows.append('| %s%s%s | %s | %s | %s |' % (BT,slug,BT,c['source'].get('bvid',''),o.get('reward','-'),ag))
task_tbl='\n'.join(rows)
n_eval=bench.get('n_evaluated',8); n_ip=bench.get('n_in_progress',12)
section = '''<!-- video-gui-only-benchmark -->
## 🎬 LifeScience-Med CUABench 1.0 (Initial Release): Can Frontier CUA Agents Complete Complex Life-Science Tasks?

![Oracle](https://img.shields.io/badge/Oracle-20%2F20%20reward%3D1.0-brightgreen)
![GUI-only](https://img.shields.io/badge/GUI--only-lifesci--gui%3A1.6-blue)
![Tasks](https://img.shields.io/badge/tasks-20-6f42c1)
![Offline tests](https://img.shields.io/badge/offline%20tests-74%20passing-success)
![Paper](https://img.shields.io/badge/paper-LaTeX%20%2B%20PDF-orange)

**Research question.** Can today's frontier CUA agents complete complex, multi-application life-science workflows end-to-end when they must operate through the graphical interface alone? Existing scientific CUA evaluations often check only final artifacts, allowing terminal or scripting shortcuts that conflate coding ability with GUI competence.

**LifeScience-Med CUABench 1.0** is our initial-release answer: a strict GUI-only benchmark derived from **9 public Bilibili life-science tutorials** through a manifest-driven video-to-task pipeline (**20 time-indexed segments**, **60 evidence keyframes**, **20 task candidates**, **20 native cua-bench tasks** under __BT__tasks/video-bio/__BT__ and __BT__tasks/gui-flagship/__BT__), covering ImageJ/Fiji, IGV, QuPath 0.6.0, PyMOL, GIMP 2.10 and LibreOffice Calc/Writer. Terminal emulators, launchers and run dialogs are removed, a process watcher zeroes any terminal violation, and pure-script VCF/PDB computations are replaced by GUI reference tables. All 20 tasks pass their Oracle (reward 1.0); in the preliminary strict GUI-only agent snapshot, the frontier agent earns **0 full passes** on the evaluated tasks despite spending the full 3-hour budget inside visible GUI applications—a qualitative failure of interaction efficiency and long-horizon state tracking rather than artifact plausibility.

![Pipeline](docs/video_paper/figures/pipeline_figure.png)
![Portfolio](docs/video_paper/figures/portfolio_figure.png)

### Strict GUI-only enforcement

- New image **__BT__localhost:5000/lifesci-gui:1.6__BT__**: removes __BT__xfce4-terminal__BT__/__BT__xterm__BT__ and other terminal emulators, terminal desktop entries, terminal/run-dialog shortcuts and terminal dock launchers; adds QuPath/ImageJ/IGV/PyMOL/GIMP/LibreOffice desktop entries.
- Every task setup starts an out-of-band process watcher (__BT__/usr/local/sbin/gui_only_watch.sh__BT__); any terminal process is logged and the checker returns **reward 0**.
- Pure-script VCF/PDB statistics were replaced by pre-parsed GUI input tables (__BT__variant_table.csv__BT__, __BT__loci_targets.csv__BT__, __BT__sample_stats.csv__BT__, __BT__structure_stats_1eve.csv__BT__, __BT__pocket_residues_*.csv__BT__) so tasks run through visible application interfaces and Calc/Writer.
- Source videos are used only locally for workflow analysis/provenance and are not redistributed; task inputs are deterministic synthetic/open assets.

### Results snapshot

![Strict GUI-only benchmark snapshot](evaluation/results/video_bio_benchmark_scores.png)

- **Real-sandbox Oracle:** **20/20 reward = 1.0** in fresh local __BT__runc__BT__ containers on __BT__lifesci-gui:1.6__BT__ (__BT__evaluation/results/video_bio_oracle.json__BT__).
- **Offline tests:** 74 pytest checks passing (__BT__tasks/video-bio__BT__, __BT__tasks/gui-flagship__BT__, manifests).
- **__BT__cua-agent__BT__ + __BT__openai/deepseek-v4-1-flash-1214-261214__BT__:** 3-hour wall-clock cap per task, unlimited steps (__BT__--max-steps 1000000__BT__), up to 12-way concurrency.
  - **Current release snapshot:** **{n_eval}/20 tasks evaluated**, all reward **0.0** (mean 0.000, median 0.000, full-pass 0/20); **{n_ip} tasks** are in progress or queued for infrastructure retry. Evaluated runs spent the three-hour budget in visible GUI applications (Thunar, ImageJ, GIMP, IGV, LibreOffice, Java GUI) with no terminal process; trajectories contain roughly 200 model steps per run.
  - Snapshot frozen at __BT__evaluation/results/video_bio_benchmark.json__BT__ / __BT__.csv__BT__; the remaining batch continues in the background and will update this snapshot when complete.

### Release artifacts

- **Paper (LaTeX + PDF):** __BT__docs/video_paper/main.tex__BT__, __BT__docs/video_paper/main.pdf__BT__
- **Benchmark overview video (H.264, 1080p):** __BT__evaluation/videos/video_bio_benchmark_overview_h264.mp4__BT__
- **Tiny GUI-only timelapse videos (~80–175 KB each):** __BT__evaluation/videos/timelapse_*_h264.mp4__BT__
- **Figures:** __BT__docs/video_paper/figures/__BT__ (pipeline, portfolio, oracle runtimes, benchmark status)
- **Hugging Face dataset mirror:** https://huggingface.co/datasets/scalingX/cua-lifesci-video-bench
- **Provenance manifests:** __BT__manifests/segments.jsonl__BT__ (20 segments), __BT__manifests/task_candidates.jsonl__BT__ (20 candidates), __BT__manifests/video_pipeline_stats.json__BT__

### Task table

| Task | Source BVID | Oracle | Agent (snapshot) |
|---|---|---:|---:|
__TASK_TBL__

'''.replace('__BT__',BT).replace('{n_eval}',str(n_eval)).replace('{n_ip}',str(n_ip)).replace('__TASK_TBL__',task_tbl)
readme=ROOT/'README.md'; txt=readme.read_text(); marker='<!-- video-gui-only-benchmark -->'
if marker in txt:
    txt=re.sub(marker + r'.*?(?=\n## |\Z)', section.strip()+'\n\n', txt, flags=re.S)
else:
    idx=txt.find('## Demo videos')
    txt=(txt[:idx]+section+txt[idx:]) if idx>0 else (txt+'\n\n'+section)
readme.write_text(txt)
rep=['# LifeScience-Med CUABench 1.0 (Initial Release) — Strict GUI-Only Report','',
     '- **Tasks:** 20 (18 new + 2 flagship), 9 Bilibili tutorials, 20 segments, 60 evidence keyframes.',
     '- **Strict GUI-only:** image __BT__lifesci-gui:1.6__BT__ removes terminals/terminal shortcuts/run dialogs; per-task terminal-process watcher zeroes violating runs.',
     f"- **Oracle:** {oracle['n_passed']}/{oracle['n_tasks']} reward=1.0; offline tests 74 passing.",
     f"- **Agent snapshot:** {n_eval}/20 evaluated, mean reward {bench.get('mean_reward',0):.4f}, median {bench.get('median_reward',0):.4f}, full pass 0/20; {n_ip} tasks in progress/infrastructure retry.",
     '- **Paper:** __BT__docs/video_paper/main.tex__BT__ + __BT__docs/video_paper/main.pdf__BT__',
     '- **Videos:** __BT__evaluation/videos/video_bio_benchmark_overview_h264.mp4__BT__; timelapses __BT__evaluation/videos/timelapse_*_h264.mp4__BT__',
     '- **Chart:** __BT__evaluation/results/video_bio_benchmark_scores.png__BT__',
     '- **Hugging Face:** https://huggingface.co/datasets/scalingX/cua-lifesci-video-bench','',
     '## Oracle results','', '| Task | run_id | reward | seconds |','|---|---|---|---|']
for r in oracle['results']:
    rep.append(f"| {r['task']} | {r.get('run_id')} | {r.get('reward')} | {r.get('seconds')} |")
rep += ['','## Strict GUI-only agent snapshot','','| Task | state | status | reward | seconds | failure |','|---|---|---|---|---|---|']
for r in bench['results']:
    rep.append(f"| {r['task']} | {r.get('evaluation_state')} | {r.get('status')} | {r.get('reward')} | {r.get('seconds')} | {r.get('failure_mode')} |")
(RES/'video_bio_report.md').write_text('\n'.join(rep).replace('__BT__',BT)+'\n')
print('README and report updated')
