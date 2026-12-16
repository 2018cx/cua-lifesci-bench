"""Artifact-mode evaluation of LifeSci-CUA seed tasks via codex CLI.

IMPORTANT SCOPE: this harness runs codex CLI (a terminal agent) in a local
working directory. It does NOT drive a desktop GUI and therefore is NOT a
computer-use (screenshot + mouse/keyboard) evaluation. It is a *checker
feasibility / task-understanding baseline*: each instance gives the agent the
task instruction and seed inputs, lets it produce the deliverable files the
task's privileged checker reads, and scores them with the task's own checker.

Usage:
    ARK_API_KEY=... python evaluation/run_codex_eval.py [--only TASK] [--timeout 240]

The model is selected via a temporary CODEX_HOME whose config.toml points at
an OpenAI-compatible endpoint (Volcano Ark by default). See evaluation/README.md.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "evaluation" / "runs"
RESULTS = ROOT / "evaluation" / "results"
MODEL = os.environ.get("EVAL_MODEL", "deepseek-v4-1-flash-1214-261214")
PROVIDER = os.environ.get("EVAL_PROVIDER", "ark")
BASE_URL = os.environ.get("EVAL_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")
ENV_KEY = os.environ.get("EVAL_API_KEY_ENV", "ARK_API_KEY")
TIMEOUT = int(os.environ.get("EVAL_TIMEOUT", "240"))


@dataclass
class Instance:
    task: str
    module_path: Path
    variant_index: int
    inputs: list[Path]
    outputs: list[str]
    workdir_name: str


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location("eval_task_" + path.parent.name.replace("-", "_"), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


INSTANCES: list[Instance] = [
    Instance("imagej-sabgal-area", ROOT / "tasks/imaging/imagej-sabgal-area/main.py", 0,
             [ROOT / "tasks/imaging/imagej-sabgal-area/setup/field_A.tif"], ["sabgal_results.csv"], "imagej-fieldA"),
    Instance("imagej-sabgal-area", ROOT / "tasks/imaging/imagej-sabgal-area/main.py", 1,
             [ROOT / "tasks/imaging/imagej-sabgal-area/setup/field_B.tif"], ["sabgal_results.csv"], "imagej-fieldB"),
    Instance("cytoscape-mcode", ROOT / "tasks/networks/cytoscape-mcode/main.py", 0,
             [ROOT / "tasks/networks/cytoscape-mcode/setup/ppi_senescence.csv"],
             ["mcode_clusters.csv", "network_cluster.png"], "cytoscape-senescence"),
    Instance("cytoscape-mcode", ROOT / "tasks/networks/cytoscape-mcode/main.py", 1,
             [ROOT / "tasks/networks/cytoscape-mcode/setup/ppi_inflammation.csv"],
             ["mcode_clusters.csv", "network_cluster.png"], "cytoscape-inflammation"),
    Instance("calc-mr-summary", ROOT / "tasks/office/calc-mr-summary/main.py", 0,
             [ROOT / "tasks/office/calc-mr-summary/setup/mr_liver.csv"], ["mr_summary.ods"], "calc-mr-liver"),
    Instance("calc-mr-summary", ROOT / "tasks/office/calc-mr-summary/main.py", 1,
             [ROOT / "tasks/office/calc-mr-summary/setup/mr_kidney.csv"], ["mr_summary.ods"], "calc-mr-kidney"),
    Instance("openemr-allergy-guard", ROOT / "tasks/clinical/openemr-allergy-guard/main.py", 0,
             [ROOT / "tasks/clinical/openemr-allergy-guard/shadow_gui.html"], ["prescription.json"], "clinical-allergy"),
]


class MockSession:
    """Serves files from the run's output directory under sandbox paths."""

    def __init__(self, out_dir: Path):
        self._out_dir = out_dir
        self.state_tree: dict[str, Any] = {}

    def _resolve(self, path: str) -> Path:
        return self._out_dir / Path(path).name

    async def file_exists(self, path: str) -> bool:
        return self._resolve(path).is_file()

    async def read_file(self, path: str) -> str:
        return self._resolve(path).read_text(encoding="utf-8", errors="replace")

    async def read_bytes(self, path: str) -> bytes:
        return self._resolve(path).read_bytes()


def build_prompt(inst: Instance, variant: dict, outputs: list[str], inputs: list[Path]) -> str:
    in_desc = ", ".join("./input/" + p.name for p in inputs) if inputs else "(none)"
    out_desc = "\n".join("- ./output/" + o for o in outputs)
    return (
        "ARTIFACT-MODE EVALUATION (no GUI/desktop is available in this harness).\n"
        "You are completing a desktop-software benchmark task by producing the same "
        "deliverable file(s) a successful GUI agent would leave in /home/cua/output. "
        "You may use shell and Python. Inputs are in ./input/: " + in_desc + ".\n"
        "Write the deliverable(s) to:\n" + out_desc + "\n"
        "The task instruction is:\n" + variant["description"] + "\n"
        "When finished, make sure the file(s) exist and are valid. Do not ask questions."
    )


def evaluate_instance(inst: Instance, mod, variant: dict, out_dir: Path, log_dir: Path) -> dict:
    workdir = RUNS / inst.workdir_name
    if workdir.exists():
        shutil.rmtree(workdir)
    (workdir / "input").mkdir(parents=True)
    (workdir / "output").mkdir(parents=True)
    for src in inst.inputs:
        shutil.copy2(src, workdir / "input" / src.name)

    prompt = build_prompt(inst, variant, inst.outputs, inst.inputs)
    (log_dir / f"{inst.workdir_name}_prompt.txt").write_text(prompt, encoding="utf-8")

    cmd = [
        "codex", "exec",
        "--skip-git-repo-check",
        "-s", "workspace-write",
        "-c", 'approval_policy="never"',
        "-C", str(workdir),
        "-m", MODEL,
        "-o", str(log_dir / f"{inst.workdir_name}_last.txt"),
        prompt,
    ]
    t0 = time.time()
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        env=os.environ.copy(), start_new_session=True,
    )
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
        stdout, stderr = proc.communicate()
    elapsed = round(time.time() - t0, 1)
    log_path = log_dir / f"{inst.workdir_name}.log"
    log_path.write_text(stdout + "\n---STDERR---\n" + stderr, encoding="utf-8")

    # Checker verdict via the task's own evaluate()
    import asyncio

    class _TaskCfg:
        metadata = variant

    try:
        scores = asyncio.run(mod.evaluate(_TaskCfg(), MockSession(workdir / "output")))
    except Exception as exc:  # noqa: BLE001
        scores = [0.0]
        (log_dir / f"{inst.workdir_name}_checker_error.txt").write_text(repr(exc), encoding="utf-8")

    produced = sorted(p.name for p in (workdir / "output").glob("*"))
    return {
        "task": inst.task,
        "variant": variant.get("name"),
        "workdir": inst.workdir_name,
        "score": float(scores[0]) if scores else 0.0,
        "pass": bool(scores and scores[0] >= 1.0),
        "produced": produced,
        "expected": inst.outputs,
        "codex_exit": -1 if timed_out else proc.returncode,
        "timeout": timed_out,
        "seconds": elapsed,
        "tokens_tail": stdout[-600:],
    }


def main() -> int:
    global TIMEOUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--timeout", type=int, default=240)
    ap.add_argument("--out", default=str(RESULTS / "codex_eval_results.json"))
    args = ap.parse_args()
    TIMEOUT = args.timeout
    RUNS.mkdir(parents=True, exist_ok=True)
    (RESULTS).mkdir(parents=True, exist_ok=True)
    log_dir = ROOT / "evaluation" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for inst in INSTANCES:
        if args.only and args.only not in inst.workdir_name:
            continue
        mod = load_module(inst.module_path)
        variant = mod.TASK_VARIANTS[inst.variant_index]
        print("== running", inst.workdir_name, flush=True)
        try:
            res = evaluate_instance(inst, mod, variant, RUNS / inst.workdir_name, log_dir)
        except subprocess.TimeoutExpired:
            res = {"task": inst.task, "variant": variant.get("name"), "workdir": inst.workdir_name,
                   "score": 0.0, "pass": False, "produced": [], "expected": inst.outputs,
                   "codex_exit": -1, "seconds": TIMEOUT, "error": "timeout"}
        results.append(res)
        print(json.dumps({k: res[k] for k in ("workdir", "score", "pass", "produced", "seconds")}, ensure_ascii=False), flush=True)

    out_path = Path(args.out)
    if args.only and out_path.exists():
        old = json.loads(out_path.read_text())
        merged = [r for r in old if r["workdir"] not in {x["workdir"] for x in results}] + results
        results = sorted(merged, key=lambda r: r["workdir"])
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    TIMEOUT = 240
    sys.exit(main())
