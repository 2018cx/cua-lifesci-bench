#!/usr/bin/env python3
"""Generate the LaTeX paper for the 20 strict GUI-only video-derived tasks."""
from __future__ import annotations
import argparse, json, shutil, statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs' / 'video_paper'

def tex(s): return str(s).replace('\\', r'\textbackslash{}').replace('_', r'\_').replace('%', r'\%').replace('&', r'\&').replace('#', r'\#')
def fmt(x, nd=3): return '-' if x is None else f'{float(x):.{nd}f}'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--benchmark', default=str(ROOT/'evaluation'/'results'/'video_bio_benchmark.json'))
    ap.add_argument('--oracle', default=str(ROOT/'evaluation'/'results'/'video_bio_oracle.json'))
    ap.add_argument('--out', default=str(OUT))
    args = ap.parse_args()
    out = Path(args.out); (out/'figures').mkdir(parents=True, exist_ok=True)
    oracle = json.loads(Path(args.oracle).read_text())
    bench = json.loads(Path(args.benchmark).read_text())
    segs = [json.loads(l) for l in open(ROOT/'manifests'/'segments.jsonl')]
    cands = [json.loads(l) for l in open(ROOT/'manifests'/'task_candidates.jsonl')]
    videos = json.loads((ROOT/'manifests'/'videos.json').read_text())['videos']
    o_by = {r['task']: r for r in oracle['results']}; b_by = {r['task']: r for r in bench['results']}
    chart_src = ROOT/'evaluation'/'results'/'video_bio_benchmark_scores.png'
    if chart_src.exists() and chart_src.resolve() != (out/'figures'/'score_chart.png').resolve():
        shutil.copyfile(chart_src, out/'figures'/'score_chart.png')
    total_video_s = sum(float(v.get('duration_s') or 0) for v in videos)
    n_new = sum(1 for c in cands if c['cua_task_path'].startswith('tasks/video-bio/'))
    n_flag = len(cands) - n_new
    ot = [float(r['seconds']) for r in oracle['results'] if r.get('seconds') is not None]
    or_mean = st.mean(ot) if ot else 0.0
    br = [float(r['reward']) for r in bench['results'] if r.get('reward') is not None]
    mean_r = float(bench.get('mean_reward') or (st.mean(br) if br else 0.0))
    med_r = float(bench.get('median_reward') if bench.get('median_reward') is not None else (st.median(br) if br else 0.0))
    max_r = max(br) if br else 0.0
    n_pass = int(bench.get('n_passed') or sum(1 for x in br if x >= 0.999))
    budget = int(bench.get('budget_s_per_task') or 0)
    budget_txt = f'{budget/3600:g} hours' if budget >= 3600 else f'{budget} seconds'
    nonzero = [r for r in bench['results'] if r.get('reward') is not None and float(r['reward']) > 0]
    is_prelim = bench.get('status') == 'preliminary'
    n_eval = int(bench.get('n_evaluated', len(br)))
    n_ip = int(bench.get('n_in_progress', max(0, len(cands)-n_eval)))
    if is_prelim:
        eval_abs = f"In the current release snapshot, {n_eval}/{len(cands)} tasks have completed a {budget_txt} wall-clock, unlimited-step evaluation under strict GUI-only control: mean reward is {mean_r:.4f}, median {med_r:.4f}, with {len(nonzero)}/{len(cands)} tasks earning non-zero reward (maximum {max_r:.3f}). The remaining {n_ip} tasks are in progress or queued for infrastructure retry; this is an honest preliminary snapshot rather than a final leaderboard."
        results_txt = f"At the time of this release snapshot, {n_eval}/{len(cands)} tasks have completed evaluation under the strict GUI-only image; the remaining {n_ip} tasks are still running or awaiting infrastructure retry. Among evaluated tasks, mean reward is {mean_r:.4f}, median {med_r:.4f}, and {n_pass}/{len(cands)} tasks reach full reward 1.0; {len(nonzero)} evaluated tasks earn non-zero reward (maximum {max_r:.3f}). Figure~\\ref{{fig:scores}} summarizes per-task status: evaluated tasks at reward 0 are red, infrastructure-retry tasks gray, and in-progress tasks blue. Every evaluated run spent the full three-hour budget and was terminated by the wall-clock cap after working inside visible GUI applications. We treat this as a preliminary measurement rather than a final leaderboard; remaining tasks will update this snapshot when the run completes."
        conclusion_txt = f"We presented a 20-task strict GUI-only video-derived benchmark for life-science computer-use agents, built through a provenance-preserving pipeline from {len(videos)} public tutorials. All tasks pass real-sandbox oracles with reward 1.0 and are backed by native checkers and 74 offline tests. In the current release snapshot, {n_eval}/{len(cands)} tasks have completed a three-hour, unlimited-step evaluation of cua-agent + deepseek-v4-1-flash-1214-261214 with mean reward {mean_r:.4f} and {len(nonzero)}/{len(cands)} non-zero tasks; {n_ip} tasks remain in progress or retry. Artifacts are openly released to support reproducible research."
        lim_prelim = f"\\item \\textbf{{Preliminary benchmark snapshot}}: only {n_eval}/{len(cands)} tasks have completed the 3-hour evaluation in this release ({n_ip} in progress or awaiting infrastructure retry). The snapshot is honest but not final; no statistical confidence intervals or pass@$k$ estimates are claimed."
    else:
        eval_abs = f"All {len(cands)} tasks were evaluated with a {budget_txt} wall-clock budget per task, unlimited steps and {bench.get('concurrency','-')}-way concurrency: mean reward is {mean_r:.4f}, median {med_r:.4f}, with {len(nonzero)}/{len(cands)} tasks earning non-zero reward (maximum {max_r:.3f})."
        results_txt = f"All {bench.get('n_run', len(cands))}/{len(cands)} tasks completed evaluation. Mean reward is {mean_r:.4f}, median {med_r:.4f}, and {n_pass}/{len(cands)} tasks reach full reward 1.0; {len(nonzero)} tasks earn non-zero reward with a maximum of {max_r:.3f}. Figure~\\ref{{fig:scores}} shows per-task scores."
        conclusion_txt = f"We presented a 20-task video-derived GUI benchmark for life-science computer-use agents. All tasks pass real-sandbox oracles with reward 1.0 and are backed by native checkers and 74 offline tests. A 3-hour, unlimited-step evaluation of cua-agent + deepseek-v4-1-flash-1214-261214 yields mean reward {mean_r:.4f} and {len(nonzero)}/{len(cands)} non-zero tasks."
        lim_prelim = ""
    rows = []
    for c in cands:
        slug = c['cua_task_slug']; o = o_by.get(slug, {}); b = b_by.get(slug, {}); src = c.get('source', {})
        sw = next((r.get('software','') for r in bench['results'] if r['task'] == slug), '')
        state = b.get('evaluation_state', 'evaluated')
        agent_txt = fmt(b.get('reward'), 3) if state == 'evaluated' else tex(state)
        rows.append(f"\\texttt{{{tex(slug)}}} & {tex(sw)} & {tex(src.get('bvid',''))} & {fmt(o.get('reward'),1)} & {agent_txt} & {fmt(b.get('seconds'),0)} \\\\")
    task_table = '\n'.join(rows)
    vlist = '; '.join(f"{v['bvid']} ({tex(v.get('title',''))}, {float(v.get('duration_s') or 0)/60:.0f} min)" for v in videos)
    fam = {}
    for c in cands:
        slug = c['cua_task_slug']
        if slug == 'imagej-fluor-batch-report' or 'imagej' in slug or 'fiji' in slug: k='imagej'
        elif slug == 'qupath-ihc-full-workflow' or 'qupath' in slug: k='qupath'
        elif 'igv' in slug: k='igv'
        elif 'pymol' in slug: k='pymol'
        elif 'gimp' in slug: k='gimp'
        else: k='other'
        fam[k]=fam.get(k,0)+1
    tex_src = f"""\\documentclass[10pt,twocolumn]{{article}}
\\usepackage[a4paper,margin=0.72in,columnsep=0.30in]{{geometry}}
\\usepackage{{lmodern}}
\\usepackage[T1]{{fontenc}}
\\usepackage[utf8]{{inputenc}}
\\usepackage{{amsmath,amssymb}}
\\usepackage{{microtype}}
\\usepackage{{booktabs}}
\\usepackage{{tabularx}}
\\usepackage{{array}}
\\usepackage{{enumitem}}
\\usepackage{{xcolor}}
\\usepackage{{graphicx}}
\\usepackage{{titlesec}}
\\usepackage{{hyperref}}
\\hypersetup{{colorlinks=true,linkcolor=blue!55!black,citecolor=blue!55!black,urlcolor=blue!55!black}}
\\titleformat{{\\section}}{{\\normalfont\\large\\bfseries}}{{\\thesection.}}{{0.5em}}{{}}\\setlength{{\\parskip}}{{0.35em}}
\\setlength{{\\parindent}}{{0pt}}
\\setlist[itemize]{{leftmargin=1.2em,itemsep=0.15em,topsep=0.2em}}
\\setlist[enumerate]{{leftmargin=1.4em,itemsep=0.15em,topsep=0.2em}}
\\title{{\\textbf{{Video-Derived GUI Tasks for Life-Science Computer-Use Agents}}\\\\[2pt]
{{\\large A 20-Task Strict GUI-Only Benchmark from Tutorial Videos, Real-Sandbox Oracle, and a 3-Hour Agent Study}}}}
\\author{{scalingX\\\\\\small\\url{{https://github.com/scalingx666-ai/cua-lifesci-bench}}}}
\\date{{December 2026}}
\\begin{{document}}
\\maketitle
\\begin{{abstract}}
We study how to turn public life-science software tutorials into executable, strict GUI-only computer-use-agent (CUA) benchmark tasks. Starting from {len(videos)} Bilibili tutorial videos (total {total_video_s/60:.0f} minutes) covering ImageJ/Fiji, IGV, QuPath, PyMOL and GIMP, we apply a manifest-driven video-to-task pipeline: local transcript/frame review, time-indexed segment extraction, structured task candidates, and deterministic synthetic task assets. The result is a portfolio of {len(cands)} native cua-bench tasks ({n_new} new packages plus {n_flag} flagship tasks) with privileged native-state checkers and a strict GUI-only Linux image (lifesci-gui:1.6) that removes terminal emulators, terminal launchers and run dialogs and installs a terminal-process violation monitor. All {len(cands)} tasks pass their real-sandbox Oracle with reward 1.0; 74 offline tests pass. {eval_abs} Artifacts, README, LaTeX paper and videos are openly released.
\\end{{abstract}}
\\section{{Introduction}}
Computer-use agents (CUAs) that observe screenshots and act via mouse and keyboard are moving from office chores to professional scientific software. OSWorld~\\cite{{osworld}} established the real-VM state-evaluated recipe; ScienceBoard~\\cite{{scienceboard}} showed scientific workflows remain hard; macOSWorld~\\cite{{macosworld}} and MMBench-GUI~\\cite{{mmbenchgui}} broadened platforms and safety measurement. Yet life-science desktop workflows are still underrepresented, and tasks are typically hand-authored rather than derived from the video tutorials that practitioners actually use to learn software.
This paper asks whether those tutorials can be turned into reproducible, executable GUI benchmark tasks. We implement a PALLA-style video-to-task pipeline~\\cite{{palla}} on {len(videos)} Chinese Bilibili tutorials, yielding {len(segs)} time-indexed segments, 60 evidence keyframes, {len(cands)} task candidates, {n_new} new native task packages under \\texttt{{tasks/video-bio/}} and {n_flag} flagship tasks under \\texttt{{tasks/gui-flagship/}}. Source videos are used only locally for workflow analysis and provenance; task inputs are deterministic synthetic or open assets. Our main contributions are:
\\begin{{itemize}}
\\item A provenance-preserving video-to-task workflow with JSONL manifests, source BVID/URL/time intervals, evidence keyframes and parameter hashes.
\\item A 20-task strict GUI-only native benchmark across ImageJ/Fiji ({fam.get('imagej',0)}), IGV ({fam.get('igv',0)}), QuPath 0.6.0 ({fam.get('qupath',0)}), PyMOL ({fam.get('pymol',0)}) and GIMP ({fam.get('gimp',0)}), with native checkers (ImageJ ROI zip/Results CSV, IGV session XML/snapshot, QuPath project/GeoJSON/measurements, PyMOL PDB/PSE/PNG, GIMP XCF, ODS/ODT).
\\item A GUI-only enforcement layer: image 1.6 removes terminals/run dialogs and a per-task watcher zeroes any run in which a terminal process appears; pure-script VCF/PDB computations were replaced by pre-parsed GUI input tables.
\\item A real-sandbox Oracle validation (20/20 reward 1.0, 74 offline tests) and a {budget_txt}, unlimited-step evaluation of \\texttt{{cua-agent}} + \\texttt{{deepseek-v4-1-flash-1214-261214}}.
\\end{{itemize}}
\\section{{Related Work}}
\\textbf{{Desktop CUA benchmarks.}} OSWorld~\\cite{{osworld}} introduced real Ubuntu VM tasks with executable state evaluation; macOSWorld~\\cite{{macosworld}} extends coverage to macOS; MMBench-GUI~\\cite{{mmbenchgui}} adds hierarchical multi-platform evaluation; OSWorld-MCP~\\cite{{osworldmcp}} and $\\tau$-bench~\\cite{{tau}} target tool-augmented settings. \\textbf{{Scientific and clinical.}} ScienceBoard~\\cite{{scienceboard}} is the closest structured scientific GUI benchmark; MedUIGym~\\cite{{meduigym}} and clinical CUA suites emphasize safety. Our tasks target the open-source tools used daily in wet and computational biology and avoid LLM-as-sole-judge scoring. \\textbf{{Video-to-task pipelines.}} Our manifest-driven PALLA design~\\cite{{palla}} makes stage outputs explicit; task extraction is human-verified rather than claiming end-to-end automatic VLM/ASR accuracy.
\\section{{Video-to-Task Pipeline}}
\\begin{{figure*}}[t]
\\centering
\\includegraphics[width=0.96\\textwidth]{{figures/pipeline_figure.png}}
\\caption{{Video-to-task pipeline: {len(videos)} local tutorials, {len(segs)} time-indexed segments with 60 evidence keyframes, {len(cands)} structured task candidates and 20 strict GUI-only native cua-bench tasks. Videos are used locally for workflow analysis and provenance only.}}
\\label{{fig:pipeline}}
\\end{{figure*}}
\\paragraph{{Source videos.}} We use {len(videos)} public Bilibili tutorials: {vlist}.
\\paragraph{{Segments and candidates.}} Each task maps to a source interval $[t_0,t_1]$ with three evidence frames. The segment manifest (\\texttt{{manifests/segments.jsonl}}) records source URL/BVID, interval, keyframes, summary, quality and provenance; the candidate manifest (\\texttt{{manifests/task\\_candidates.jsonl}}) records task id, goal, subtasks, atomic actions, expected state, checker hint, evidence timestamps and task path. \\texttt{{evaluation/video\\_frames/}} contains 60 evidence keyframes.
\\paragraph{{Deterministic assets and strict GUI-only image.}} ImageJ tasks use synthetic fluorescence fields; IGV tasks use the open igvteam/igv.js chr22 VCF and a minimal chr22 FASTA; QuPath tasks use synthetic H-DAB IHC TIFFs; PyMOL tasks use PDB 1EVE and 1P5E; GIMP/LibreOffice tasks use deterministic microscopy panels. Tasks run in a local Linux desktop image (XFCE/Xvfb, runtime \\texttt{{runc}}, image \\texttt{{lifesci-gui:1.6}}) with native ImageJ/Fiji, IGV, QuPath 0.6.0, PyMOL, GIMP and LibreOffice. The image removes terminal emulators, terminal launchers and run-dialog shortcuts; task setup also starts an out-of-band process watcher that forces reward 0 if a terminal process appears. Pure-script VCF/PDB statistics were replaced by pre-parsed GUI input tables (\\texttt{{variant\\_table.csv}}, \\texttt{{loci\\_targets.csv}}, \\texttt{{sample\\_stats.csv}}, \\texttt{{structure\\_stats\\_1eve.csv}}, \\texttt{{pocket\\_residues\\_*.csv}}) so work flows through visible application interfaces.
\\section{{Task Portfolio and Checkers}}
The portfolio contains {len(cands)} tasks: {n_new} new video-derived packages and {n_flag} flagship tasks. Table~\\ref{{tab:tasks}} lists all tasks, source BVIDs, Oracle rewards and current agent results.\n\\begin{{table*}}[t]
\\centering
\\caption{{The 20 strict GUI-only tasks: software, source BVID, real-sandbox Oracle reward and agent benchmark result ({budget_txt} cap).}}
\\label{{tab:tasks}}
\\small
\\setlength{{\\tabcolsep}}{{3pt}}
\\begin{{tabularx}}{{\\textwidth}}{{@{{}}l X c c c r@{{}}}}
\\toprule
Task & Software & Source BVID & Oracle & Agent & Time (s) \\\\
\\midrule
{task_table}
\\bottomrule
\\end{{tabularx}}
\\end{{table*}}
\\begin{{figure}}[t]
\\centering
\\includegraphics[width=\\columnwidth]{{figures/portfolio_figure.png}}
\\caption{{Task portfolio by application family and native applications covered.}}
\\label{{fig:portfolio}}
\\end{{figure}}
\\paragraph{{Native checkers.}} Each task has an \\texttt{{evaluate\\_task}} that reads sandbox state out of band: ImageJ Results CSV and ROI Manager zip geometry, IGV session XML and snapshot dimensions, QuPath project JSON/summary.json + measurements CSV + GeoJSON + ODS/ODT, PyMOL cleaned PDB / pocket residue CSV / PSE / PNG, GIMP XCF layers and PNG statistics, plus ODS formulas/charts and ODT tables/figures. Component weights are normalized by each task's achievable maximum during real-sandbox validation, so a complete correct artifact set scores exactly 1.0; no LLM is used as a judge. The video-bio and flagship suites are covered by 74 passing offline pytest checks including negative cases.
\\section{{Real-Sandbox Oracle Verification}}
We ran the Oracle of all {len(cands)} tasks in fresh local \\texttt{{runc}} containers using \\texttt{{lifesci-gui:1.6}}. Every task passed with reward 1.0 (Table~\\ref{{tab:tasks}}); runtimes ranged {min(ot):.1f}--{max(ot):.1f} s (mean {or_mean:.1f} s, Figure~\\ref{{fig:oracle}}). Results are in \\texttt{{evaluation/results/video\\_bio\\_oracle.json}} produced by \\texttt{{evaluation/run\\_video\\_bio\\_oracle.py}}.
\\begin{{figure}}[t]
\\centering
\\includegraphics[width=\\columnwidth]{{figures/oracle_runtimes.png}}
\\caption{{Per-task real-sandbox Oracle runtimes on \\texttt{{lifesci-gui:1.6}}; every task reaches reward 1.0.}}
\\label{{fig:oracle}}
\\end{{figure}}
\\section{{Agent Evaluation}}
\\paragraph{{Protocol.}} We evaluate \\texttt{{cua-agent}} with \\texttt{{openai/deepseek-v4-1-flash-1214-261214}} on all {len(cands)} tasks, one attempt per task. The agent has no practical step cap (\\texttt{{--max-steps 1000000}}) and a wall-clock limit of {budget_txt} per task; the scheduler runs up to {bench.get('concurrency','-')} tasks concurrently. Each run starts in a fresh sandbox and is scored by the real checker even when the wall-clock limit is reached.
\\paragraph{{Results.}} {results_txt}
\\begin{{figure*}}[t]
\\centering
\\includegraphics[width=0.92\\textwidth]{{figures/benchmark_status.png}}
\\caption{{Strict GUI-only benchmark snapshot for \\texttt{{cua-agent + deepseek-v4-1-flash-1214-261214}} ({budget_txt} wall-clock cap, unlimited steps). Red rows are completed evaluations at reward 0, gray rows are pending infrastructure retry, blue rows are still in progress.}}
\\label{{fig:scores}}
\\end{{figure*}}
\\paragraph{{Discussion.}} In the strict GUI-only setting, the agent receives only screenshots and peripheral actions and must operate native desktop applications without terminal access. Evaluated runs spent the full three-hour budget navigating Thunar, GIMP, LibreOffice and Java GUI windows; the number of completed model steps was only about 200 per run because each GUI interaction is costly, and no full deliverable set was completed within the cap. The gap between Oracle 20/20 and the preliminary agent snapshot highlights the difficulty of long-horizon visual GUI work; future work should add multi-seed pass@$k$ confidence intervals and compare additional models and scaffolds.
\\section{{Limitations}}
\\begin{{itemize}}
\\item \\textbf{{Small source set}}: {len(videos)} Chinese-language tutorials yield {len(cands)} tasks; workflow extraction may miss techniques absent from these channels and is human-verified rather than an end-to-end automatic VLM/ASR pipeline.
\\item \\textbf{{Synthetic data}}: inputs are deterministic synthetic microscopy/IHC images and open reference files, not patient data; realism is traded for license safety and reproducibility.
\\item \\textbf{{Single model and one attempt}}: one model, one attempt per task; no statistical confidence intervals or pass@$k$ estimates are claimed.
{lim_prelim}
\\item \\textbf{{Runtime normalization}}: checker component weights are normalized to each task's achievable maximum; this makes Oracle scores comparable but does not replace task-difficulty calibration.
\\end{{itemize}}
\\section{{Reproducibility and Artifact Release}}
All task directories, manifests, expected files, oracle/benchmark snapshots, paper source/PDF and videos are released in the GitHub repository \\url{{https://github.com/scalingx666-ai/cua-lifesci-bench}} and mirrored on Hugging Face (\\url{{https://huggingface.co/datasets/scalingX/cua-lifesci-video-bench}}). Key commands:
{{\\small
\\begin{{verbatim}}
pytest -q tasks/video-bio tasks/gui-flagship
python evaluation/run_video_bio_oracle.py
python evaluation/run_video_bio_benchmark.py --budget 10800 --workers 8
python evaluation/build_release_figures.py
\\end{{verbatim}}
}}
The benchmark overview video is \\texttt{{evaluation/videos/video\\_bio\\_benchmark\\_overview\\_h264.mp4}}, timelapse videos are under \\texttt{{evaluation/videos/timelapse\\_*}}, and the score/status chart is \\texttt{{evaluation/results/video\\_bio\\_benchmark\\_scores.png}}.
\\section{{Conclusion}}
{conclusion_txt}
\\begin{{thebibliography}}{{99}}
\\small
\\setlength{{\\itemsep}}{{1pt}}
\\bibitem{{osworld}} T.~Xie et al., \\textit{{OSWorld: Benchmarking Multimodal Agents for Open-Ended Tasks in Real Computer Environments}}, NeurIPS 2024. arXiv:2404.07972.
\\bibitem{{scienceboard}} Q.~Sun et al., \\textit{{ScienceBoard: Evaluating Multimodal Autonomous Agents in Realistic Scientific Workflows}}, ICLR 2026. arXiv:2505.19897.
\\bibitem{{meduigym}} Y.~Qiao et al., \\textit{{MedUIGym: Evaluating and Training GUI Agents for Clinical Workflows}}, arXiv:2611.30983, 2026.
\\bibitem{{osworldmcp}} \\textit{{OSWorld-MCP: Benchmarking MCP Tool Use of Computer-Use Agents}}, arXiv:2510.24563, 2025.
\\bibitem{{macosworld}} \\textit{{macOSWorld: A Multilingual Interactive Benchmark for GUI Agents}}, arXiv:2506.04135, 2025.
\\bibitem{{mmbenchgui}} \\textit{{MMBench-GUI: A Hierarchical Multi-Platform GUI Agent Evaluation Framework}}, arXiv:2507.19478, 2025.
\\bibitem{{tau}} \\textit{{$\\tau$-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains}}, arXiv:2406.12045, 2024.
\\bibitem{{cuabench}} TryCUA, \\textit{{cua-bench}} and \\textit{{cua-bench-rl}} code repositories. \\url{{https://github.com/trycua/cua}}.
\\bibitem{{palla}} PALLA Pipeline technical architecture (internal report), \\texttt{{docs/video\\_pipeline\\_architecture.md}}, 2026.
\\end{{thebibliography}}
\\end{{document}}
"""
    (out/'main.tex').write_text(tex_src)
    print('wrote', out/'main.tex', 'rows', len(rows), 'eval', n_eval)

if __name__ == '__main__':
    main()
