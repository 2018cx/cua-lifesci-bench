import importlib.util
import os
import sys
import types
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from runners.desktop_image import DEFAULT_DESKTOP_IMAGE, DESKTOP_IMAGE_ENV, desktop_image
from runners.gui_only import GUI_ONLY_NOTE

ROOT = Path(__file__).resolve().parents[1]
TAGGED = "registry.example.org:5443/team/lifesci-gui:1.6"
PINNED = f"registry.example.org/team/lifesci-gui@sha256:{'ab' * 32}"


@contextmanager
def selected_image(value=None):
    """Set or unset just this variable, leaving the other test env intact."""
    with patch.dict(os.environ):
        if value is None:
            os.environ.pop(DESKTOP_IMAGE_ENV, None)
        else:
            os.environ[DESKTOP_IMAGE_ENV] = value
        yield


class DesktopImageTest(unittest.TestCase):
    def test_release_default(self):
        with selected_image():
            self.assertEqual(desktop_image(), DEFAULT_DESKTOP_IMAGE)

    def test_accepts_tagged_and_pinned_refs(self):
        for value in (TAGGED, PINNED, f"{TAGGED}@sha256:{'42' * 32}"):
            with self.subTest(value=value), selected_image(value):
                self.assertEqual(desktop_image(), value)

    def test_rejects_invalid_refs_without_falling_back(self):
        for value in (
            "",
            "https://registry.example.org/team/desktop:1.6",
            "registry.example.org/team/desktop",
            "registry.example.org/team/desktop@sha256:abc",
            "registry.example.org/team/desktop:1.6 --privileged",
            "registry.example.org/team/desktop:1.6\n",
        ):
            with self.subTest(value=value), selected_image(value):
                with self.assertRaisesRegex(ValueError, DESKTOP_IMAGE_ENV):
                    desktop_image()

    def test_all_twenty_published_task_loaders(self):
        # Fake only the cua_bench API; import and execute each real task's load().
        cb = types.ModuleType("cua_bench")
        cb.Task = types.SimpleNamespace
        cb.DesktopSession = object
        cb.tasks_config = lambda callback: callback
        for name in ("setup_task", "solve_task", "evaluate_task"):
            setattr(cb, name, lambda **kwargs: lambda callback: callback)
        entries = sorted(
            list((ROOT / "tasks" / "video-bio").glob("*/main.py"))
            + list((ROOT / "tasks" / "gui-flagship").glob("*/main.py"))
        )
        self.assertEqual(len(entries), 20)
        saved_path = sys.path[:]
        # Reimport the family modules so they use the same cb stub as the task.
        from runners import __path__ as runner_path
        from pathlib import Path
        family_modules = [
            "runners." + p.stem for p in Path(next(iter(runner_path))).glob("video_*_family.py")
        ]
        import runners
        self.addCleanup(setattr, sys, "path", saved_path)
        with patch.dict(sys.modules, {"cua_bench": cb}):
            for name in family_modules:
                sys.modules.pop(name, None)
            previous_families = {
                name.rsplit(".", 1)[1]: getattr(runners, name.rsplit(".", 1)[1], None)
                for name in family_modules
            }
            try:
                for entry in entries:
                    with self.subTest(task=entry.parent.name):
                        spec = importlib.util.spec_from_file_location(
                            "desktop_image_check_" + entry.parent.name.replace("-", "_"), entry
                        )
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        # A single import followed by distinct loads verifies resolution
                        # is not accidentally cached at module import.
                        for override in (None, TAGGED, PINNED):
                            with selected_image(override):
                                (task,) = module.load()
                                self.assertEqual(task.computer["provider"], "native")
                                self.assertEqual(
                                    task.computer["setup_config"]["image"],
                                    override or DEFAULT_DESKTOP_IMAGE,
                                )
                                self.assertIn(GUI_ONLY_NOTE, task.description)
            finally:
                for name, previous in previous_families.items():
                    if previous is None:
                        if hasattr(runners, name):
                            delattr(runners, name)
                    else:
                        setattr(runners, name, previous)
