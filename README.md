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

## GUI-first bioinformatics tasks (10 end-to-end, `tasks/gui-bio/`)

Ten research-grade bioinformatics tasks were rebuilt so that the **main workflow runs inside
scientific desktop GUI software** (ImageJ, PyMOL, IGV, GIMP, LibreOffice Calc/Writer/Impress),
with coding only as a supporting part. Each task has deterministic assets, an oracle, a
partial-credit checker and 5 offline contract tests (50 tests total).

| Slug | GUI software | Deliverables |
|---|---|---|
| imagej-nuclei-count | ImageJ | nuclei_results.csv, nuclei_overlay.png, summary.json |
| imagej-western-blot | ImageJ + LibreOffice Calc | blot_quant.csv, blot_chart.ods, summary.json |
| pymol-6lu7-pocket | PyMOL | pocket_residues.csv, pocket.png, pocket.pse, summary.json |
| pymol-tp53-hotspots | PyMOL | hotspots.csv, hotspot_map.png, hotspot_map.pse, summary.json |
| igv-lead-snp-review | IGV | lead_snp.json, igv_review.png, igv_session.xml |
| gimp-figure-panel | GIMP | figure_panel.xcf, figure_panel.png, panel_report.json |
| calc-target-prioritization | LibreOffice Calc | target_ranking.csv, target_dashboard.ods, shortlist.json |
| calc-clinical-survival-report | LibreOffice Calc + Writer | km_curve.csv, km_summary.json, subgroup_response.csv, clinical_report.ods, clinical_report.odt |
| calc-drug-admet-dashboard | LibreOffice Calc | drug_profile.csv, repurposing_candidates.csv, admet_dashboard.ods, summary.json |
| impress-study-deck | LibreOffice Impress | study_deck.odp |

These tasks run on a custom image `localhost:5000/lifesci-gui:1.1` (built from
`images/lifesci-gui/Dockerfile` on top of `ghcr.io/trycua/linux:24.04` with PyMOL 2.5.0,
ImageJ 1.54g, IGV 2.17.3, GIMP 2.10.36, LibreOffice 24.2, UGENE, XFCE/Xvfb). The image is
pushed to a local registry (`registry:2` on port 5000) because the sandbox has no network.
See `tasks/gui-bio/README.md` for the build commands, per-task deliverables and formulas.

Run: `.venv/bin/cb run tasks/gui-bio/<slug> --runtime runc`. All 10 oracles pass in the real
sandbox (`local-runc`, 17-80 s each, reward=1.0); results in
`evaluation/results/gui_bio_oracle.json`.


## Repo-grounded pilot tasks (3, `tasks/repo-bio/`)

Following the repo-grounded strategy (real public repositories with bundled data and
proven expected outputs, transformed into GUI + coding tasks), three pilot tasks were added.
Provenance (repo URL, pinned commit, license, source paths, expected origin) is recorded in
`manifests/repo_task_sources.json`; details in `tasks/repo-bio/README.md`.

| Slug | Source repo (pinned) | GUI / code | Deliverables |
|---|---|---|---|
| `imagej-cell-colony-count` | imagej/ImageJ (Public Domain) | ImageJ | colony_results.csv, colony_overlay.png, summary.json |
| `wfdb-ecg-100-summary` | MIT-LCP/wfdb-python (MIT) | wfdb + LibreOffice Calc | ecg_summary.json, rr_intervals.csv, ecg_plot.png, ecg_review.ods |
| `biopython-1a8o-structure-review` | biopython/biopython (Biopython/BSD) | Bio.PDB + PyMOL | structure_summary.json, residue_table.csv, structure.png, structure.pse |

These use `localhost:5000/lifesci-gui:1.2`, which adds pinned Python packages
(`numpy==2.2.6 pandas==2.2.3 scipy==1.15.3 scikit-learn==1.6.1 matplotlib==3.10.3
pillow==11.2.1 wfdb==6.3.0 biopython==1.88`) on top of the GUI image. All 3 oracles pass
in the real sandbox (reward=1.0, 20-23 s); results in `evaluation/results/repo_bio_oracle.json`.

## Demo videos

cua-bench does not record screen video, but every run stores per-step trajectory screenshots
(`trajs run dir/imgs/atif_*.png`). They were turned into annotated MP4s (1 s per step, bottom bar shows
the action, model, task and reward):

- `evaluation/videos/clinical_allergy_guard.mp4` — 14 frames / 14 s, cua-agent selects Azithromycin and submits
- `evaluation/videos/hello_v0.mp4` — 8 frames / 8 s, terminal via Ctrl+Alt+T + typed command
- `evaluation/videos/hello_v1.mp4` — 12 frames / 12 s, desktop clicks then typed command
- `evaluation/videos/repo_imagej_colony_cua_agent.mp4` — 60 frames / 48 s: cua-agent (deepseek-v4-1-flash-1214-261214) GUI attempt on the repo-grounded task `imagej-cell-colony-count` (opens ImageJ, loads Cell_Colony.jpg, converts 8-bit, sets Gaussian Blur sigma=1.5). The 60-step cap was reached before deliverables were saved (reward=0.0; a 140-step retry also hit MAX_STEPS_EXCEEDED). Recorded in `evaluation/results/cua_agent_repo_imagej.json`.


### Time-limited agent runs (3 hours, no practical step cap)

By default `cua-agent` in cua-bench 0.4.16 stops at `--max-steps` (default 100). For long
GUI workflows we added a wall-clock budget to the local cua-bench adapter
(`CUA_AGENT_TIME_LIMIT_S=10800` = 3 hours; `--max-steps 1000000` acts as unlimited). On timeout
the agent stops gracefully with `FailureMode.TIME_LIMIT_EXCEEDED` and evaluation still runs.
The adapter patch is saved at `evaluation/patches/cua_bench_time_limit.patch` and the launcher is
`evaluation/run_cua_agent_time_limited.sh`:

```bash
./evaluation/run_cua_agent_time_limited.sh tasks/repo-bio/imagej-cell-colony-count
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
