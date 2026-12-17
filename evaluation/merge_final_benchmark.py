#!/usr/bin/env python3
"""Assemble the final 20-task strict GUI-only benchmark results from validated run IDs."""
from __future__ import annotations
import csv, json, os, statistics as st, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_video_bio_benchmark import TASKS, MODEL, RUNS, OUT_JSON, OUT_CSV

RES = ROOT / 'evaluation' / 'results'
RETRY_RUN = '58053e5f'
SOURCES = {
    # Initial 3-hour batch (frozen 8 evaluated tasks)
    'imagej-fluor-batch-report': ('1c0c3d73', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    'qupath-ihc-full-workflow': ('1c0c3d73', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    'video-imagej-cell-count': ('1c0c3d73', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    'video-fiji-batch-threshold': ('1c0c3d73', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    'video-igv-chr22-review': ('1c0c3d73', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    'video-igv-lead-locus': ('1c0c3d73', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    'video-igv-multi-locus-panel': ('1c0c3d73', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    'video-gimp-fluorescence-panel': ('1c0c3d73', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    # Second 3-hour batch fully evaluated tasks
    'video-imagej-scale-density': ('f31d36d2', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    'video-imagej-colony-confluence': ('f31d36d2', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    'video-pymol-pocket-1eve': ('f31d36d2', 'evaluation/logs/video_bio_benchmark/resume_batch1.log'),
    # Extra4 valid 3-hour results
    'video-qupath-single-case': ('1831fb62', 'evaluation/logs/video_bio_benchmark/extra_video-qupath-single-case.log'),
    'video-qupath-two-case': ('fe69bc39', 'evaluation/logs/video_bio_benchmark/extra_video-qupath-two-case.log'),
    # Final retry batch for the remaining 7 tasks
    'video-igv-region-summary': (RETRY_RUN, 'evaluation/logs/video_bio_benchmark/retry7.log'),
    'video-imagej-channel-ratio': (RETRY_RUN, 'evaluation/logs/video_bio_benchmark/retry7.log'),
    'video-imagej-intensity-area': (RETRY_RUN, 'evaluation/logs/video_bio_benchmark/retry7.log'),
    'video-imagej-roi-intensity': (RETRY_RUN, 'evaluation/logs/video_bio_benchmark/retry7.log'),
    'video-pymol-clean-1eve': (RETRY_RUN, 'evaluation/logs/video_bio_benchmark/retry7.log'),
    'video-pymol-pocket-1p5e': (RETRY_RUN, 'evaluation/logs/video_bio_benchmark/retry7.log'),
    'video-qupath-qc-exclusion': (RETRY_RUN, 'evaluation/logs/video_bio_benchmark/retry7.log'),
}

def normalize_failure(error, run_id, slug, task_log):
    texts = [str(error or '')]
    if task_log and Path(task_log).exists():
        try:
            texts.append(Path(task_log).read_text(errors='ignore'))
        except Exception:
            pass
    blob = '\n'.join(texts)
    if 'TIME_LIMIT_EXCEEDED' in blob or 'Time limit reached' in blob:
        return 'TIME_LIMIT_EXCEEDED'
    if 'MAX_STEPS_EXCEEDED' in blob:
        return 'MAX_STEPS_EXCEEDED'
    return str(error)[:200] if error else None

def load_task(run_id, slug, batch_log):
    d = RUNS / run_id / f'{slug}_v0'
    rp = d / 'result.json'
    if not rp.exists():
        raise FileNotFoundError(f'missing result for {slug} in {run_id}: {rp}')
    rd = json.loads(rp.read_text())
    if rd.get('reward') is None:
        raise ValueError(f'missing reward for {slug} in {run_id}: {rd}')
    task_log = d / 'run.log'
    seconds = rd.get('duration_s')
    steps = None
    tp = d / 'trajectory.json'
    if tp.exists():
        try:
            steps = len(json.loads(tp.read_text()).get('steps') or [])
        except Exception:
            steps = None
    return {
        'task': slug,
        'run_id': run_id,
        'status': rd.get('status') or 'unknown',
        'reward': float(rd['reward']),
        'seconds': round(float(seconds), 1) if seconds is not None else None,
        'failure_mode': normalize_failure(rd.get('error'), run_id, slug, task_log),
        'evaluation_state': 'evaluated',
        'steps': steps,
        'log': batch_log if (ROOT / batch_log).exists() else None,
        'task_log': str(task_log) if task_log.exists() else None,
    }

def main():
    results = []
    missing = []
    for slug, path, software in TASKS:
        if slug not in SOURCES:
            missing.append(slug)
            continue
        run_id, batch_log = SOURCES[slug]
        try:
            rec = load_task(run_id, slug, batch_log)
        except Exception as exc:
            missing.append(f'{slug}: {exc}')
            continue
        results.append({
            'task': slug, 'software': software, 'path': path,
            **{k: rec.get(k) for k in ('run_id', 'status', 'reward', 'seconds', 'failure_mode', 'steps', 'evaluation_state', 'log', 'task_log')},
            'budget_s': 10800, 'agent': 'cua-agent', 'model': MODEL,
        })
    if missing:
        raise SystemExit('cannot merge final benchmark, missing: ' + '; '.join(missing))
    rewards = [r['reward'] for r in results]
    steps = [r['steps'] for r in results if r.get('steps') is not None]
    summary = {
        'schema_version': 1,
        'status': 'final',
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        'snapshot_note': 'Final strict GUI-only benchmark: all 20 tasks evaluated with a 3-hour wall-clock cap per task and unlimited steps; infrastructure-failed attempts were retried. All rewards come from privileged native checkers in fresh runc sandboxes using image lifesci-gui:1.6.',
        'agent': 'cua-agent',
        'model': MODEL,
        'budget_s_per_task': 10800,
        'concurrency': 12,
        'retry_concurrency': 7,
        'n_tasks': len(TASKS),
        'n_run': len(results),
        'n_evaluated': len(results),
        'n_completed_with_reward': len(rewards),
        'n_in_progress': 0,
        'n_passed': sum(1 for x in rewards if x >= 0.999),
        'n_nonzero': sum(1 for x in rewards if x > 0),
        'mean_reward': round(sum(rewards) / len(rewards), 4),
        'median_reward': round(st.median(rewards), 4),
        'max_reward': round(max(rewards), 4),
        'steps_min': min(steps) if steps else None,
        'steps_max': max(steps) if steps else None,
        'steps_median': round(st.median(steps), 1) if steps else None,
        'steps_mean': round(st.mean(steps), 1) if steps else None,
        'results': results,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n')
    cols = ['task', 'software', 'path', 'run_id', 'status', 'reward', 'seconds', 'failure_mode', 'budget_s', 'agent', 'model', 'log', 'steps', 'evaluation_state']
    with open(OUT_CSV, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator='\n')
        w.writeheader()
        for r in results:
            w.writerow({c: r.get(c) for c in cols})
    print('final benchmark written:', {k: summary[k] for k in ('n_evaluated', 'n_passed', 'n_nonzero', 'mean_reward', 'median_reward', 'max_reward', 'steps_median')})
    for r in results:
        print(f"{r['task']:34s} {r['run_id']:10s} reward={r['reward']:.3f} sec={r['seconds']} steps={r['steps']} {r['failure_mode']}")

if __name__ == '__main__':
    main()
