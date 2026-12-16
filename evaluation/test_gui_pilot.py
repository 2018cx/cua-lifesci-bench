import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).with_name("run_gui_pilot.py").resolve()


class PilotTest(unittest.TestCase):
    def test_cli_capture_is_not_a_score(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            fake = root / "fake-cb"
            fake.write_text("#!/bin/sh\necho 'reward=1.0 (untrusted console text)'\nexit 0\n")
            fake.chmod(0o755)
            out = root / "pilot"
            args = [sys.executable, str(SCRIPT), "--cb", str(fake),
                    "--model", "test", "--out", str(out)]
            subprocess.run(args, check=True, capture_output=True)
            self.assertFalse(out.exists())
            subprocess.run(args + ["--execute"], check=True, capture_output=True)
            rows = json.loads((out / "pilot.json").read_text())["runs"]
            self.assertEqual(len(rows), 2)
            for row in rows:
                self.assertEqual(row["state"], "cli_exited")
                self.assertIsNone(row["score"])
                self.assertIn("cua-agent", row["command"])
                self.assertIn("reward=1.0", (out / row["console"]).read_text())
            self.assertNotEqual(subprocess.run(args + ["--execute"],
                                              capture_output=True).returncode, 0)

    def test_missing_runner_is_not_a_failed_model(self):
        with TemporaryDirectory() as directory:
            out = Path(directory) / "pilot"
            result = subprocess.run([sys.executable, str(SCRIPT), "--cb", "/nonexistent-cb",
                                     "--model", "fixture", "--case", "calc",
                                     "--out", str(out), "--execute"], capture_output=True)
            self.assertEqual(result.returncode, 1)
            row = json.loads((out / "pilot.json").read_text())["runs"][0]
            self.assertEqual(row["state"], "not_started")
            self.assertIsNone(row["exit_code"])
            self.assertIsNone(row["score"])


if __name__ == "__main__":
    unittest.main()
