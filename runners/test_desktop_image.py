import ast
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from runners.desktop_image import DEFAULT_DESKTOP_IMAGE, DESKTOP_IMAGE_ENV, desktop_image


class DesktopImageTest(unittest.TestCase):
    def test_default_preserves_existing_local_registries(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(desktop_image(), DEFAULT_DESKTOP_IMAGE)

    def test_accepts_tagged_and_digest_pinned_images(self):
        for image in (
            "ghcr.io/example/lifesci-gui:1.4",
            "registry.example.org:5443/team/lifesci-gui@sha256:" + "a" * 64,
        ):
            with self.subTest(image=image), patch.dict(os.environ, {DESKTOP_IMAGE_ENV: image}):
                self.assertEqual(desktop_image(), image)

    def test_rejects_empty_urls_options_and_invalid_digests(self):
        for image in ("", "https://ghcr.io/org/image", "--privileged", "host/image; echo noop",
                      "host/image\n", "host/image@sha256:123"):
            with self.subTest(image=image), patch.dict(os.environ, {DESKTOP_IMAGE_ENV: image}):
                with self.assertRaisesRegex(ValueError, DESKTOP_IMAGE_ENV):
                    desktop_image()

    def test_every_paper_task_uses_shared_host_setting(self):
        root = Path(__file__).resolve().parent.parent
        tasks = sorted((root / "tasks" / "paper-bio").glob("*/main.py"))
        self.assertTrue(tasks)
        for task in tasks:
            with self.subTest(task=task.parent.name):
                tree = ast.parse(task.read_text(encoding="utf-8"))
                assignments = [
                    node.value for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "IMAGE" for t in node.targets)
                ]
                self.assertEqual(len(assignments), 1)
                self.assertEqual(ast.unparse(assignments[0]), "desktop_image()")
                self.assertIn("'image': IMAGE", ast.unparse(tree))
