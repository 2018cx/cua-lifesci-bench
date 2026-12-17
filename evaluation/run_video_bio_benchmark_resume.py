#!/usr/bin/env python3
"""Resume-style orchestrator: keep valid results from a previous run and run remaining/failed tasks in one parallel batch."""
from __future__ import annotations
import argparse, csv, json, os, re, shutil, statistics as st, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_video_bio_benchmark import TASKS, MODEL, read_api_key, strip_ansi, RUNS, LOGDIR, OUT_JSON, OUT_CSV, ROOT

def task_log_failure(run_id, slug):
    if not run_id:
        return None
    d = RUNS / run_id
    cands = list(d.glob(f'{slug}_v*/run.log'))
    if cands:
        try:
            txt = cands[0].read_text(errors='ignore')
            if 'Time limit reached' in txt or 'TIME_LIMIT_EXCEEDED' in txt:
                return 'TIME_LIMIT_EXCEEDED'
            if 'MAX_STEPS_EXCEEDED' in txt:
                return 'MAX_STEPS_EXCEEDED'
        except Exception:
            pass
    return None

def load_old_run(old_run):
    kept = {}
    d = RUNS / old_run
    if not d.exists():
        return kept
    for p in sorted(d.glob('*/result.json')):
        slug = p.parent.name.rsplit('_v', 1)[0]
        try:
            rd = json.loads(p.read_text())
        except Exception:
            continue
        status = rd.get('status') or 'unknown'
        err = str(rd.get('error') or '')
        reward = rd.get('reward')
        if status == 'completed' or 'TIME_LIMIT_EXCEEDED' in err:
            fm = task_log_failure(old_run, slug) or ('TIME_LIMIT_EXCEEDED' if 'TIME_LIMIT_EXCEEDED' in err else None)
            kept[slug] = {
                'task': slug, 'run_id': old_run, 'status': status, 'reward': reward,
                'seconds': round(float(rd.get('duration_s')), 1) if rd.get('duration_s') is not None else None,
                'failure_mode': fm, 'error': err[:200] if err else None,
            }
    return kept

def run_batch(slugs, tag, budget, workers, env, logdir):
    ds = ROOT / 'evaluation' / f'video_bio_resume_dataset_{tag}'
    if ds.exists():
        shutil.rmtree(ds)
    ds.mkdir(parents=True)
    by = {s: (p, sw) for s, p, sw in TASKS}
    for s in slugs:
        path = (ROOT / by[s][0]).resolve()
        os.symlink(path, ds / s)
    log = logdir / f'resume_{tag}.log'
    cmd = [str(ROOT / '.venv' / 'bin' / 'cb'), 'run', 'dataset', str(ds), '--agent', 'cua-agent',
           '--model', MODEL, '--max-steps', '1000000', '--runtime', 'runc', '-j', str(workers),
           '--max-variants', '1', '--retries', '1']
    print('[resume]', tag, cmd, 'budget', budget, 'workers', workers, flush=True)
    t0 = time.time()
    with open(log, 'w') as lf:
        lf.write('CMD: ' + ' '.join(cmd) + '\n'); lf.flush()
        p = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=lf, stderr=subprocess.STDOUT, text=True)
        try:
            p.wait(timeout=budget + 1800)
        except subprocess.TimeoutExpired:
            p.kill(); p.wait(timeout=30)
    txt = strip_ansi(log.read_text(errors='ignore'))
    m = re.search(r'Run ID:\s+(\S+)', txt)
    rid = m.group(1) if m else None
    print('[resume] finished', tag, 'run', rid, 'wall', round(time.time()-t0, 1), flush=True)
    out = {}
    if rid:
        sj = RUNS / rid / 'summary.json'
        if sj.exists():
            data = json.loads(sj.read_text())
            for r0 in data.get('results', []):
                slug = str(r0.get('task'))
                err = str(r0.get('error') or '')
                fm = task_log_failure(rid, slug) or (err[:200] if err else None)
                out[slug] = {
                    'task': slug, 'run_id': rid, 'status': r0.get('status') or 'unknown',
                    'reward': r0.get('reward'),
                    'seconds': round(float(r0['duration_s']), 1) if r0.get('duration_s') is not None else None,
                    'failure_mode': fm, 'error': err[:200] if err else None,
                }
    return rid, out, log

def write_json(results, budget, workers, wall, generated):
    rewards = [float(r['reward']) for r in results if r.get('reward') is not None]
    summary = {
        'schema_version': 1, 'generated_at': generated, 'agent': 'cua-agent', 'model': MODEL,
        'budget_s_per_task': budget, 'concurrency': workers, 'n_tasks': len(TASKS),
        'n_run': len(results), 'n_completed_with_reward': len(rewards),
        'n_passed': sum(1 for x in rewards if x >= 0.999),
        'mean_reward': round(sum(rewards)/len(rewards), 4) if rewards else 0.0,
        'median_reward': round(sorted(rewards)[len(rewards)//2], 4) if rewards else 0.0,
        'wall_seconds': round(wall, 1), 'results': results,
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n')
    cols = ['task','software','path','run_id','status','reward','seconds','failure_mode','budget_s','agent','model','log']
    with open(OUT_CSV, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in results:
            w.writerow({c: r.get(c) for c in cols})
    return summary

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--old-run', required=True)
    ap.add_argument('--budget', type=int, default=10800)
    ap.add_argument('--workers', type=int, default=12)
    ap.add_argument('--retry-infra', type=int, default=1)
    args = ap.parse_args()
    key = read_api_key()
    if not key:
        raise SystemExit('missing api key')
    env = os.environ.copy()
    env['OPENAI_API_KEY'] = key
    env['OPENAI_API_BASE'] = env.get('OPENAI_API_BASE', 'https://ark.cn-beijing.volces.com/api/v3')
    env['CUA_AGENT_TIME_LIMIT_S'] = str(args.budget)
    LOGDIR.mkdir(parents=True, exist_ok=True)
    old_kept = load_old_run(args.old_run)
    all_slugs = [s for s, _, _ in TASKS]
    remaining = [s for s in all_slugs if s not in old_kept]
    print(f'[resume] kept {len(old_kept)} old results, remaining {len(remaining)}: {remaining}', flush=True)
    t0 = time.time(); generated = time.strftime('%Y-%m-%dT%H:%M:%S%z')
    new_res = {}
    if remaining:
        rid, out, log = run_batch(remaining, 'batch1', args.budget, min(args.workers, len(remaining)), env, LOGDIR)
        new_res.update(out)
        for attempt in range(max(0, args.retry_infra)):
            infra = []
            for s in remaining:
                r = new_res.get(s)
                if not r or r.get('reward') is None:
                    infra.append(s); continue
                fm = str(r.get('failure_mode') or '')
                if r.get('status') == 'failed' and 'TIME_LIMIT_EXCEEDED' not in fm and 'MAX_STEPS' not in fm:
                    infra.append(s)
            if not infra:
                break
            print('[resume] infra retry batch', attempt, infra, flush=True)
            rid2, out2, log2 = run_batch(infra, f'retry{attempt}', args.budget, len(infra), env, LOGDIR)
            new_res.update(out2)
    by = {s: (p, sw) for s, p, sw in TASKS}
    results = []
    for s in all_slugs:
        path, sw = by[s]
        rec = new_res.get(s) or old_kept.get(s)
        if not rec:
            rec = {'task': s, 'run_id': None, 'status': 'missing', 'reward': None, 'seconds': None,
                   'failure_mode': 'missing', 'error': None}
        results.append({
            'task': s, 'software': sw, 'path': path, 'run_id': rec.get('run_id'),
            'status': rec.get('status'), 'reward': rec.get('reward'), 'seconds': rec.get('seconds'),
            'failure_mode': rec.get('failure_mode'), 'budget_s': args.budget,
            'agent': 'cua-agent', 'model': MODEL,
            'log': str(LOGDIR.relative_to(ROOT)) if rec.get('run_id') == args.old_run else (rec.get('log') or ''),
            'task_log': None,
        })
    summary = write_json(results, args.budget, args.workers, time.time()-t0, generated)
    print('[resume] ALL DONE', {k: summary[k] for k in ('n_run','n_completed_with_reward','n_passed','mean_reward','median_reward')}, flush=True)

if __name__ == '__main__':
    main()
