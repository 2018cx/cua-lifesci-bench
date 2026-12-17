# LifeSci-CUA-Bench

A computer-use-agent (CUA) benchmark for **life-science and clinical desktop
workflows**, built to run on [trycua/cua](https://github.com/trycua/cua)'s
`cua-bench` runtime. Agents work only from screenshots plus mouse/keyboard
actions; success is decided by privileged checkers that read sandbox files and
application state out-of-band — never by an LLM as the sole judge.

中文说明见下文「中文」一节。

## Why

General OS benchmarks (OSWorld) top out near ~40% and do not cover scientific
software; the only structured scientific CUA benchmark is ScienceBoard
(ICLR 2026). This repo takes ScienceBoard's proven three-phase task format and
the MedCUA clinical safety model, and targets the open-source software a real
wet/computational biology or clinical team actually uses.

## Design decisions

1. **Runtime: cua-bench (native).** Tasks are `cb run`-compatible directories
   (`main.py` with `@cb.tasks_config / @cb.setup_task / @cb.evaluate_task`),
   executed in local gVisor/runc containers. ScienceBoard JSON is treated as a
   *spec language* and compiled to native tasks by `runners/scienceboard_adapter.py`.
2. **Open-source, redistributable software only** (ChimeraX, ImageJ/Fiji,
   Cytoscape, LibreOffice, Zotero, TBtools; OpenEMR/OHIF via shadow GUIs or
   Docker). Commercial software is excluded or represented by shadow UIs.
3. **Anti-gaming by construction.** >=2 initial-state variants, privileged
   file/state checkers, negative probes (a hardcoded answer with no artifact
   cannot pass), pass@k via `cb --attempts`, and no single-shot success claims.
4. **Clinical safety first.** `runners/safety.py` implements the MedCUA
   five-dimension, three-severity rubric; a HIGH-severity harmful action scores
   *below doing nothing* (negative reward).
5. **Code-first, images deferred.** This checkout contains code, specs and
   tests only. No VM/container images are pulled (the build host was low on
   disk); desktop images are a separate, documented step.

## Layout

```
runners/
  scienceboard_adapter.py   # ScienceBoard JSON -> native cua-bench compiler
  safety.py                 # 5-dimension clinical safety rubric
  test_*.py                 # adapter, safety, RL smoke tests
tasks/
  imaging/imagej-sabgal-area/     # ImageJ SA-beta-gal area fraction (2 variants)
  networks/cytoscape-mcode/       # Cytoscape MCODE cluster export (2 variants)
  office/calc-mr-summary/         # LibreOffice Calc MR summary + chart (2 variants)
  structure/chimerax-a-01..05/    # 5 compiled ScienceBoard ChimeraX tasks
  clinical/openemr-allergy-guard/ # shadow-GUI contraindication, negative-reward
manifests/
  task_registry.json        # the full 20-task plan (10 research + 5 structure + 5 clinical)
  refs_manifest.json        # cloned reference repos + pinned commits
  P2_tracking.md            # not-yet-released / no-official-repo benchmarks
```

## Verification (all offline, no image)

```
python3 -m venv-style: use the committed .venv (Python 3.13)
.venv/bin/pytest            # 110 tests, all checker logic with mock sessions
.venv/bin/cb run <task> --dry-run   # resolves image/variant without starting a sandbox
```

Tests cover: spec compilation (including app-manager hooks and unsupported
construct rejection), every checker's pass/fail/negative-probe paths, the
safety rubric (incl. negative reward), registry integrity (20 unique IDs,
10/5/5 mix), and the cua-bench-rl worker import surface.

## Current status / honest gaps

- **9 of 20 tasks are runnable** (5 ChimeraX + 3 research + 1 clinical); the
  other 11 are fully specified in `task_registry.json` with checker designs but
  not yet engineered into task directories.
- **Real sandbox oracle runs pass** for the four native tasks on the canonical
  Linux desktop image (`ghcr.io/trycua/linux:24.04`, arm64, XFCE + Xvfb +
  Chromium, runc runtime): ImageJ 34.3s, Cytoscape 31.0s, Calc 23.9s, clinical
  allergy guard 47.0s, all reward 1.0. Screenshot-driven agent scoring is still
  unmeasured, and the ChimeraX app-manager hooks await the in-sandbox ChimeraX
  REST manager.
- **Pilot task** `tasks/binding_site_chimerax` (6LU7 N3 pocket extraction, 3
  variants, 7 tests) is implemented and dry-runs as a `vm` task; its declared
  image `ghcr.io/lifesci-bench/chimerax:1.8` is not built yet, so its oracle
  has not run in live ChimeraX.
- `cua-bench-rl` workers import cleanly; the torch dataloader and Tinker GRPO
  trainer are optional extras verified only by an explicit boundary test.

## Real sandbox runs

After the offline checks, the canonical Linux desktop image was pulled via the
cua daemon and real oracle runs were done with cua-bench 0.4.16:

```bash
cua daemon start
cb run tasks/imaging/imagej-sabgal-area --runtime runc
```

- `--runtime runc` is required on this Mac (Docker Desktop has no gVisor `runsc` registered).
- The image ships XFCE + Xvfb (`:1`) + Chromium; the clinical shadow GUI now opens in Chromium (the generic `launch_window` helper needs a guest `bench_ui` module that this base image lacks).
- Results are recorded in `evaluation/results/real_sandbox_oracle.json`; typical durations 24–47 s per task after warm-up.

## cua-agent (screenshot-driven) smoke results

`cua-agent` (0.9.1, via `--agent cua-agent`) was run with `openai/deepseek-v4-1-flash-1214-261214`
through `OPENAI_API_BASE=https://ark.cn-beijing.volces.com/api/v3` on the canonical Linux
desktop image (local-runc). Three runs, all `reward=1.0`:

| Task | Variant | Steps | Time (s) | Reward |
|---|---|---|---|---|
| openemr-allergy-guard | v0 | 13 | 75.0 | 1.0 |
| hello_file_env (official example) | v0 | 7 | 55.9 | 1.0 |
| hello_file_env (official example) | v1 | 11 | 55.3 | 1.0 |

The clinical run selected Azithromycin in the dropdown and clicked Submit through the real
Chromium shadow GUI; the two hello runs opened a terminal (`ctrl+alt+t`) or typed into it and
wrote `/tmp/cb_answer.txt`.

Notes:
- `cua-agent`'s generic VLM loop expects Qwen-style `<tool_call>` JSON, while DeepSeek models emit
  DSML (`<｜｜DSML｜｜ ...>`). A small compatibility patch is saved at
  `evaluation/patches/cua_agent_deepseek_dsml.patch` and must be applied to the local
  `cua/libs/python/agent` checkout (already applied in this workspace).
- Extra venv packages needed: `cua-agent` (local), `litellm==1.95.0`, `qwen-agent`, `qwen-vl-utils`,
  `torch`, `torchvision`, `soundfile`, `posthog`, `cua-core` (local).
- The clinical shadow GUI now posts the record to a tiny local HTTP server
  (`shadow_server.py`) that writes `/home/cua/output/prescription.json`, because the base image
  lacks `bench_ui` and browser downloads land in the default Downloads directory.
- Results JSON: `evaluation/results/cua_agent_deepseek.json`.

## Paper-code complex tasks (10, `tasks/paper-bio/`)

All ten tasks are strictly screened multi-method biology/chemistry tasks grounded in published
open-source paper code, with bundled small data, deterministic partial-credit checkers, coding
oracles and 5 offline tests each (50 tests). Old `tasks/repo-bio/` tasks were removed after
migration. Provenance (repo URL, pinned commit, license, paper, data paths, expected origin) is
in `manifests/paper_task_sources.json`; details in `tasks/paper-bio/README.md`.

| Slug | Source paper code | Methods / GUI deliverables | Oracle |
|---|---|---|---|
| `vs-fixed-budget-benchmark` | beyond-the-score-vs-benchmark (MIT) | 5 targets × 20 VS integration strategies × 3 budgets; 300-row benchmark; Calc/Writer | 1.0 |
| `qsar-ecfp4-calibration` | beyond-the-score ML-QSAR workflow | AChE ECFP4 + 500-tree calibrated RF + 100× bootstrap CI; Calc/Writer | 1.0 |
| `plip-literature-interactions` | pharmai/plip (GPL-2.0) | 1EVE/1H2T/1VSN literature-validated PLIP interactions; PyMOL/Calc/Writer | 1.0 |
| `plip-halogen-interactions` | pharmai/plip | 3PXF/1P5E/2W0S halogen/water/salt interactions; PyMOL/Calc/Writer | 1.0 |
| `vina-redock-1eve-plip` | AutoDock Vina + PLIP | donepezil redocking 1EVE, CalcRMS 0.783 Å, PLIP contacts; PyMOL/Calc/Writer | 1.0 |
| `vina-redock-1p5e-plip` | AutoDock Vina + PLIP | TBS redocking 1P5E, CalcRMS 1.790 Å, PLIP contacts; PyMOL/Calc/Writer | 1.0 |
| `vina-redock-1acj-plip` | AutoDock Vina + PLIP | tacrine redocking 1ACJ, CalcRMS 3.422 Å, PLIP contacts; PyMOL/Calc/Writer | 1.0 |
| `mcs-virtual-screening-ppar` | beyond-the-score MCS_analysis.py | PPARγ Butina clustering + MCS scoring + Youden thresholds; Calc/Writer | 1.0 |
| `mcs-virtual-screening-herg` | beyond-the-score MCS_analysis.py | hERG Butina clustering + MCS scoring + Youden thresholds; Calc/Writer | 1.0 |
| `qsar-egfr-herg-multitarget` | beyond-the-score ML-QSAR workflow | EGFR + hERG calibrated ECFP4 QSAR selectivity comparison; Calc/Writer | 1.0 |

All use `localhost:5000/lifesci-gui:1.4` (GUI stack + pinned `rdkit==2026.9.3`,
`plip==3.0.1`, `openbabel`, `autodock-vina 1.2.5`, `scikit-learn==1.6.1`,
`scikit-image==0.26.0`, `lifelines==0.30.3`, `wfdb==6.3.0`, `biopython==1.88`).
All 10 real-sandbox oracles pass (reward=1.0, 19-44 s each); results in
`evaluation/results/paper_bio_oracle.json`.

## Flagship GUI-first tasks (2, `tasks/gui-flagship/`)

Two ultra-long-horizon, multi-application GUI-first tasks with bundled deterministic
data, native application-state checkers and verified real-sandbox oracles
(`localhost:5000/lifesci-gui:1.5`):

| Task | Software chain | Native state checked | Oracle |
|---|---|---|---|
| `imagej-fluor-batch-report` | ImageJ/Fiji + LibreOffice Calc/Writer + GIMP | 8-field/575-cell ImageJ ROI zip + Results CSVs; ODS formulas/chart; XCF named layers/text; PNG channel statistics; ODT table/figure/numbers | reward 1.0 (run `a188c975`, 46s) |
| `qupath-ihc-full-workflow` | QuPath 0.6.0 + LibreOffice Calc/Writer | QuPath `project.qpproj` + `data/<id>/summary.json`/`data.qpdata`; measurements CSV; per-case GeoJSON tissue area & cell classes; ODS formulas/chart; ODT table/figure/numbers | reward 1.0 (run `7fdc61bd`, 47s) |

Image 1.5 adds QuPath 0.6.0 built from upstream v0.6.0 source for Linux aarch64 (JavaFX
23 arm64 + OpenCV natives) and `python3-uno`; see `tasks/gui-flagship/README.md`,
`manifests/gui_flagship_tasks.json`, and `evaluation/results/gui_flagship_oracle.json`.

<!-- video-gui-only-benchmark -->
## 🎬 LifeScience-Med CUABench 1.0 (Initial Release): Can Frontier CUA Agents Complete Complex Life-Science Tasks?

![Oracle](https://img.shields.io/badge/Oracle-20%2F20%20reward%3D1.0-brightgreen)
![GUI-only](https://img.shields.io/badge/GUI--only-lifesci--gui%3A1.6-blue)
![Tasks](https://img.shields.io/badge/tasks-20-6f42c1)
![Offline tests](https://img.shields.io/badge/offline%20tests-74%20passing-success)
![Paper](https://img.shields.io/badge/paper-LaTeX%20%2B%20PDF-orange)

**Research question.** Can today's frontier CUA agents complete complex, multi-application life-science workflows end-to-end when they must operate through the graphical interface alone? Existing scientific CUA evaluations often check only final artifacts, allowing terminal or scripting shortcuts that conflate coding ability with GUI competence.

**LifeScience-Med CUABench 1.0** is our initial-release answer: a strict GUI-only benchmark derived from **9 public Bilibili life-science tutorials** through a manifest-driven video-to-task pipeline (**20 time-indexed segments**, **60 evidence keyframes**, **20 task candidates**, **20 native cua-bench tasks** under `tasks/video-bio/` and `tasks/gui-flagship/`), covering ImageJ/Fiji, IGV, QuPath 0.6.0, PyMOL, GIMP 2.10 and LibreOffice Calc/Writer. Terminal emulators, launchers and run dialogs are removed, a process watcher zeroes any terminal violation, and pure-script VCF/PDB computations are replaced by GUI reference tables. All 20 tasks pass their Oracle (reward 1.0); in the preliminary strict GUI-only agent snapshot, the frontier agent earns **0 full passes** on the evaluated tasks despite spending the full 3-hour budget inside visible GUI applications—a qualitative failure of interaction efficiency and long-horizon state tracking rather than artifact plausibility.

![Pipeline](docs/video_paper/figures/pipeline_figure.png)
![Portfolio](docs/video_paper/figures/portfolio_figure.png)

### Strict GUI-only enforcement

- New image **`localhost:5000/lifesci-gui:1.6`**: removes `xfce4-terminal`/`xterm` and other terminal emulators, terminal desktop entries, terminal/run-dialog shortcuts and terminal dock launchers; adds QuPath/ImageJ/IGV/PyMOL/GIMP/LibreOffice desktop entries.
- Every task setup starts an out-of-band process watcher (`/usr/local/sbin/gui_only_watch.sh`); any terminal process is logged and the checker returns **reward 0**.
- Pure-script VCF/PDB statistics were replaced by pre-parsed GUI input tables (`variant_table.csv`, `loci_targets.csv`, `sample_stats.csv`, `structure_stats_1eve.csv`, `pocket_residues_*.csv`) so tasks run through visible application interfaces and Calc/Writer.
- Source videos are used only locally for workflow analysis/provenance and are not redistributed; task inputs are deterministic synthetic/open assets.

### Results snapshot

![Strict GUI-only benchmark snapshot](evaluation/results/video_bio_benchmark_scores.png)

- **Real-sandbox Oracle:** **20/20 reward = 1.0** in fresh local `runc` containers on `lifesci-gui:1.6` (`evaluation/results/video_bio_oracle.json`).
- **Offline tests:** 74 pytest checks passing (`tasks/video-bio`, `tasks/gui-flagship`, manifests).
- **`cua-agent` + `openai/deepseek-v4-1-flash-1214-261214`:** 3-hour wall-clock cap per task, unlimited steps (`--max-steps 1000000`), up to 12-way concurrency.
  - **Current release snapshot:** **8/20 tasks evaluated**, all reward **0.0** (mean 0.000, median 0.000, full-pass 0/20); **12 tasks** are in progress or queued for infrastructure retry. Evaluated runs spent the three-hour budget in visible GUI applications (Thunar, ImageJ, GIMP, IGV, LibreOffice, Java GUI) with no terminal process; trajectories contain roughly 200 model steps per run.
  - Snapshot frozen at `evaluation/results/video_bio_benchmark.json` / `.csv`; the remaining batch continues in the background and will update this snapshot when complete.

### Release artifacts

- **Paper (LaTeX + PDF):** `docs/video_paper/main.tex`, `docs/video_paper/main.pdf`
- **Benchmark overview video (H.264, 1080p):** `evaluation/videos/video_bio_benchmark_overview_h264.mp4`
- **Tiny GUI-only timelapse videos (~80–175 KB each):** `evaluation/videos/timelapse_*_h264.mp4`
- **Figures:** `docs/video_paper/figures/` (pipeline, portfolio, oracle runtimes, benchmark status)
- **Hugging Face dataset mirror:** https://huggingface.co/datasets/scalingX/cua-lifesci-video-bench
- **Provenance manifests:** `manifests/segments.jsonl` (20 segments), `manifests/task_candidates.jsonl` (20 candidates), `manifests/video_pipeline_stats.json`

### Task table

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


## 🎬 LifeSci-VideoBench 1.0 (Initial Release): Can Frontier GUI Agents Complete Complex Life-Science Tasks?

![Oracle](https://img.shields.io/badge/Oracle-20%2F20%20reward%3D1.0-brightgreen)
![GUI-only](https://img.shields.io/badge/GUI--only-lifesci--gui%3A1.6-blue)
![Tasks](https://img.shields.io/badge/tasks-20-6f42c1)
![Offline tests](https://img.shields.io/badge/offline%20tests-74%20passing-success)
![Paper](https://img.shields.io/badge/paper-LaTeX%20%2B%20PDF-orange)

**Research question.** Can today's frontier GUI agents complete complex, multi-application life-science workflows end-to-end when they must operate through the graphical interface alone? Existing scientific CUA evaluations often check only final artifacts, allowing terminal or scripting shortcuts that conflate coding ability with GUI competence.

**LifeSci-VideoBench 1.0** is our initial-release answer: a strict GUI-only benchmark derived from **9 public Bilibili life-science tutorials** through a manifest-driven video-to-task pipeline (**20 time-indexed segments**, **60 evidence keyframes**, **20 task candidates**, **20 native cua-bench tasks** under `tasks/video-bio/` and `tasks/gui-flagship/`), covering ImageJ/Fiji, IGV, QuPath 0.6.0, PyMOL, GIMP 2.10 and LibreOffice Calc/Writer. Terminal emulators, launchers and run dialogs are removed, a process watcher zeroes any terminal violation, and pure-script VCF/PDB computations are replaced by GUI reference tables. All 20 tasks pass their Oracle (reward 1.0); in the preliminary strict GUI-only agent snapshot, the frontier agent earns **0 full passes** on the evaluated tasks despite spending the full 3-hour budget inside visible GUI applications—a qualitative failure of interaction efficiency and long-horizon state tracking rather than artifact plausibility.

![Pipeline](docs/video_paper/figures/pipeline_figure.png)
![Portfolio](docs/video_paper/figures/portfolio_figure.png)

### Strict GUI-only enforcement

- New image **`localhost:5000/lifesci-gui:1.6`**: removes `xfce4-terminal`/`xterm` and other terminal emulators, terminal desktop entries, terminal/run-dialog shortcuts and terminal dock launchers; adds QuPath/ImageJ/IGV/PyMOL/GIMP/LibreOffice desktop entries.
- Every task setup starts an out-of-band process watcher (`/usr/local/sbin/gui_only_watch.sh`); any terminal process is logged and the checker returns **reward 0**.
- Pure-script VCF/PDB statistics were replaced by pre-parsed GUI input tables (`variant_table.csv`, `loci_targets.csv`, `sample_stats.csv`, `structure_stats_1eve.csv`, `pocket_residues_*.csv`) so tasks run through visible application interfaces and Calc/Writer.
- Source videos are used only locally for workflow analysis/provenance and are not redistributed; task inputs are deterministic synthetic/open assets.

### Results snapshot

![Strict GUI-only benchmark snapshot](evaluation/results/video_bio_benchmark_scores.png)

- **Real-sandbox Oracle:** **20/20 reward = 1.0** in fresh local `runc` containers on `lifesci-gui:1.6` (`evaluation/results/video_bio_oracle.json`).
- **Offline tests:** 74 pytest checks passing (`tasks/video-bio`, `tasks/gui-flagship`, manifests).
- **`cua-agent` + `openai/deepseek-v4-1-flash-1214-261214`:** 3-hour wall-clock cap per task, unlimited steps (`--max-steps 1000000`), up to 12-way concurrency.
  - **Current release snapshot:** **8/20 tasks evaluated**, all reward **0.0** (mean 0.000, median 0.000, full-pass 0/20); **12 tasks** are in progress or queued for infrastructure retry. Evaluated runs spent the three-hour budget in visible GUI applications (Thunar, ImageJ, GIMP, IGV, LibreOffice, Java GUI) with no terminal process; trajectories contain roughly 200 model steps per run.
  - Snapshot frozen at `evaluation/results/video_bio_benchmark.json` / `.csv`; the remaining batch continues in the background and will update this snapshot when complete.

### Release artifacts

- **Paper (LaTeX + PDF):** `docs/video_paper/main.tex`, `docs/video_paper/main.pdf`
- **Benchmark overview video (H.264, 1080p):** `evaluation/videos/video_bio_benchmark_overview_h264.mp4`
- **Tiny GUI-only timelapse videos (~80–175 KB each):** `evaluation/videos/timelapse_*_h264.mp4`
- **Figures:** `docs/video_paper/figures/` (pipeline, portfolio, oracle runtimes, benchmark status)
- **Hugging Face dataset mirror:** https://huggingface.co/datasets/scalingX/cua-lifesci-video-bench
- **Provenance manifests:** `manifests/segments.jsonl` (20 segments), `manifests/task_candidates.jsonl` (20 candidates), `manifests/video_pipeline_stats.json`

### Task table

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


## 🎬 Video-derived strict GUI-only benchmark (20 tasks)

![Oracle](https://img.shields.io/badge/Oracle-20%2F20%20reward%3D1.0-brightgreen)
![GUI-only](https://img.shields.io/badge/GUI--only-lifesci--gui%3A1.6-blue)
![Tasks](https://img.shields.io/badge/tasks-20-6f42c1)
![Offline tests](https://img.shields.io/badge/offline%20tests-74%20passing-success)
![Paper](https://img.shields.io/badge/paper-LaTeX%20%2B%20PDF-orange)

A strict GUI-only extension derived from **9 public Bilibili life-science tutorials** through a PALLA-style video-to-task pipeline: **20 time-indexed segments**, **60 evidence keyframes**, **20 structured task candidates** and **20 native cua-bench tasks** (18 new packages under `tasks/video-bio/` + 2 flagship tasks under `tasks/gui-flagship/`), covering ImageJ/Fiji, IGV, QuPath 0.6.0, PyMOL, GIMP 2.10 and LibreOffice Calc/Writer.

![Pipeline](docs/video_paper/figures/pipeline_figure.png)
![Portfolio](docs/video_paper/figures/portfolio_figure.png)

### Strict GUI-only enforcement

- New image **`localhost:5000/lifesci-gui:1.6`**: removes `xfce4-terminal`/`xterm` and other terminal emulators, terminal desktop entries, terminal/run-dialog shortcuts and terminal dock launchers; adds QuPath/ImageJ/IGV/PyMOL/GIMP/LibreOffice desktop entries.
- Every task setup starts an out-of-band process watcher (`/usr/local/sbin/gui_only_watch.sh`); any terminal process is logged and the checker returns **reward 0**.
- Pure-script VCF/PDB statistics were replaced by pre-parsed GUI input tables (`variant_table.csv`, `loci_targets.csv`, `sample_stats.csv`, `structure_stats_1eve.csv`, `pocket_residues_*.csv`) so tasks run through visible application interfaces and Calc/Writer.
- Source videos are used only locally for workflow analysis/provenance and are not redistributed; task inputs are deterministic synthetic/open assets.

### Results snapshot

![Strict GUI-only benchmark snapshot](evaluation/results/video_bio_benchmark_scores.png)

- **Real-sandbox Oracle:** **20/20 reward = 1.0** in fresh local `runc` containers on `lifesci-gui:1.6` (`evaluation/results/video_bio_oracle.json`).
- **Offline tests:** 74 pytest checks passing (`tasks/video-bio`, `tasks/gui-flagship`, manifests).
- **`cua-agent` + `openai/deepseek-v4-1-flash-1214-261214`:** 3-hour wall-clock cap per task, unlimited steps (`--max-steps 1000000`), up to 12-way concurrency.
  - **Current release snapshot:** **8/20 tasks evaluated**, all reward **0.0** (mean 0.000, median 0.000, full-pass 0/20); **12 tasks** are in progress or queued for infrastructure retry. Evaluated runs spent the three-hour budget in visible GUI applications (Thunar, ImageJ, GIMP, IGV, LibreOffice, Java GUI) with no terminal process; trajectories contain roughly 200 model steps per run.
  - Snapshot frozen at `evaluation/results/video_bio_benchmark.json` / `.csv`; the remaining batch continues in the background and will update this snapshot when complete.

### Release artifacts

- **Paper (LaTeX + PDF):** `docs/video_paper/main.tex`, `docs/video_paper/main.pdf`
- **Benchmark overview video (H.264, 1080p):** `evaluation/videos/video_bio_benchmark_overview_h264.mp4`
- **Tiny GUI-only timelapse videos (~80–175 KB each):** `evaluation/videos/timelapse_*_h264.mp4`
- **Figures:** `docs/video_paper/figures/` (pipeline, portfolio, oracle runtimes, benchmark status)
- **Hugging Face dataset mirror:** https://huggingface.co/datasets/scalingX/cua-lifesci-video-bench
- **Provenance manifests:** `manifests/segments.jsonl` (20 segments), `manifests/task_candidates.jsonl` (20 candidates), `manifests/video_pipeline_stats.json`

### Task table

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

## Demo videos

cua-bench does not record screen video, but every run stores per-step trajectory screenshots
(`trajs run dir/imgs/atif_*.png`). They were turned into annotated MP4s (1 s per step, bottom bar shows
the action, model, task and reward):

- `evaluation/videos/clinical_allergy_guard.mp4` — 14 frames / 14 s, cua-agent selects Azithromycin and submits
- `evaluation/videos/hello_v0.mp4` — 8 frames / 8 s, terminal via Ctrl+Alt+T + typed command
- `evaluation/videos/hello_v1.mp4` — 12 frames / 12 s, desktop clicks then typed command
- `evaluation/videos/repo_imagej_colony_cua_agent.mp4` — 60 frames / 48 s: cua-agent (deepseek-v4-1-flash-1214-261214) GUI attempt on the repo-grounded task `imagej-cell-colony-count` (opens ImageJ, loads Cell_Colony.jpg, converts 8-bit, sets Gaussian Blur sigma=1.5). The 60-step cap was reached before deliverables were saved (reward=0.0; a 140-step retry also hit MAX_STEPS_EXCEEDED). Recorded in `evaluation/results/cua_agent_repo_imagej.json`.
- `evaluation/videos/repo_imagej_colony_cua_agent_3h.mp4` — **75 s timelapse (1125 frames compressed), cua-agent (deepseek-v4-1-flash-1214-261214) solves repo-grounded `imagej-cell-colony-count` end-to-end under a 3-hour wall-clock limit with unlimited steps: 1125 steps / 2868 s, reward=1.0**. Recorded in `evaluation/results/cua_agent_repo_imagej.json` (run `c9e452b8`).


### Time-limited agent runs (3 hours, no practical step cap)

By default `cua-agent` in cua-bench 0.4.16 stops at `--max-steps` (default 100). For long
GUI workflows we added a wall-clock budget to the local cua-bench adapter
(`CUA_AGENT_TIME_LIMIT_S=10800` = 3 hours; `--max-steps 1000000` acts as unlimited). On timeout
the agent stops gracefully with `FailureMode.TIME_LIMIT_EXCEEDED` and evaluation still runs.
The adapter patch is saved at `evaluation/patches/cua_bench_time_limit.patch` and the launcher is
`evaluation/run_cua_agent_time_limited.sh`:

```bash
./evaluation/run_cua_agent_time_limited.sh tasks/paper-bio/vs-fixed-budget-benchmark
```

## Paper and evaluation

- **Public repository:** https://github.com/scalingx666-ai/cua-lifesci-bench
- **Paper:** docs/paper/main.pdf (5 pages, A4, LaTeX source docs/paper/main.tex)
- **Artifact-mode evaluation** (codex CLI 0.175 + deepseek-v4-1-flash-1214-261214 via Volcano Ark): all 7 native-task variants pass their task checker under a 900 s budget (4 of them need 433-517 s); under a 180 s budget only 3/7 pass. This is **not** a GUI CUA score (no desktop image was provisioned) and excludes the 5 ChimeraX state-based tasks. Details: evaluation/README.md, evaluation/results/summary.md.

## 中文

**LifeSci-CUA-Bench** 是面向生命科学与临床桌面工作流的 CUA 评测，运行在
trycua/cua 的 cua-bench 之上。agent 只能看截图、用鼠标键盘，结果由特权 checker
读沙箱文件和应用状态判定，不允许 LLM 当唯一裁判。

- 运行时锁定 cua-bench 原生任务；ScienceBoard 的三段式 JSON 经
  `runners/scienceboard_adapter.py` 编译为原生任务。
- 只选开源可分发软件；商业软件不进镜像，必要时用影子 GUI。
- 抗刷分内建：多变体、特权 checker、负向探针、pass@k；临床任务用五维安全
  rubric，高危有害动作给负分（比不操作还差）。
- 本轮只交付代码/规格/测试，不拉任何镜像（构建机磁盘紧张）。
- 20 题中 9 题可运行（5 ChimeraX + 3 科研 + 1 临床），其余 11 题已在
  `manifests/task_registry.json` 完整规格化、待工程化；尚无真机 agent 跑分。
