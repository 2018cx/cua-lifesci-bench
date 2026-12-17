# LifeScience-Med CUABench 1.0 (Initial Release)

### Can Frontier CUA Agents Complete Complex Life-Science Tasks?

![Oracle](https://img.shields.io/badge/Oracle-20%2F20%20reward%3D1.0-brightgreen)
![Strict GUI-only](https://img.shields.io/badge/strict-GUI--only%20image%201.6-blue)
![Tasks](https://img.shields.io/badge/tasks-20-6f42c1)
![Offline tests](https://img.shields.io/badge/offline%20tests-74%20passing-success)
![Paper](https://img.shields.io/badge/paper-LaTeX%20%2B%20PDF-orange)

**LifeScience-Med CUABench 1.0** is an initial-release benchmark of **20 strict GUI-only native
computer-use-agent (CUA) tasks** for life-science and medical desktop workflows, built on
[trycua/cua](https://github.com/trycua/cua)'s `cua-bench` runtime. Tasks are derived from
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

- **20 native tasks**: 18 new video-derived packages in `tasks/video-bio/` plus 2 flagship
  multi-application tasks in `tasks/gui-flagship/`, covering ImageJ/Fiji, IGV, QuPath 0.6.0,
  PyMOL, GIMP 2.10 and LibreOffice Calc/Writer.
- **Strict GUI-only environment**: image `localhost:5000/lifesci-gui:1.6` removes terminal
  emulators, terminal desktop entries, terminal/run-dialog shortcuts and terminal dock launchers;
  every task setup starts a process watcher that forces reward 0 if a terminal process appears.
- **GUI-ready inputs**: pure-script VCF/PDB statistics are replaced by pre-parsed GUI reference
  tables (`variant_table.csv`, `loci_targets.csv`, `sample_stats.csv`,
  `structure_stats_1eve.csv`, `pocket_residues_*.csv`), keeping work inside visible
  applications and Calc/Writer.
- **Privileged native-state checkers**: ImageJ Results CSV/ROI zip, IGV session XML/snapshot,
  QuPath project/measurement CSV/GeoJSON, PyMOL PDB/PSE/PNG, GIMP XCF layers, ODS formulas/charts,
  ODT tables/figures; no LLM-as-sole-judge.
- **Real-sandbox Oracle 20/20 reward = 1.0** on `lifesci-gui:1.6`; 68 offline tests passing.
- **Preliminary answer**: in the current strict GUI-only snapshot, **8/20 tasks evaluated,
  mean reward 0.000, 0/20 full passes**, with 12 tasks still in progress or awaiting
  infrastructure retry. Evaluated runs spent the full 3-hour budget in visible GUI applications
  with zero terminal violations, completing only ~200 model steps—a qualitative failure of
  interaction efficiency and long-horizon state tracking rather than artifact plausibility.

## Results snapshot

![Strict GUI-only benchmark snapshot](evaluation/results/video_bio_benchmark_scores.png)

![Strict GUI-only evaluated tasks montage](evaluation/results/completed_gui_only_tasks_montage.png)

- **Real-sandbox Oracle:** 20/20 reward = 1.0 in fresh local
  `runc` containers on `lifesci-gui:1.6` (`evaluation/results/video_bio_oracle.json`).
- **Agent protocol:** `cua-agent` + `openai/deepseek-v4-1-flash-1214-261214`,
  3-hour wall-clock cap per task, unlimited steps (`--max-steps 1000000`), up to 12-way
  concurrency.
- **Snapshot status:** 8/20 evaluated (all 0.0; mean 0.000, median 0.000, full-pass 0/20);
  12 tasks in progress or infrastructure retry. This is a frozen preliminary release snapshot,
  not a final leaderboard. Details: `evaluation/results/video_bio_benchmark.json` and
  `evaluation/results/video_bio_report.md`.

## Release artifacts

| Artifact | Location |
|---|---|
| LaTeX paper source / PDF | `docs/video_paper/main.tex` / `docs/video_paper/main.pdf` |
| Benchmark overview video (H.264, 1080p) | `evaluation/videos/video_bio_benchmark_overview_h264.mp4` |
| Tiny GUI-only timelapses (~78–174 KB) | `evaluation/videos/timelapse_*_h264.mp4` |
| Figures | `docs/video_paper/figures/` |
| Score/status snapshot | `evaluation/results/video_bio_benchmark_scores.png` |
| Provenance manifests | `manifests/segments.jsonl`, `manifests/task_candidates.jsonl`, `manifests/video_pipeline_stats.json` |
| Evidence keyframes | `evaluation/video_frames/` |
| Hugging Face dataset mirror | https://huggingface.co/datasets/scalingX/LifeScience-Med-CUABench |
| GitHub repository | https://github.com/scalingx666-ai/LifeScience-Med-CUABench |

Source videos are used only locally for workflow analysis and provenance and are **not
redistributed**; task inputs are deterministic synthetic or open assets.

## Tasks

| Task | Source BVID | Oracle | Agent (snapshot) |
|---|---|---:|---:|
| `video-imagej-cell-count` | BV1W6CEY6E7q | 1.0 | 0.000 |
| `video-imagej-intensity-area` | BV1Xi4y1e77Z | 1.0 | infra retry |
| `video-imagej-roi-intensity` | BV1uNZDBNEkB | 1.0 | in progress |
| `video-fiji-batch-threshold` | BV1ok4y1m7Ca | 1.0 | 0.000 |
| `video-imagej-scale-density` | BV1ok4y1m7Ca | 1.0 | infra retry |
| `video-imagej-channel-ratio` | BV1Xi4y1e77Z | 1.0 | in progress |
| `video-imagej-colony-confluence` | BV1ok4y1m7Ca | 1.0 | in progress |
| `video-igv-lead-locus` | BV1RF411E7KM | 1.0 | 0.000 |
| `video-igv-region-summary` | BV1WMsBzZEXT | 1.0 | in progress |
| `video-igv-multi-locus-panel` | BV16J411s7Gf | 1.0 | 0.000 |
| `video-qupath-single-case` | BV1z9JGzYEMd | 1.0 | infra retry |
| `video-qupath-two-case` | BV1z9JGzYEMd | 1.0 | in progress |
| `video-qupath-qc-exclusion` | BV1z9JGzYEMd | 1.0 | infra retry |
| `video-pymol-clean-1eve` | BV1JPV7e3EUu | 1.0 | in progress |
| `video-pymol-pocket-1eve` | BV1JPV7e3EUu | 1.0 | infra retry |
| `video-pymol-pocket-1p5e` | BV1JPV7e3EUu | 1.0 | in progress |
| `video-gimp-fluorescence-panel` | BV1uNZDBNEkB | 1.0 | 0.000 |
| `video-igv-chr22-review` | BV1RF411E7KM | 1.0 | 0.000 |
| `imagej-fluor-batch-report` | BV1ok4y1m7Ca | 1.0 | 0.000 |
| `qupath-ihc-full-workflow` | BV1z9JGzYEMd | 1.0 | 0.000 |

## Repository layout

````
tasks/video-bio/              18 new video-derived strict GUI-only tasks
tasks/gui-flagship/           2 flagship multi-application tasks
runners/                      shared native checkers, GUI-only guard, task-family Oracles
manifests/                    video/segment/task-candidate provenance JSONL + pipeline stats
docs/video_paper/             LaTeX source, PDF and release figures
docs/video_pipeline_*.md      PALLA-style video pipeline architecture and survey
evaluation/                   benchmark/oracle scripts, results snapshot, videos, video frames
images/lifesci-gui/           image build files including the strict GUI-only 1.6 layer
````

## Quickstart

```bash
.venv/bin/pytest -q tasks/video-bio tasks/gui-flagship
.venv/bin/python evaluation/run_video_bio_oracle.py
.venv/bin/python evaluation/run_video_bio_benchmark.py --budget 10800 --workers 8
.venv/bin/python evaluation/build_release_figures.py
.venv/bin/python evaluation/build_video_paper.py
```

The benchmark runner reads `OPENAI_API_KEY` from the environment and honors
`OPENAI_API_BASE` for the endpoint:

```bash
export OPENAI_API_KEY=...
```

Runs are looked up under `$XDG_DATA_HOME/cua-bench/runs` (default
`~/.local/share/cua-bench/runs`), the same rule cua-bench uses, and the runner
passes the matching `XDG_DATA_HOME` to the `cb` subprocess. `--runs-dir` accepts
another directory with that same `.../cua-bench/runs` layout. Set `--cb-path` if
your executable is not `.venv/bin/cb`.

To also retain per-attempt receipts and separate process logs:

```bash
.venv/bin/python evaluation/run_video_bio_benchmark.py \
  --budget 10800 --workers 8 --receipt-dir /path/to/private/receipts
```

The runner creates a unique directory and records the exact command, Git revision
(and whether tracked files were dirty), native run ID, exit status, and timeout
for the dataset run and any infrastructure retries. A receipt establishes what
the runner invoked, not whether the agent passed. Inspect the native result or
the benchmark summary for scores. Receipts exclude the environment, but process
logs can contain private task or provider data; review them before sharing.

Run a single task in a real sandbox:

```bash
.venv/bin/cb run tasks/video-bio/video-imagej-cell-count --runtime runc
```

### Desktop image on other runner hosts

Task loading defaults to `localhost:5000/lifesci-gui:1.6`. Hosts with a different accessible registry can set `LIFESCI_DESKTOP_IMAGE` before invoking `cb` or the evaluation runners:

```bash
LIFESCI_DESKTOP_IMAGE=registry.example.org/team/lifesci-gui:1.6 \
  .venv/bin/cb run tasks/video-bio/video-imagej-cell-count --runtime runc
```

Use a trusted mirror of the strict 1.6 image, preferably pinned with `@sha256:<digest>`. This option selects the image reference only; it does not build the image, change the GUI-only checks, or certify a different image as compatible.

## Version

**LifeScience-Med CUABench 1.0 (Initial Release)** — December 2026.
