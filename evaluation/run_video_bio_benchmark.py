#!/usr/bin/env python3
"""Concurrent cua-agent + deepseek benchmark for the 20 video-derived GUI tasks (3 hour wall limit each, unlimited steps).

Runs a single `cb run dataset` process over a symlink dataset of the 20 task directories so the
cua-bench scheduler controls parallelism (separate cb run task processes race on local Docker networks).
"""
from __future__ import annotations
import argparse, csv, json, math, os, re, shutil, subprocess, sys, tempfile, threading, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def default_runs_dir() -> Path:
    """Match cua-bench's rule: $XDG_DATA_HOME/cua-bench/runs."""
    xdg_data = os.environ.get('XDG_DATA_HOME') or str(Path.home() / '.local' / 'share')
    return Path(xdg_data).expanduser() / 'cua-bench' / 'runs'


def xdg_data_home_for_runs_dir(runs_dir: Path) -> Path:
    """Return the XDG_DATA_HOME that makes cb write into runs_dir.

    cua-bench always resolves its runs directory as $XDG_DATA_HOME/cua-bench/runs,
    so a custom --runs-dir must follow that same layout.
    """
    if runs_dir.name != 'runs' or runs_dir.parent.name != 'cua-bench':
        raise ValueError(f'--runs-dir must end with cua-bench/runs to match cua-bench: {runs_dir}')
    return runs_dir.parent.parent


def read_api_key():
    """Backwards-compatible helper for the resume script; OPENAI_API_KEY is the only source."""
    return os.environ.get('OPENAI_API_KEY', '').strip() or None


DEFAULT_RUNS = default_runs_dir()
# Import-compatible alias used by evaluation/run_video_bio_benchmark_resume.py.
RUNS = DEFAULT_RUNS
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


def git_provenance() -> dict:
    def git(*args):
        return subprocess.check_output(
            ['git', *args], cwd=ROOT, stderr=subprocess.DEVNULL, text=True, timeout=5
        ).strip()

    try:
        return {
            'commit': git('rev-parse', '--verify', 'HEAD'),
            'tracked_worktree_dirty': bool(git('status', '--porcelain', '--untracked-files=no')),
        }
    except (OSError, subprocess.SubprocessError):
        return {'commit': None, 'tracked_worktree_dirty': None}


def write_receipt(path, provenance, *, cmd, args, started_at, start, phase,
                  log_path, returncode=None, timed_out=False, run_id=None, launch_error=None):
    if path is None:
        return
    record = {
        'schema_version': 1,
        'phase': phase,
        'started_at': started_at,
        'elapsed_seconds': round(time.monotonic() - start, 3),
        **provenance,
        'agent': 'cua-agent',
        'model': MODEL,
        'runtime': 'runc',
        'argv': cmd,
        'budget_s_per_task': args.budget,
        'workers': args.workers if phase == 'dataset' else 1,
        'runs_dir': str(args.runs_dir),
        'log': log_path.name,
        'cb_returncode': returncode,
        'timed_out': timed_out,
        'run_id': run_id,
        'launch_error': launch_error,
    }
    # Never serialize the subprocess environment or an exception message.
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    tmp.replace(path)


def run_id_from_log(text):
    match = re.search(r'Run ID:\s+(\S+)', text)
    if not match:
        return None
    value = match.group(1)
    # Run IDs are single filename components, not paths.
    return value if re.fullmatch(r'[a-zA-Z0-9_-]+', value) else None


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
    ap.add_argument('--runs-dir', type=Path, default=None,
                    help='cua-bench runs directory containing run-ID subdirectories; must end '
                         'with cua-bench/runs (default: $XDG_DATA_HOME/cua-bench/runs)')
    ap.add_argument('--cb-path', type=Path, default=ROOT / '.venv' / 'bin' / 'cb',
                    help='path to the installed cb executable')
    ap.add_argument('--receipt-dir', type=Path,
                    help='write private JSON receipts and process logs in a unique subdirectory')
    args = ap.parse_args()
    args.runs_dir = (args.runs_dir.expanduser().resolve() if args.runs_dir
                     else default_runs_dir().resolve())
    try:
        child_xdg_data_home = xdg_data_home_for_runs_dir(args.runs_dir)
    except ValueError as exc:
        ap.error(str(exc))
    args.cb_path = args.cb_path.expanduser().resolve()
    key = os.environ.get('OPENAI_API_KEY', '').strip()
    if not key:
        print('set OPENAI_API_KEY before running the benchmark', file=sys.stderr)
        return 1
    provenance = git_provenance() if args.receipt_dir else {}
    logdir = LOGDIR
    if args.receipt_dir:
        base = args.receipt_dir.expanduser().resolve()
        base.mkdir(parents=True, exist_ok=True)
        logdir = Path(tempfile.mkdtemp(prefix='video-bio-', dir=base))
        print(f'[benchmark] receipts: {logdir}', flush=True)
    build_dataset()
    logdir.mkdir(parents=True, exist_ok=True)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    log_path = logdir / 'dataset_run.log'
    dataset_receipt = log_path.with_suffix('.json') if args.receipt_dir else None
    env = os.environ.copy()
    env['OPENAI_API_KEY'] = key
    env['OPENAI_API_BASE'] = env.get('OPENAI_API_BASE', 'https://ark.cn-beijing.volces.com/api/v3')
    env['CUA_AGENT_TIME_LIMIT_S'] = str(args.budget)
    # cua-bench writes runs to $XDG_DATA_HOME/cua-bench/runs; keep the child aligned with --runs-dir.
    env['XDG_DATA_HOME'] = str(child_xdg_data_home)
    cmd = [str(args.cb_path), 'run', 'dataset', str(DATASET),
           '--agent', 'cua-agent', '--model', MODEL, '--max-steps', '1000000',
           '--runtime', 'runc', '-j', str(args.workers), '--max-variants', '1',
           '--retries', str(args.retries)]
    print('[benchmark]', ' '.join(cmd), f'budget={args.budget}s workers={args.workers}', flush=True)
    t0 = time.time()
    generated = time.strftime('%Y-%m-%dT%H:%M:%S%z')
    started_at = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    logf = open(log_path, 'w')
    try:
        p = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, errors='replace', bufsize=1)
    except OSError as exc:
        logf.close()
        write_receipt(dataset_receipt, provenance, cmd=cmd, args=args, started_at=started_at,
                      start=start, phase='dataset', log_path=log_path, launch_error=type(exc).__name__)
        print(f'[benchmark] could not start cb: {type(exc).__name__}', file=sys.stderr)
        return 1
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
    run_id = run_id_from_log(txt)
    write_receipt(dataset_receipt, provenance, cmd=cmd, args=args, started_at=started_at,
                  start=start, phase='dataset', log_path=log_path, returncode=p.returncode,
                  timed_out=killed, run_id=run_id)
    res_by_task = {}
    if run_id:
        sj = args.runs_dir / run_id / 'summary.json'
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
            cand_logs = list((args.runs_dir / run_id).glob(f'{slug}_v*/run.log'))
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
            'log': os.path.relpath(log_path, ROOT), 'task_log': task_log,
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
            rlog = logdir / f'retry_{slug}_{attempt}.log'
            cmd = [str(args.cb_path), 'run', 'task', path, '--agent', 'cua-agent',
                   '--model', MODEL, '--max-steps', '1000000', '--runtime', 'runc', '--retries', str(args.retries)]
            t1 = time.time()
            retry_started_at = datetime.now(timezone.utc).isoformat()
            retry_start = time.monotonic()
            retry_timeout = False
            retry_receipt = rlog.with_suffix('.json') if args.receipt_dir else None
            with open(rlog, 'w') as lf:
                lf.write('CMD: ' + ' '.join(cmd) + '\n'); lf.flush()
                try:
                    pp = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=lf, stderr=subprocess.STDOUT)
                except OSError as exc:
                    write_receipt(retry_receipt, provenance, cmd=cmd, args=args,
                                  started_at=retry_started_at, start=retry_start, phase='retry',
                                  log_path=rlog, launch_error=type(exc).__name__)
                    print(f'[benchmark] could not start retry cb: {type(exc).__name__}', file=sys.stderr)
                    continue
                try:
                    pp.wait(timeout=args.budget + 420)
                except subprocess.TimeoutExpired:
                    retry_timeout = True
                    pp.kill(); pp.wait(timeout=30)
            ltxt = strip_ansi(rlog.read_text(errors='replace'))
            rid = run_id_from_log(ltxt)
            write_receipt(retry_receipt, provenance, cmd=cmd, args=args,
                          started_at=retry_started_at, start=retry_start, phase='retry',
                          log_path=rlog, returncode=pp.returncode, timed_out=retry_timeout, run_id=rid)
            rr = {}
            if rid:
                sj = args.runs_dir / rid / 'summary.json'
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
                c2 = list((args.runs_dir / rid).glob(f'{slug}_v*/run.log'))
                if c2:
                    tlog = str(c2[0])
                    tt = c2[0].read_text(errors='ignore')
                    if 'Time limit reached' in tt or 'TIME_LIMIT_EXCEEDED' in tt: fm2 = 'TIME_LIMIT_EXCEEDED'
                    elif 'MAX_STEPS_EXCEEDED' in tt: fm2 = 'MAX_STEPS_EXCEEDED'
            if rr.get('error'): fm2 = fm2 or str(rr.get('error'))[:200]
            rec.update({'run_id': rid, 'status': st2, 'reward': reward2,
                        'seconds': round(float(secs2), 1) if secs2 is not None else round(time.time()-t1, 1),
                        'failure_mode': fm2, 'log': os.path.relpath(rlog, ROOT), 'task_log': tlog, 'retry_of': rec.get('run_id')})
            print(f'[benchmark] retry done {slug} reward={reward2} status={st2} run={rid}', flush=True)
            write_outputs(results, args, time.time() - t0, generated)
    summary = write_outputs(results, args, time.time() - t0, generated)
    print(f"[benchmark] done run={run_id} n_run={summary['n_run']} mean={summary['mean_reward']} passed={summary['n_passed']}/{summary['n_tasks']} wall={summary['wall_seconds']}s", flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
