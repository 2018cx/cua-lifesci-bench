# Artifact-mode evaluation protocol

For native screenshot-agent runs and how they differ from the oracle and
artifact modes below, see the [GUI pilot protocol](GUI_PILOT.md).

## What this is (and is not)

This harness runs [codex CLI](https://github.com/openai/codex) with the model
**`deepseek-v4-1-flash-1214-261214`** against the four native LifeSci-CUA
seed tasks (7 variants). It is an **artifact-mode** baseline, **not** a
screenshot-and-mouse CUA evaluation:

- No desktop image was provisioned, so codex cannot click a GUI.
- codex receives the task instruction, the seed inputs under `./input/`, and
  the target filenames under `./output/`. It may use shell and Python.
- The produced files are scored by the task's own privileged checker
  (imported from `tasks/*/main.py`).
- The five compiled ChimeraX tasks are excluded: their checkers read live
  in-application state (`states`), which an artifact harness cannot supply.

A pass therefore means "the instruction is understandable and a legitimate
artifact satisfies the checker". It does **not** measure visual grounding,
click accuracy, or action efficiency.

## How it runs

```bash
# A temporary CODEX_HOME points codex at an OpenAI-compatible Responses endpoint.
# (key injected only via environment variable; never stored in this repo)
CODEX_HOME=/tmp/codex-ark ARK_API_KEY=... \
  .venv/bin/python evaluation/run_codex_eval.py --timeout 180
```

By default: model `deepseek-v4-1-flash-1214-261214`, provider `ark`
(`https://ark.cn-beijing.volces.com/api/v3`, wire API `responses`), 1 attempt
per variant, 180 s wall-clock timeout.

Outputs:
- `evaluation/runs/<instance>/` — isolated workdir with `input/` and `output/`.
- `evaluation/logs/` — prompt, codex transcript, last message.
- `evaluation/results/codex_eval_results.json` — per-instance scores.

## Results

See `results/codex_eval_results.json` and `results/summary.md`. The five
ChimeraX tasks and all GUI-only aspects remain unmeasured until a desktop
image is available.
