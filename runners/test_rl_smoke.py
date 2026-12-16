"""RL interface smoke test (no torch required).

Confirms the cua-bench-rl worker layer is importable and exposes the
FastAPI-per-env worker / manager / client surface the benchmark will use to
wrap each LifeSci-CUA task as a forkable RL env. The torch-gated dataloader
and Tinker GRPO trainer are intentionally not imported here (optional
[torch]/[tinker] extras, multi-GB install) and verified separately when a
training image is provisioned.
"""

import importlib

import pytest


def test_rl_worker_surface_imports():
    for mod in (
        "cua_bench_rl",
        "cua_bench_rl.workers.worker_manager",
        "cua_bench_rl.workers.worker_client",
        "cua_bench_rl.workers.worker_server",
    ):
        m = importlib.import_module(mod)
        assert m is not None


def test_worker_client_class_present():
    from cua_bench_rl.workers.worker_client import CBEnvWorkerClient

    assert CBEnvWorkerClient is not None


def test_torch_dataloader_is_optional():
    # Importing the torch-gated module without torch must raise a clean
    # ModuleNotFoundError, proving the boundary is explicit rather than a
    # hidden hard dependency of the worker layer.
    try:
        importlib.import_module("cua_bench_rl.workers.dataloader")
    except ModuleNotFoundError as exc:
        assert "torch" in str(exc).lower()
    else:
        pytest.skip("torch installed; dataloader available")
