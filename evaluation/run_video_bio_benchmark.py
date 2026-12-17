#!/usr/bin/env python3
"""Concurrent cua-agent + deepseek benchmark for the 20 video-derived GUI tasks (3 hour wall limit each, unlimited steps).

Runs a single `cb run dataset` process over a symlink dataset of the 20 task directories so the
cua-bench scheduler controls parallelism (separate cb run task processes race on local Docker networks).
"""
from __future__ import annotations
import argparse, csv, json, math, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = Path('/Users/max/.local/share/cua-bench/runs')
LOGDIR = ROOT / 'evaluation' / 'logs' / 'video_bio_benchmark'
DATASET = ROOT / 'evaluation' / 'video_bio_dataset'
OUT_JSON = ROOT / 'evaluation' / 'results' / 'video_bio_benchmark.json'
OUT_CSV = ROOT / 'evaluation' / 'results' / 'video_bio_benchmark.csv'
TASKS = [
    ('imagej-fluor-batch-report', 'tasks/gui-flagship/imagej-fluor-batch-report', 'ImageJ/Fiji + GIMP + Calc/Writer'),
    ('qupath-ihc-full-workflow', 'tasks/gui-flagship/qupath-ihc-full-workflow', 'QuPath 0.6.0 + Calc/Writer'),
    ('video-imagej-cell-count', 'tasks/video-bio/video-imagej-cell-count', 'ImageJ/Fiji + Calc/Writer'),
    ('video-imagej-intensity-area', 'tasks/video-bio/video-imagej-intensity-area', 'ImageJ/Fiji + Calc/Writer'),
    ('video-imagej-roi-intensity', 'tasks/video-bio/video-imagej-roi-intensity', 'ImageJ/Fiji + Calc/Writer'),
    ('video-fiji-batch-threshold', 'tasks/video-bio/video-fiji-batch-threshold', 'ImageJ/Fiji + Calc/Writer'),
    ('video-imagej-scale-density', 'tasks/video-bio/video-imagej-scale-density', 'ImageJ/Fiji + Calc/Writer'),
    ('video-imagej-channel-ratio', 'tasks/video-bio/video-imagej-channel-ratio', 'ImageJ/Fiji + Calc/Writer'),
    ('video-imagej-colony-confluence', 'tasks/video-bio/video-imagej-colony-confluence', 'ImageJ/Fiji + Calc/Writer'),
    ('video-igv-chr22-review', 'tasks/video-bio/video-igv-chr22-review', 'IGV + Python + Calc'),
    ('video-igv-lead-locus', 'tasks/video-bio/video-igv-lead-locus', 'IGV + Calc/Writer'),
    ('video-igv-region-summary', 'tasks/video-bio/video-igv-region-summary', 'IGV + Calc/Writer'),
    ('video-igv-multi-locus-panel', 'tasks/video-bio/video-igv-multi-locus-panel', 'IGV + GIMP + Calc/Writer'),
    ('video-qupath-single-case', 'tasks/video-bio/video-qupath-single-case', 'QuPath 0.6.0 + Calc/Writer'),
    ('video-qupath-two-case', 'tasks/video-bio/video-qupath-two-case', 'QuPath 0.6.0 + Calc/Writer'),
    ('video-qupath-qc-exclusion', 'tasks/video-bio/video-qupath-qc-exclusion', 'QuPath 0.6.0 + Calc/Writer'),
    ('video-pymol-clean-1eve', 'tasks/video-bio/video-pymol-clean-1eve', 'PyMOL + Calc/Writer'),
    ('video-pymol-pocket-1eve', 'tasks/video-bio/video-pymol-pocket-1eve', 'PyMOL + Calc/Writer'),
    ('video-pymol-pocket-1p5e', 'tasks/video-bio/video-pymol-pocket-1p5e', 'PyMOL + Calc/Writer'),
    ('video-gimp-fluorescence-panel', 'tasks/video-bio/video-gimp-fluorescence-panel', 'GIMP + Calc/Writer'),
]
ANSI = re.compile(r'\x1b\[[0-9;]*m')
MODEL = 'openai/deepseek-v4-1-flash-1214-261214'


def read_api_key() -> str:
    import yaml
    cfg = yaml.safe_load(open('/Users/max/.minimax/config.yaml'))
    def find(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == 'doubao-seed-evolving' and isinstance(v, dict):
                    return v
                r = find(v)
                if r:
                    return r
        elif isinstance(o, list):
            for x in o:
                r = find(x)
                if r:
                    return r
        return None
    v = find(cfg) or {}
    return str((v.get('options') or {}).get('apiKey') or '')


def strip_ansi(s: str) -> str:
    return ANSI.sub('', s or '')


def build_dataset():
    if DATASET.exists():
        shutil.rmtree(DATASET)
    DATASET.mkdir(parents=True)
    for slug, path, _ in TASKS:
        src = (ROOT / path).resolve()
        if not (src / 'main.py').exists():
            raise FileNotFoundError(src)
        os.symlink(src, DATASET / slug)


def write_outputs(results, args, wall, generated):
    rewards = [r['reward'] for r in results if r.get('reward') is not None]
    mean_r = round(sum(rewards) / len(rewards), 4) if rewards else 0.0
    summary = {
        'schema_version': 1, 'generated_at': generated,
        'agent': 'cua-agent', 'model': MODEL, 'budget_s_per_task': args.budget,
        'concurrency': args.workers, 'n_tasks': len(TASKS), 'n_run': len(results),
        'n_completed_with_reward': len(rewards),
        'n_passed': sum(1 for x in rewards if x >= 0.999),
        'mean_reward': mean_r,
        'median_reward': round(sorted(rewards)[len(rewards) // 2], 4) if rewards else 0.0,
        'wall_seconds': round(wall, 1),
        'results': results,
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n')
    cols = ['task', 'software', 'path', 'run_id', 'status', 'reward', 'seconds', 'failure_mode', 'budget_s', 'agent', 'model', 'log']
    with open(OUT_CSV, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in results:
            w.writerow({c: r.get(c) for c in cols})
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--budget', type=int, default=10800)
    ap.add_argument('--workers', type=int, default=10)
    ap.add_argument('--retries', type=int, default=1)
    ap.add_argument('--retry-infra', type=int, default=1)
    args = ap.parse_args()
    key = read_api_key()
    if not key:
        print('missing doubao-seed-evolving apiKey', file=sys.stderr)
        return 1
    build_dataset()
    LOGDIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    log_path = LOGDIR / 'dataset_run.log'
    env = os.environ.copy()
    env['OPENAI_API_KEY'] = key
    env['OPENAI_API_BASE'] = env.get('OPENAI_API_BASE', 'https://ark.cn-beijing.volces.com/api/v3')
    env['CUA_AGENT_TIME_LIMIT_S'] = str(args.budget)
    cmd = [str(ROOT / '.venv' / 'bin' / 'cb'), 'run', 'dataset', str(DATASET),
           '--agent', 'cua-agent', '--model', MODEL, '--max-steps', '1000000',
           '--runtime', 'runc', '-j', str(args.workers), '--max-variants', '1',
           '--retries', str(args.retries)]
    print('[benchmark]', ' '.join(cmd), f'budget={args.budget}s workers={args.workers}', flush=True)
    t0 = time.time()
    generated = time.strftime('%Y-%m-%dT%H:%M:%S%z')
    logf = open(log_path, 'w')
    p = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, bufsize=1)
    captured = []
    def reader():
        for line in p.stdout:
            captured.append(line)
            logf.write(line); logf.flush()
            clean = strip_ansi(line).rstrip()
            if clean and ('variant(s)' in clean or '✓' in clean or '✗' in clean or 'Run ID' in clean or 'Results:' in clean or 'Error' in clean):
                print('[dataset]', clean, flush=True)
    th = threading.Thread(target=reader, daemon=True); th.start()
    waves = math.ceil(len(TASKS) / max(1, args.workers))
    timeout_s = waves * (args.budget + 180) + 300
    killed = False
    try:
        p.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        killed = True
        p.kill(); p.wait(timeout=30)
    th.join(timeout=10)
    logf.close()
    wall = time.time() - t0
    txt = strip_ansi(''.join(captured))
    m = re.search(r'Run ID:\s+(\S+)', txt)
    run_id = m.group(1) if m else None
    res_by_task = {}
    if run_id:
        sj = RUNS / run_id / 'summary.json'
        if sj.exists():
            try:
                data = json.loads(sj.read_text())
                for r in data.get('results', []):
                    res_by_task[str(r.get('task'))] = r
            except Exception as exc:
                print('could not parse summary', exc, flush=True)
    results = []
    for slug, path, software in TASKS:
        r = res_by_task.get(slug, {})
        reward = r.get('reward')
        seconds = r.get('duration_s')
        status = r.get('status') or ('missing' if not r else 'unknown')
        failure = None
        task_log = None
        if run_id:
            cand_logs = list((RUNS / run_id).glob(f'{slug}_v*/run.log'))
            if cand_logs:
                task_log = str(cand_logs[0])
                try:
                    lt = cand_logs[0].read_text(errors='ignore')
                    if 'Time limit reached' in lt or 'TIME_LIMIT_EXCEEDED' in lt:
                        failure = 'TIME_LIMIT_EXCEEDED'
                    elif 'MAX_STEPS_EXCEEDED' in lt:
                        failure = 'MAX_STEPS_EXCEEDED'
                except Exception:
                    pass
        if r.get('error'):
            failure = failure or str(r.get('error'))[:200]
        if killed and not r:
            status = 'killed_process_timeout'
        results.append({
            'task': slug, 'software': software, 'path': path,
            'run_id': run_id, 'status': status,
            'reward': reward, 'seconds': round(float(seconds), 1) if seconds is not None else None,
            'failure_mode': failure, 'budget_s': args.budget,
            'agent': 'cua-agent', 'model': MODEL,
            'log': str(log_path.relative_to(ROOT)), 'task_log': task_log,
        })
    # Retry infrastructure failures (desktop-service/transport errors, missing results) sequentially.
    infra_kw = ('UNKNOWN', 'API_ERROR', 'transport', 'unsupported', 'broken pipe', 'screenshot unavailable', 'FailedPrecondition', 'missing')
    for attempt in range(max(0, getattr(args, 'retry_infra', 1))):
        retry_slugs = []
        for rec in results:
            fm = str(rec.get('failure_mode') or '')
            if rec.get('status') != 'failed':
                continue
            if 'TIME_LIMIT_EXCEEDED' in fm or 'MAX_STEPS' in fm:
                continue
            if any(k in fm for k in infra_kw) or rec.get('reward') is None:
                retry_slugs.append(rec)
        if not retry_slugs:
            break
        print(f'[benchmark] retrying {len(retry_slugs)} infra-failed tasks:', [r0['task'] for r0 in retry_slugs], flush=True)
        for rec in retry_slugs:
            slug = rec['task']; path = rec['path']
            rlog = LOGDIR / f'retry_{slug}_{attempt}.log'
            cmd = [str(ROOT / '.venv' / 'bin' / 'cb'), 'run', 'task', path, '--agent', 'cua-agent',
                   '--model', MODEL, '--max-steps', '1000000', '--runtime', 'runc', '--retries', str(args.retries)]
            t1 = time.time()
            with open(rlog, 'w') as lf:
                lf.write('CMD: ' + ' '.join(cmd) + '\n'); lf.flush()
                pp = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=lf, stderr=subprocess.STDOUT, text=True)
                try:
                    pp.wait(timeout=args.budget + 420)
                except subprocess.TimeoutExpired:
                    pp.kill(); pp.wait(timeout=30)
            ltxt = strip_ansi(rlog.read_text(errors='ignore'))
            mm = re.search(r'Run ID:\s+(\S+)', ltxt)
            rid = mm.group(1) if mm else None
            rr = {}
            if rid:
                sj = RUNS / rid / 'summary.json'
                for _ in range(30):
                    if sj.exists():
                        try:
                            dd = json.loads(sj.read_text()); rr = (dd.get('results') or [{}])[0]; break
                        except Exception:
                            pass
                    time.sleep(0.2)
            reward2 = rr.get('reward'); secs2 = rr.get('duration_s'); st2 = rr.get('status') or ('missing' if not rr else 'unknown')
            fm2 = None; tlog = None
            if rid:
                c2 = list((RUNS / rid).glob(f'{slug}_v*/run.log'))
                if c2:
                    tlog = str(c2[0])
                    tt = c2[0].read_text(errors='ignore')
                    if 'Time limit reached' in tt or 'TIME_LIMIT_EXCEEDED' in tt: fm2 = 'TIME_LIMIT_EXCEEDED'
                    elif 'MAX_STEPS_EXCEEDED' in tt: fm2 = 'MAX_STEPS_EXCEEDED'
            if rr.get('error'): fm2 = fm2 or str(rr.get('error'))[:200]
            rec.update({'run_id': rid, 'status': st2, 'reward': reward2,
                        'seconds': round(float(secs2), 1) if secs2 is not None else round(time.time()-t1, 1),
                        'failure_mode': fm2, 'log': str(rlog.relative_to(ROOT)), 'task_log': tlog, 'retry_of': rec.get('run_id')})
            print(f'[benchmark] retry done {slug} reward={reward2} status={st2} run={rid}', flush=True)
            write_outputs(results, args, time.time() - t0, generated)
    summary = write_outputs(results, args, time.time() - t0, generated)
    print(f"[benchmark] done run={run_id} n_run={summary['n_run']} mean={summary['mean_reward']} passed={summary['n_passed']}/{summary['n_tasks']} wall={summary['wall_seconds']}s", flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
