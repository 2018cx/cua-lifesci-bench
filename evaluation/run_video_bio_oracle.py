#!/usr/bin/env python3
"""Run the real-sandbox Oracle for all 20 video-derived GUI tasks and record results."""
from __future__ import annotations
import json, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = Path('/Users/max/.local/share/cua-bench/runs')
OUT = ROOT / 'evaluation' / 'results' / 'video_bio_oracle.json'
TASKS = [
    'tasks/gui-flagship/imagej-fluor-batch-report',
    'tasks/gui-flagship/qupath-ihc-full-workflow',
    'tasks/video-bio/video-imagej-cell-count',
    'tasks/video-bio/video-imagej-intensity-area',
    'tasks/video-bio/video-imagej-roi-intensity',
    'tasks/video-bio/video-fiji-batch-threshold',
    'tasks/video-bio/video-imagej-scale-density',
    'tasks/video-bio/video-imagej-channel-ratio',
    'tasks/video-bio/video-imagej-colony-confluence',
    'tasks/video-bio/video-igv-chr22-review',
    'tasks/video-bio/video-igv-lead-locus',
    'tasks/video-bio/video-igv-region-summary',
    'tasks/video-bio/video-igv-multi-locus-panel',
    'tasks/video-bio/video-qupath-single-case',
    'tasks/video-bio/video-qupath-two-case',
    'tasks/video-bio/video-qupath-qc-exclusion',
    'tasks/video-bio/video-pymol-clean-1eve',
    'tasks/video-bio/video-pymol-pocket-1eve',
    'tasks/video-bio/video-pymol-pocket-1p5e',
    'tasks/video-bio/video-gimp-fluorescence-panel',
]
ANSI = re.compile(r'\x1b\[[0-9;]*m')

def main():
    results = []
    for path in TASKS:
        slug = Path(path).name
        t0 = time.time()
        p = subprocess.run([sys.executable, '.venv/bin/cb', 'run', path, '--runtime', 'runc'] if False else
                           [str(ROOT / '.venv/bin/cb'), 'run', path, '--runtime', 'runc'],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=1500)
        out = ANSI.sub('', (p.stdout or '') + '\n' + (p.stderr or ''))
        m = re.search(r'Run ID:\s+([0-9a-f]+)', out)
        run_id = m.group(1) if m else None
        reward, seconds, status = None, round(time.time() - t0, 1), 'failed'
        if run_id:
            sj = RUNS / run_id / 'summary.json'
            for _ in range(20):
                if sj.exists():
                    try:
                        data = json.loads(sj.read_text())
                        res = (data.get('results') or [{}])[0]
                        reward = res.get('reward')
                        if res.get('duration_s') is not None:
                            seconds = round(float(res['duration_s']), 1)
                        status = res.get('status') or 'completed'
                        break
                    except Exception:
                        pass
                time.sleep(0.2)
        rec = {'task': slug, 'path': path, 'run_id': run_id, 'status': status,
               'reward': reward, 'seconds': seconds, 'oracle_passed': reward is not None and float(reward) >= 0.999}
        print(f"{slug}: run={run_id} reward={reward} seconds={seconds} status={status}", flush=True)
        results.append(rec)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        summary = {'schema_version': 1, 'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                   'n_tasks': len(TASKS), 'n_passed': sum(1 for r in results if r['oracle_passed']),
                   'all_passed': all(r['oracle_passed'] for r in results) and len(results) == len(TASKS),
                   'results': results}
        OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n')
    print('ALL_PASSED=' + str(sum(1 for r in results if r['oracle_passed'])) + '/' + str(len(TASKS)), flush=True)

if __name__ == '__main__':
    main()
