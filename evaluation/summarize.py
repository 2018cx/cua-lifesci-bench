"""Merge per-instance evaluation JSONs into a single summary.

Order of precedence (later overrides earlier): base results file (ImageJ
fieldA/fieldB), part_*.json (420 s runs), part2_*.json (900 s reruns).
Writes evaluation/results/summary.json and summary.md.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "evaluation" / "results"


def load(path: Path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else [data]
    except (OSError, json.JSONDecodeError):
        return []


def main() -> None:
    merged: dict[str, dict] = {}
    sources = [RES / "codex_eval_results.json"]
    sources += sorted(RES.glob("part_*.json"))
    sources += sorted(RES.glob("part2_*.json"))
    for src in sources:
        for row in load(src):
            if "workdir" in row:
                merged[row["workdir"]] = row
    rows = sorted(merged.values(), key=lambda r: r["workdir"])
    (RES / "summary.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Artifact-mode evaluation summary",
        "",
        "Model: `deepseek-v4-1-flash-1214-261214` via codex CLI (Volcano Ark, Responses API).",
        "Protocol: artifact-mode (no GUI); scored by each task's own checker.",
        "",
        "| Instance | Score | Pass | Produced | Expected | Seconds |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['workdir']} | {r['score']:.2f} | {'yes' if r['pass'] else 'no'} | "
            f"{', '.join(r.get('produced') or []) or '-'} | {', '.join(r.get('expected') or []) or '-'} | {r['seconds']} |"
        )
    n = len(rows)
    passed = sum(1 for r in rows if r["pass"])
    lines += [
        "",
        f"**Pass: {passed}/{n}** (binary full-credit); mean score = {sum(r['score'] for r in rows) / n:.2f}.",
        "",
        "Not covered: 5 compiled ChimeraX tasks (checkers read live in-app state) and GUI-only capabilities.",
    ]
    (RES / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
