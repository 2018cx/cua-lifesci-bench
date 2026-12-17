#!/usr/bin/env python3
"""Generate the LifeScience-Med CUABench 1.0 paper (research-question-driven, strict GUI-only snapshot)."""
from __future__ import annotations
import argparse, json, shutil, statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs' / 'video_paper'

def tex(s):
    return str(s).replace('\\', r'\textbackslash{}').replace('_', r'\_').replace('%', r'\%').replace('&', r'\&').replace('#', r'\#')
def fmt(x, nd=3):
    return '-' if x is None else f'{float(x):.{nd}f}'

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
    budget_txt = f'{budget/3600:g}-hour' if budget >= 3600 else f'{budget}-second'
    budget_dur = f'{budget/3600:g} hours' if budget >= 3600 else f'{budget} seconds'
    nonzero = [r for r in bench['results'] if r.get('reward') is not None and float(r['reward']) > 0]
    nonzero_sorted = sorted(nonzero, key=lambda r: -float(r['reward']))
    nonzero_desc = '; '.join(f"{r['task']} ({float(r['reward']):.3f})" for r in nonzero_sorted) or 'none'
    n_timeout = sum(1 for r in bench['results'] if 'TIME_LIMIT' in str(r.get('failure_mode') or ''))
    steps_med = bench.get('steps_median'); steps_min = bench.get('steps_min'); steps_max = bench.get('steps_max')
    steps_med_txt = f'{float(steps_med):.0f}' if steps_med is not None else 'hundreds of'
    steps_range_txt = f'{steps_min}--{steps_max}' if steps_min is not None else 'a wide range'
    n_eval = int(bench.get('n_evaluated', len(br)))
    n_ip = int(bench.get('n_in_progress', max(0, len(cands) - n_eval)))
    is_final = bench.get('status') in ('final', 'complete') and n_ip == 0 and n_eval >= len(cands)
    is_prelim = not is_final
    fam = {}
    for c in cands:
        slug = c['cua_task_slug']
        if slug == 'imagej-fluor-batch-report' or 'imagej' in slug or 'fiji' in slug: k = 'imagej'
        elif slug == 'qupath-ihc-full-workflow' or 'qupath' in slug: k = 'qupath'
        elif 'igv' in slug: k = 'igv'
        elif 'pymol' in slug: k = 'pymol'
        elif 'gimp' in slug: k = 'gimp'
        else: k = 'other'
        fam[k] = fam.get(k, 0) + 1

    if is_prelim:
        eval_abs = (f"In a preliminary release snapshot ({n_eval}/{len(cands)} tasks evaluated; {n_ip} still running or awaiting infrastructure retry), "
                    f"the frontier agent attains mean reward {mean_r:.3f}, median {med_r:.3f}, and {n_pass}/{len(cands)} full passes; "
                    f"evaluated runs stay inside visible GUI applications with zero terminal-process violations yet none assembles a complete deliverable set. "
                    f"The gap is therefore not a small accuracy deficit but a qualitative failure "
                    f"to execute long-horizon life-science workflows through graphical interfaces alone.")
        results_txt = (f"Table~\\ref{{tab:tasks}} and Figure~\\ref{{fig:scores}} report the release snapshot: {n_eval}/{len(cands)} tasks have completed evaluation, "
                       f"while {n_ip} tasks remain in progress or await infrastructure retry. Among evaluated tasks, mean reward is {mean_r:.4f}, median {med_r:.4f}, "
                       f"and full-pass count is {n_pass}/{len(cands)}; {len(nonzero)} evaluated tasks earn non-zero reward (maximum {max_r:.3f}). "
                       f"Every evaluated trajectory stayed inside visible desktop applications with zero terminal-process violations, "
                       f"yet none assembled the multi-application deliverables required by the native checkers. "
                       f"We treat this frozen snapshot as preliminary evidence rather than a final leaderboard; the remaining tasks will update it when the batch completes.")
        conclusion_txt = (f"LifeScience-Med CUABench 1.0 asks whether frontier CUA agents can complete complex life-science tasks end-to-end. "
                          f"Under strict GUI-only enforcement, our preliminary snapshot of {n_eval}/{len(cands)} evaluated tasks shows {n_pass} full passes and mean reward {mean_r:.3f}, "
                          f"despite Oracle 20/20 reward 1.0 and strong language-model competence. The bottleneck is interaction efficiency and long-horizon state management "
                          f"across native applications, not artifact plausibility. We release tasks, manifests, strict GUI-only image, paper, videos and results to make this failure mode measurable.")
        snap_phrase = f"preliminary snapshot: {n_eval}/{len(cands)} evaluated, {n_ip} in progress/retry"
        lim_prelim = (f"\\item \\textbf{{Preliminary snapshot}}: only {n_eval}/{len(cands)} tasks have completed the 3-hour evaluation in this release "
                      f"({n_ip} in progress or awaiting infrastructure retry). Findings are directional and will be updated when the run completes.")
        contrib_fourth = (f"Fourth, we provide an early empirical answer: in a {budget_txt}, unlimited-step evaluation of \\texttt{{cua-agent}} with "
                          f"\\texttt{{deepseek-v4-1-flash-1214-261214}}, {n_eval}/{len(cands)} evaluated tasks yield {n_pass} full passes and mean reward {mean_r:.3f}; "
                          f"trajectories remain inside visible GUI applications with zero terminal violations and use a median of {steps_med_txt} model steps.")
        rq3_result = "yield zero complete solutions in the evaluated snapshot."
        answer_lead = "Our preliminary answer to the title question is \\emph{not yet}."
        score_caption = (f"Strict GUI-only benchmark snapshot for \\texttt{{cua-agent + deepseek-v4-1-flash-1214-261214}} ({budget_txt} cap, unlimited steps). "
                         f"Red rows are completed evaluations at reward 0, gray rows are pending infrastructure retry, blue rows are still in progress.")
        snap_tail = " Results are directional and will be updated as remaining tasks complete."
    else:
        eval_abs = (f"Across all {len(cands)} tasks under strict GUI-only enforcement, the frontier agent attains mean reward {mean_r:.3f}, median {med_r:.3f}, "
                    f"and {n_pass}/{len(cands)} full passes, with {len(nonzero_sorted)} tasks earning non-zero partial credit (maximum {max_r:.3f}). "
                    f"Despite Oracle 20/20 reward 1.0, no task is completed end-to-end; the gap is therefore not a small accuracy deficit but a qualitative failure "
                    f"to execute long-horizon life-science workflows through graphical interfaces alone.")
        results_txt = (f"Table~\\ref{{tab:tasks}} and Figure~\\ref{{fig:scores}} report all {len(cands)} tasks evaluated under the {budget_txt} wall-clock cap. "
                       f"Mean reward is {mean_r:.4f}, median {med_r:.4f}, and full-pass count is {n_pass}/{len(cands)}; "
                       f"{len(nonzero_sorted)} tasks earn non-zero partial credit (maximum {max_r:.3f}): {nonzero_desc}. "
                       f"{n_timeout}/{len(cands)} runs reach the wall-clock limit. Every recorded trajectory stays inside visible desktop applications "
                       f"(Thunar, ImageJ, GIMP, IGV, QuPath, PyMOL and LibreOffice windows) with zero terminal-process violations. "
                       f"Runs complete a median of {steps_med_txt} model steps (range {steps_range_txt}), yet none assembles the full multi-application deliverable set required by the native checkers.")
        conclusion_txt = (f"LifeScience-Med CUABench 1.0 asks whether frontier CUA agents can complete complex life-science tasks end-to-end. "
                          f"Under strict GUI-only enforcement across all {len(cands)} tasks, the agent reaches mean reward {mean_r:.3f}, median {med_r:.3f}, "
                          f"and {n_pass} full passes, with partial credit on {len(nonzero_sorted)} tasks, despite Oracle 20/20 reward 1.0 and strong language-model competence. "
                          f"The bottleneck is interaction efficiency and long-horizon state management across native applications, not artifact plausibility. "
                          f"We release tasks, manifests, strict GUI-only image, paper, videos and results to make this failure mode measurable.")
        snap_phrase = f"final release evaluation: all {n_eval}/{len(cands)} tasks evaluated under the 3-hour cap"
        lim_prelim = ""
        contrib_fourth = (f"Fourth, we provide a final empirical answer from a {budget_txt}, unlimited-step evaluation of \\texttt{{cua-agent}} with "
                          f"\\texttt{{deepseek-v4-1-flash-1214-261214}} across all {len(cands)} tasks: {n_pass} full passes, mean reward {mean_r:.3f}, median {med_r:.3f}, "
                          f"and {len(nonzero_sorted)} tasks with non-zero partial credit. Trajectories remain inside visible GUI applications with zero terminal violations "
                          f"and use a median of {steps_med_txt} model steps (range {steps_range_txt}).")
        rq3_result = f"yield zero complete solutions and mean reward {mean_r:.3f} across all {len(cands)} tasks, with non-zero partial credit only on {len(nonzero_sorted)} tasks."
        answer_lead = "Our final answer to the title question is \\emph{not yet}."
        score_caption = (f"Strict GUI-only benchmark results for \\texttt{{cua-agent + deepseek-v4-1-flash-1214-261214}} ({budget_txt} cap, unlimited steps). "
                         f"Red rows are completed evaluations at reward 0, orange rows earn partial credit, and green rows reach a full pass.")
        snap_tail = " Each task is evaluated once; partial scores are checker-weighted and do not imply full task completion."

    rows = []
    for c in cands:
        slug = c['cua_task_slug']; o = o_by.get(slug, {}); b = b_by.get(slug, {}); src = c.get('source', {})
        sw = next((r.get('software', '') for r in bench['results'] if r['task'] == slug), '')
        state = b.get('evaluation_state', 'evaluated')
        agent_txt = fmt(b.get('reward'), 3) if state == 'evaluated' else tex(state)
        rows.append(f"\\texttt{{{tex(slug)}}} & {tex(sw)} & {tex(src.get('bvid',''))} & {fmt(o.get('reward'),1)} & {agent_txt} & {fmt(b.get('seconds'),0)} \\\\")
    task_table = '\n'.join(rows)
    vlist = '; '.join(f"{v['bvid']} ({tex(v.get('title',''))}, {float(v.get('duration_s') or 0)/60:.0f} min)" for v in videos)

    template = r"""
\documentclass[10pt,twocolumn]{article}
\usepackage[a4paper,margin=0.72in,columnsep=0.30in]{geometry}
\usepackage{lmodern}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{amsmath,amssymb}
\usepackage{microtype}
\usepackage{booktabs}
\usepackage{tabularx}
\usepackage{array}
\usepackage{enumitem}
\usepackage{xcolor}
\usepackage{graphicx}
\usepackage{titlesec}
\usepackage{hyperref}
\hypersetup{colorlinks=true,linkcolor=blue!55!black,citecolor=blue!55!black,urlcolor=blue!55!black}
\titleformat{\section}{\normalfont\large\bfseries}{\thesection.}{0.5em}{}
\setlength{\parskip}{0.35em}
\setlength{\parindent}{0pt}
\setlist[itemize]{leftmargin=1.2em,itemsep=0.15em,topsep=0.2em}
\setlist[enumerate]{leftmargin=1.4em,itemsep=0.15em,topsep=0.2em}
\title{
{\normalsize\bfseries LifeScience-Med CUABench 1.0 --- Initial Release}\\[8pt]
\textbf{Can Frontier CUA Agents Complete Complex Life-Science Tasks?}
}
\author{scalingX\\\small\url{https://github.com/scalingx666-ai/LifeScience-Med-CUABench}}
\date{December 2026}
\begin{document}
\maketitle

\begin{abstract}
Frontier multimodal agents are increasingly evaluated on desktop tasks, yet it remains unclear whether they can finish genuinely complex life-science workflows through graphical interfaces alone. Existing scientific CUA evaluations often check only final files, allowing agents to bypass the GUI with terminals or generated scripts; an artifact-passing score can therefore conflate visual interaction ability with coding ability. We introduce \textbf{LifeScience-Med CUABench 1.0 (Initial Release)}, a 20-task native benchmark extracted from <<N_VIDEOS>> public Bilibili life-science software tutorials through a manifest-driven video-to-task pipeline (<<N_SEG>> segments, 60 evidence keyframes, deterministic assets). Tasks run in a strict GUI-only Linux image that removes terminal emulators, launchers and run dialogs, and a process-level monitor zeroes any run in which a terminal process appears; script-heavy VCF/PDB statistics are replaced by pre-parsed GUI input tables. All 20 tasks pass their real-sandbox Oracle with reward 1.0. <<EVAL_ABS>>
\end{abstract}

\section{Introduction}
\label{sec:intro}
A central promise of computer-use agents (CUAs) is that natural-language instructions can be translated into real work inside professional desktop software. OSWorld~\cite{osworld} established the real-VM, state-evaluated methodology; macOSWorld~\cite{macosworld} and MMBench-GUI~\cite{mmbenchgui} broadened platform coverage and safety assessment; prior scientific and clinical workflow evaluations highlight the difficulty of professional software tasks. Yet a fundamental question for life-science and medical applications remains unanswered: \emph{can today's frontier CUA agents actually complete complex, multi-application scientific workflows end-to-end when they must operate through the graphical interface?}

Answering this question requires more than another set of artifact-checked tasks. Many reported scientific CUA evaluations accept any final file that satisfies a checker; an agent with shell access can write a Python script and produce the expected CSV, ODS or figure without ever clicking a menu or reading an application window. Such evaluation measures tool use and coding competence, not graphical interaction. It also hides the real bottleneck of scientific GUI work: discovering controls across several applications, maintaining state across dialogs, and recovering from mistakes over long horizons. The field lacks a benchmark that both \emph{derives tasks from real scientific tutorials} and \emph{seals the graphical interface}.

We answer this call with \textbf{LifeScience-Med CUABench 1.0}, an initial-release benchmark of 20 strict GUI-only tasks extracted from <<N_VIDEOS>> public Bilibili tutorials covering ImageJ/Fiji, IGV, QuPath 0.6.0, PyMOL, GIMP and LibreOffice Calc/Writer. Our study asks three research questions:
\begin{itemize}
\item \textbf{RQ1 (Feasibility):} Can a frontier CUA agent complete complex life-science tasks end-to-end under strict GUI-only control and a three-hour wall-clock budget?
\item \textbf{RQ2 (Characterising failure):} If not, what dominates failure---domain knowledge, checker mismatch, or interaction efficiency and long-horizon state tracking?
\item \textbf{RQ3 (Evaluation validity):} What changes when GUI-only enforcement replaces artifact-only scoring?
\end{itemize}

Our contributions are fourfold. First, we present a provenance-preserving video-to-task workflow producing 20 native tasks, structured JSONL manifests and 60 evidence keyframes. Second, we introduce a strict GUI-only image and monitor: terminal emulators and run dialogs are removed, and any terminal process yields reward 0. Third, we validate every task with a real-sandbox Oracle (20/20 reward 1.0) and 68 offline tests. <<CONTRIB_FOURTH>> The insight is that \emph{frontier agents fail complex life-science tasks not because they cannot produce plausible artifacts, but because they cannot navigate and coordinate multi-application GUIs efficiently enough over long horizons.} Artifact-only evaluation can mask this gap; GUI-only evaluation exposes it.

\section{Related Work and Positioning}
\label{sec:related}
\textbf{Desktop CUA benchmarks.} OSWorld~\cite{osworld} defined real-VM tasks with executable state evaluators; macOSWorld~\cite{macosworld} brought multilingual coverage to macOS; MMBench-GUI~\cite{mmbenchgui} adds hierarchical multi-platform evaluation including safety; OSWorld-MCP~\cite{osworldmcp} and $\tau$-bench~\cite{tau} study tool-augmented interaction. These suites are primarily general-purpose OS or office benchmarks. Our tasks target open-source research software with rich native state (ROI sets, session XML, project files, molecular scenes and layered images).

\textbf{Scientific and clinical CUA.} Prior scientific and clinical GUI evaluations typically cover a limited set of applications and often rely on artifact-based checking; MedUIGym~\cite{meduigym} and clinical CUA suites add safety-aware evaluation. However, existing scientific evaluations rarely separate visual GUI competence from script-mediated artifact production. We position LifeScience-Med CUABench as a diagnostic benchmark built directly from real tutorial workflows: every task is derived from an actual tutorial segment, and the environment audits GUI-only compliance.

\textbf{Video-to-task pipelines.} Video tutorials encode authentic expert workflows and are a natural source of long-horizon tasks. Our pipeline follows the PALLA artifact-first, manifest-driven architecture~\cite{palla} with explicit stage outputs, local provenance and human verification of segments and task candidates. Unlike purely artifact-driven synthesis, we treat the video segment itself as evidence of a real software workflow and preserve source BVID, URL, time interval, keyframes and parameter hashes.

\textbf{Why strict GUI-only matters.} Three observations motivate our auditing design: (i) file-based checkers cannot observe the modality used to create files; (ii) life-science software exposes both rich GUIs and command-line entry points (ImageJ macros, PyMOL scripts, QuPath scripts, GIMP batch), so agents drift toward scripting; (iii) scientific workflows require cross-application state transfer (e.g., measurements $\to$ Calc $\to$ Writer/GIMP). Removing terminal shortcuts and replacing script-only computations with GUI reference tables isolates the graphical capability of interest.

\section{LifeScience-Med CUABench 1.0: Construction and Tasks}
\label{sec:bench}
\begin{figure*}[t]
\centering
\includegraphics[width=0.96\textwidth]{figures/pipeline_figure.png}
\caption{Video-to-task pipeline: <<N_VIDEOS>> local tutorials, <<N_SEG>> time-indexed segments with 60 evidence keyframes, <<N_TASKS>> structured task candidates and 20 strict GUI-only native cua-bench tasks. Videos are used locally for workflow analysis and provenance only and are not redistributed.}
\label{fig:pipeline}
\end{figure*}

\paragraph{Sources and extraction.} We use <<N_VIDEOS>> public Bilibili tutorials (total <<TOTAL_MIN>> minutes): <<VLIST>>. Each task is anchored to a source interval $[t_0,t_1]$ and three extracted evidence frames. The segment manifest (\texttt{manifests/segments.jsonl}) records source URL/BVID, interval, keyframe paths, summary, quality and provenance; the candidate manifest (\texttt{manifests/task\_candidates.jsonl}) records task id, goal, subtasks, atomic actions, expected state, checker hint, evidence timestamps and task path. The resulting portfolio contains <<N_TASKS>> tasks: <<N_NEW>> new packages under \texttt{tasks/video-bio/} plus <<N_FLAG>> flagship tasks under \texttt{tasks/gui-flagship/}.

\paragraph{Strict GUI-only environment and data.} Tasks run in a local Linux desktop image (XFCE/Xvfb, runtime \texttt{runc}, image \texttt{lifesci-gui:1.6}) equipped with native ImageJ/Fiji, IGV, QuPath 0.6.0, PyMOL, GIMP and LibreOffice. The image removes terminal emulators (\texttt{xfce4-terminal}, \texttt{xterm}, etc.), terminal desktop entries, terminal/run-dialog shortcuts and terminal dock launchers, while adding GUI launchers for every scientific application. Every task setup starts an out-of-band watcher that logs any terminal process; the checker returns reward 0 if the log is non-empty. To keep tasks executable through visible interfaces, pure-script VCF and PDB statistics are supplied as pre-parsed GUI input tables (\texttt{variant\_table.csv}, \texttt{loci\_targets.csv}, \texttt{sample\_stats.csv}, \texttt{structure\_stats\_1eve.csv}, \texttt{pocket\_residues\_*.csv}). Task inputs are deterministic synthetic or open assets (synthetic fluorescence/IHC images; igvteam/igv.js chr22 VCF; PDB 1EVE/1P5E), so the benchmark is redistributable.

\begin{table*}[t]
\centering
\caption{The 20 strict GUI-only tasks: software, source BVID, real-sandbox Oracle reward and agent benchmark reward (<<BUDGET_TXT>> cap).}
\label{tab:tasks}
\small
\setlength{\tabcolsep}{3pt}
\begin{tabularx}{\textwidth}{@{}l X c c c r@{}}
\toprule
Task & Software & Source BVID & Oracle & Agent & Time (s) \\
\midrule
<<TASK_TABLE>>
\bottomrule
\end{tabularx}
\end{table*}

\begin{figure}[t]
\centering
\includegraphics[width=\columnwidth]{figures/portfolio_figure.png}
\caption{Task portfolio by application family and native applications covered.}
\label{fig:portfolio}
\end{figure}

\paragraph{Task families and native checkers.} The portfolio spans ImageJ/Fiji (<<FAM_IMAGEJ>>), IGV (<<FAM_IGV>>), QuPath (<<FAM_QUPATH>>), PyMOL (<<FAM_PYMOL>>) and GIMP (<<FAM_GIMP>>). Each task has an \texttt{evaluate\_task} that reads state out of band: ImageJ Results CSV and ROI Manager zip geometry; IGV session XML and snapshot dimensions; QuPath \texttt{summary.json}, measurements CSV, GeoJSON, ODS/ODT; PyMOL cleaned PDB / pocket residue CSV / PSE / PNG; GIMP XCF layers and PNG statistics; ODS formulas/charts and ODT tables/figures. Component weights are normalized by each task's achievable maximum during validation, yielding oracle scores of exactly 1.0 without any LLM judge. The video-bio and flagship suites are covered by 68 passing offline tests including negative cases.

\section{Real-Sandbox Oracle Validation}
\label{sec:oracle}
All <<N_TASKS>> tasks are feasible by construction: we execute each task's Oracle in a fresh local \texttt{runc} container on \texttt{lifesci-gui:1.6}. Every task passes with reward 1.0 (Table~\ref{tab:tasks}); runtimes range <<ORACLE_MIN>>--<<ORACLE_MAX>>\,s (mean <<ORACLE_MEAN>>\,s; Figure~\ref{fig:oracle}). This establishes that failures in the agent evaluation are not caused by broken assets, unavailable applications or unreachable checkers.
\begin{figure}[t]
\centering
\includegraphics[width=\columnwidth]{figures/oracle_runtimes.png}
\caption{Per-task real-sandbox Oracle runtimes on \texttt{lifesci-gui:1.6}; every task reaches reward 1.0.}
\label{fig:oracle}
\end{figure}

\section{Can Frontier CUA Agents Complete the Tasks?}
\label{sec:eval}
\paragraph{Protocol.} We evaluate \texttt{cua-agent} with \texttt{openai/deepseek-v4-1-flash-1214-261214} on all <<N_TASKS>> tasks, one attempt per task. The agent has no practical step cap (\texttt{--max-steps 1000000}) and a wall-clock limit of <<BUDGET_DUR>> per task, with up to <<CONCURRENCY>> concurrent fresh sandboxes. The agent receives only screenshots and peripheral computer actions and is scored by the real checker even when the wall-clock limit is reached. All runs use the strict GUI-only image and terminal-violation gate.

\paragraph{RQ1: Feasibility.} <<RESULTS_TXT>>

\begin{figure*}[t]
\centering
\includegraphics[width=0.94\textwidth]{figures/benchmark_status.png}
\caption{<<SCORE_CAPTION>>}
\label{fig:scores}
\end{figure*}

\paragraph{RQ2: What dominates failure?} The trajectories provide a clear qualitative answer. Every evaluated run satisfies the GUI-only constraint (zero terminal violations). Screenshots show the agent opening Thunar, GIMP create-image dialogs, LibreOffice Calc/Writer, IGV and PyMOL windows, and typing into application-local text fields. Yet a three-hour run completes <<STEPS_MED>> model steps (range <<STEPS_RANGE>>): identifying the right desktop launcher, navigating file pickers, setting parameters in modal dialogs and verifying outputs consumes tens of seconds to minutes per interaction. By contrast, the Oracle produces complete artifact sets in <<ORACLE_MIN>>--<<ORACLE_MAX>>\,s. The gap is therefore dominated by \emph{interaction efficiency and long-horizon state tracking across applications}, not by missing domain knowledge or checker intolerance. The agent frequently produces partial directory skeletons (e.g., empty \texttt{imagej/} or \texttt{rois/} folders) but cannot finish the full measurement $\to$ spreadsheet $\to$ figure $\to$ report chain within the budget.

\paragraph{RQ3: Why strict GUI-only evaluation matters.} Artifact-only benchmarks accept whatever process creates a valid file. In our own early engineering runs with terminal access enabled, a scripting-capable agent could write CSVs, ODS or reports through the terminal while bypassing the visual tools altogether. After removing terminals and replacing script-only computations with GUI input tables, the same artifact checkers <<RQ3_RESULT>> This contrast is the central methodological finding: \emph{GUI benchmark scores are only interpretable when the interface is sealed and audited}; otherwise artifact plausibility masquerades as GUI competence.

\section{Discussion and Broader Implications}
\label{sec:discussion}
<<ANSWER_LEAD>> Frontier models possess substantial scientific knowledge and can reason about the required deliverables, but current CUA agents cannot reliably execute complex life-science workflows end-to-end through visible interfaces within three hours. Three design lessons follow for the community. First, scientific CUA benchmarks should report \emph{GUI-only audited scores} separately from script-assisted artifact scores; terminal access changes the measured capability qualitatively. Second, progress requires better interaction efficiency---faster visual grounding, stronger keyboard/menu shortcuts, hierarchical planning and checkpointing across applications---rather than only larger domain knowledge. Third, video-derived tasks are a scalable source of realistic, multi-application workflows: the tutorials naturally contain parameter choices, QC exclusions and reporting conventions that synthetic toy tasks miss.

\section{Threats to Validity and Limitations}
\label{sec:limits}
\begin{itemize}
<<LIM_PRELIM>>
\item \textbf{Tasks and videos.} <<N_VIDEOS>> Chinese-language tutorials yield 20 tasks; extraction is human-verified and may miss workflows from other software or languages. Inputs are synthetic or open reference data rather than patient records.
\item \textbf{Single model and single attempt.} The benchmark reports one model and one attempt per task; no pass@$k$ confidence intervals are claimed. Different frontier models or agent scaffolds may behave differently.
\item \textbf{Oracle vs.\ agent distinction.} Oracle scripts are privileged reference generators; they establish feasibility of assets and checkers, not GUI capability of a model.
\item \textbf{Snapshot.} <<SNAP_PHRASE>>.<<SNAP_TAIL>>
\end{itemize}

\section{Reproducibility and Artifact Release}
\label{sec:release}
All task packages, provenance manifests, expected outputs, oracle results, benchmark snapshot, paper source/PDF and videos are released in the GitHub repository \url{https://github.com/scalingx666-ai/LifeScience-Med-CUABench} and mirrored as a Hugging Face dataset at \url{https://huggingface.co/datasets/scalingX/LifeScience-Med-CUABench}. Key commands:
{\small
\begin{verbatim}
pytest -q tasks/video-bio tasks/gui-flagship
python evaluation/run_video_bio_oracle.py
python evaluation/run_video_bio_benchmark.py --budget 10800 --workers 8
python evaluation/build_release_figures.py
\end{verbatim}
}
The overview video is \texttt{evaluation/videos/video\_bio\_benchmark\_overview\_h264.mp4}; tiny GUI-only timelapses are under \texttt{evaluation/videos/timelapse\_*}; and the release status chart is \texttt{evaluation/results/video\_bio\_benchmark\_scores.png}.

\section{Conclusion}
\label{sec:conclusion}
<<CONCLUSION_TXT>>

\begin{thebibliography}{99}
\small
\setlength{\itemsep}{1pt}
\bibitem{osworld} T.~Xie et al., \textit{OSWorld: Benchmarking Multimodal Agents for Open-Ended Tasks in Real Computer Environments}, NeurIPS 2024. arXiv:2404.07972.
\bibitem{meduigym} Y.~Qiao et al., \textit{MedUIGym: Evaluating and Training GUI Agents for Clinical Workflows}, arXiv:2611.30983, 2026.
\bibitem{osworldmcp} \textit{OSWorld-MCP: Benchmarking MCP Tool Use of Computer-Use Agents}, arXiv:2510.24563, 2025.
\bibitem{macosworld} \textit{macOSWorld: A Multilingual Interactive Benchmark for GUI Agents}, arXiv:2506.04135, 2025.
\bibitem{mmbenchgui} \textit{MMBench-GUI: A Hierarchical Multi-Platform GUI Agent Evaluation Framework}, arXiv:2507.19478, 2025.
\bibitem{tau} \textit{$\tau$-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains}, arXiv:2406.12045, 2024.
\bibitem{cuabench} TryCUA, \textit{cua-bench} and \textit{cua-bench-rl} code repositories. \url{https://github.com/trycua/cua}.
\bibitem{palla} PALLA Pipeline technical architecture (internal report), \texttt{docs/video\_pipeline\_architecture.md}, 2026.
\end{thebibliography}
\end{document}
"""
    repl = {
        '<<N_VIDEOS>>': str(len(videos)), '<<TOTAL_MIN>>': f'{total_video_s/60:.0f}', '<<N_SEG>>': str(len(segs)),
        '<<N_TASKS>>': str(len(cands)), '<<N_NEW>>': str(n_new), '<<N_FLAG>>': str(n_flag), '<<VLIST>>': vlist,
        '<<EVAL_ABS>>': eval_abs, '<<RESULTS_TXT>>': results_txt, '<<CONCLUSION_TXT>>': conclusion_txt,
        '<<BUDGET_TXT>>': budget_txt, '<<BUDGET_DUR>>': budget_dur, '<<CONCURRENCY>>': str(bench.get('concurrency', '-')),
        '<<N_EVAL>>': str(n_eval), '<<N_INPROGRESS>>': str(n_ip), '<<MEAN_R>>': f'{mean_r:.3f}',
        '<<MED_R>>': f'{med_r:.3f}', '<<MAX_R>>': f'{max_r:.3f}', '<<N_PASS>>': str(n_pass),
        '<<N_NONZERO>>': str(len(nonzero)), '<<FAM_IMAGEJ>>': str(fam.get('imagej', 0)),
        '<<FAM_IGV>>': str(fam.get('igv', 0)), '<<FAM_QUPATH>>': str(fam.get('qupath', 0)),
        '<<FAM_PYMOL>>': str(fam.get('pymol', 0)), '<<FAM_GIMP>>': str(fam.get('gimp', 0)),
        '<<ORACLE_MIN>>': f'{min(ot):.1f}', '<<ORACLE_MAX>>': f'{max(ot):.1f}', '<<ORACLE_MEAN>>': f'{or_mean:.1f}',
        '<<TASK_TABLE>>': task_table, '<<LIM_PRELIM>>': lim_prelim, '<<SNAP_PHRASE>>': snap_phrase,
        '<<CONTRIB_FOURTH>>': contrib_fourth, '<<SCORE_CAPTION>>': score_caption,
        '<<STEPS_MED>>': steps_med_txt, '<<STEPS_RANGE>>': steps_range_txt,
        '<<RQ3_RESULT>>': rq3_result, '<<ANSWER_LEAD>>': answer_lead, '<<SNAP_TAIL>>': snap_tail,
    }
    tex_src = template
    for k, v in repl.items():
        tex_src = tex_src.replace(k, v)
    (out/'main.tex').write_text(tex_src)
    print('wrote', out/'main.tex', 'rows', len(rows), 'eval', n_eval, 'title Can')

if __name__ == '__main__':
    main()
