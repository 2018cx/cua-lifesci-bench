"""Capture native screenshot-agent pilot invocations, without inferring scores."""

import argparse
import datetime as dt
import json
from pathlib import Path
import subprocess
import time

REPO = Path(__file__).resolve().parents[1]
TASKS = {
    "imagej": "tasks/imaging/imagej-sabgal-area",
    "calc": "tasks/office/calc-mr-summary",
}


def run_case(task, *, cb, model, max_steps, timeout, output):
    path = output / task
    path.mkdir()
    command = [
        cb, "run", TASKS[task], "--runtime", "runc", "--agent", "cua-agent",
        "--model", model, "--max-steps", str(max_steps),
    ]
    started_at = dt.datetime.now(dt.timezone.utc).isoformat()
    tick = time.monotonic()
    exit_code = None
    state = "not_started"
    with (path / "console.log").open("wb") as log:
        try:
            result = subprocess.run(command, cwd=REPO, stdout=log,
                                    stderr=subprocess.STDOUT, timeout=timeout)
            exit_code = result.returncode
            state = "cli_exited" if exit_code == 0 else "cli_failed"
        except subprocess.TimeoutExpired:
            state = "outer_timeout"
        except OSError as exc:
            log.write(f"{type(exc).__name__}: {exc}\n".encode())
    return {
        "task": task, "mode": "screenshot_agent", "started_at": started_at,
        "elapsed_s": round(time.monotonic() - tick, 3), "command": command,
        "outer_timeout_s": timeout, "exit_code": exit_code, "state": state,
        "score": None, "console": f"{task}/console.log",
    }


def positive_int(value):
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be positive")
    return parsed


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case", action="append", choices=TASKS,
                   help="repeatable; default: both")
    p.add_argument("--cb", default=str(REPO / ".venv/bin/cb"))
    p.add_argument("--model", required=True)
    p.add_argument("--max-steps", type=positive_int, default=300)
    p.add_argument("--timeout-s", type=positive_int, default=3600)
    p.add_argument("--out", required=True, type=Path, help="new output directory")
    p.add_argument("--execute", action="store_true",
                   help="opt in to launching model calls using preconfigured credentials")
    args = p.parse_args(argv)
    cases = list(dict.fromkeys(args.case or TASKS))
    if not args.execute:
        print(json.dumps({"mode": "plan_only", "tasks": [TASKS[t] for t in cases],
                          "model": args.model, "max_steps": args.max_steps,
                          "outer_timeout_s": args.timeout_s}))
        return 0
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
        dirty = bool(subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=REPO, text=True).strip())
        args.out.mkdir(parents=True, exist_ok=False)
    except (OSError, subprocess.CalledProcessError) as exc:
        p.error(str(exc))
    record = {"schema": 1, "commit": commit, "checkout_dirty": dirty, "runs": []}
    for task in cases:
        record["runs"].append(run_case(task, cb=args.cb, model=args.model,
                                       max_steps=args.max_steps,
                                       timeout=args.timeout_s, output=args.out))
        (args.out / "pilot.json").write_text(json.dumps(record, indent=2) + "\n")
    print(args.out / "pilot.json")
    return int(any(r["state"] != "cli_exited" for r in record["runs"]))


if __name__ == "__main__":
    raise SystemExit(main())
