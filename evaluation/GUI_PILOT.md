# Screenshot-agent pilot (ImageJ and Calc)

This is a repeatable pilot, not a new reported score. It uses the current
ImageJ and Calc task directories. The existing colony ImageJ trace is a
historical run of a different task; it does not measure either pilot task.

| Mode | Evidence | Interpretation |
| --- | --- | --- |
| Screenshot agent | Native task + cua-agent trajectory, task checker result | Desktop-agent evidence; examine the trajectory for terminal/code use before making a GUI-only claim |
| Oracle | Runner invoked the task's reference implementation | Reference/checker smoke; not a model attempt |
| Shell/artifact | Agent made files without using a desktop | Artifact/checker baseline; not a CUA score |

For historical screenshot-agent evidence, see
[cua_agent_repo_imagej.json](results/cua_agent_repo_imagej.json) (two
step-limited failures and one later passing run, not three successes) and
[cua_agent_deepseek.json](results/cua_agent_deepseek.json) (one benchmark task,
two infrastructure examples). Compare with the separate
[sandbox oracle](results/real_sandbox_oracle.json) and
[artifact-mode log](results/codex_eval_results.json).

## Reproduction

Use a fresh checkout, the repository's installed cb and cua-agent setup,
and an installed compatible runc desktop environment with ImageJ and Calc.
Configure your chosen provider using its supported mechanism; never put
credentials in the code or run command. Choose explicit model and budget
before running:

```sh
# Preview without executing anything or making any model call:
python3 evaluation/run_gui_pilot.py --model provider/model-id --out /tmp/lifesci-pilot
# Opt in to actual model calls:
python3 evaluation/run_gui_pilot.py --model provider/model-id --out /tmp/lifesci-pilot --execute
```

`--case imagej` or `--case calc` selects an individual task family.
Each invocation keeps the runner's variant selection; verify the actual
variants and attempt count from the output before reporting an aggregate.
Each case records the exact argv, limits, UTC start, duration, return code,
and console log. A deliberately unpopulated score is not a zero. An outer
timeout can prevent the checker from running; it is not a score either.

For reporting, retrieve the native per-run verdict and trajectory from the
runner's output directory (the upstream runner records screenshots under
the individual trajectory's `imgs/` directory). Archive by run ID, including
failed and timed-out runs; record per-variant reward, exit/failure reason,
actual steps, wall-clock, and environment image identity. Review trajectories
for accidental shell/terminal shortcuts before tagging them as GUI-only.
Do not derive a score from a zero CLI exit or a console string. Review logs
and screenshots for secrets or unrelated information before sharing.

Offline launcher tests (no model or Docker required):

```sh
python3 -m unittest discover -s evaluation -p test_gui_pilot.py
```
