"""Exercise the public benchmark CLI with a local fake cb, never an API or GUI."""

import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).with_name('run_video_bio_benchmark.py')


class BenchmarkReceiptTest(unittest.TestCase):
    def setUp(self):
        tm = tempfile.TemporaryDirectory()
        self.addCleanup(tm.cleanup)
        self.base = Path(tm.name)
        self.repo = self.base / 'checkout'
        evaluation = self.repo / 'evaluation'
        evaluation.mkdir(parents=True)
        self.runner = evaluation / SOURCE.name
        shutil.copyfile(SOURCE, self.runner)
        tree = ast.parse(self.runner.read_text())
        tasks = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == 'TASKS' for t in n.targets))
        self.tasks = ast.literal_eval(tasks)
        for _, path, _ in self.tasks:
            target = self.repo / path / 'main.py'
            target.parent.mkdir(parents=True)
            target.touch()

        def git(*args):
            return subprocess.check_output(['git', *args], cwd=self.repo, text=True).strip()

        git('init', '-q')
        git('add', '.')
        git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
            'commit', '-q', '-m', 'Test fixture')
        self.revision = git('rev-parse', 'HEAD')
        self.runs = self.base / 'external-runs'
        self.receipts = self.base / 'receipts'
        self.cb = self.base / 'fake-cb'
        self.cb.write_text(f'#!{sys.executable}\n' + '''\
import json
import os
from pathlib import Path
import sys
assert os.environ['OPENAI_API_KEY'] == 'local-test-key-never-serialized'
runs = Path(os.environ['CUA_BENCH_RUNS_DIR'])
phase, path = sys.argv[2:4]
rid = phase + '-mock-1'
out = runs / rid
out.mkdir(parents=True)
names = sorted(p.name for p in Path(path).iterdir()) if phase == 'dataset' else [Path(path).name]
items = [{'task': n, 'status': 'completed', 'reward': 1.0, 'duration_s': 2} for n in names]
if phase == 'dataset':
    items[0].update(status='failed', reward=None, error='screenshot unavailable')
(out / 'summary.json').write_text(json.dumps({'results': items}))
print('Run ID:', rid)
sys.exit(23 if phase == 'dataset' else 0)
''')
        self.cb.chmod(0o700)
        self.env = {
            **os.environ, 'OPENAI_API_KEY': 'local-test-key-never-serialized',
            'CUA_BENCH_RUNS_DIR': str(self.runs),
        }

    def cli(self, *, cb_path=None, receipt=True):
        args = [sys.executable, str(self.runner), '--cb-path', str(cb_path or self.cb),
                '--budget', '4', '--workers', '3']
        if receipt:
            args += ['--receipt-dir', str(self.receipts)]
        return subprocess.run(args, cwd=self.base, env=self.env, capture_output=True,
                              text=True, timeout=15)

    def read_receipts(self):
        dirs = list(self.receipts.iterdir())
        self.assertEqual(len(dirs), 1)
        records = {}
        for path in dirs[0].glob('*.json'):
            payload = path.read_text()
            self.assertNotIn(self.env['OPENAI_API_KEY'], payload)
            data = json.loads(payload)
            self.assertEqual(data['commit'], self.revision)
            self.assertFalse(data['tracked_worktree_dirty'])
            self.assertEqual(data['runs_dir'], str(self.runs))
            self.assertTrue((path.parent / data['log']).is_file())
            records[data['phase']] = data
        return records

    def test_full_cli_captures_dataset_exit_and_retry(self):
        proc = self.cli()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        receipts = self.read_receipts()
        dataset = receipts['dataset']
        self.assertEqual(dataset['cb_returncode'], 23)
        self.assertEqual(dataset['run_id'], 'dataset-mock-1')
        self.assertEqual(dataset['workers'], 3)
        self.assertEqual(dataset['argv'][1:3], ['run', 'dataset'])
        self.assertFalse(dataset['timed_out'])
        self.assertEqual(receipts['retry']['run_id'], 'task-mock-1')
        self.assertEqual(receipts['retry']['cb_returncode'], 0)
        summary = self.repo / 'evaluation/results/video_bio_benchmark.json'
        results = json.loads(summary.read_text())
        self.assertEqual(results['n_completed_with_reward'], len(self.tasks))
        self.assertEqual(results['n_passed'], len(self.tasks))

    def test_launch_error_is_recorded(self):
        proc = self.cli(cb_path=self.base / 'absent')
        self.assertEqual(proc.returncode, 1)
        data = self.read_receipts()['dataset']
        self.assertEqual(data['launch_error'], 'FileNotFoundError')
        self.assertIsNone(data['cb_returncode'])
        self.assertIsNone(data['run_id'])

    def test_missing_key_fails_before_starting(self):
        self.env.pop('OPENAI_API_KEY')
        proc = self.cli()
        self.assertEqual(proc.returncode, 1)
        self.assertIn('set OPENAI_API_KEY', proc.stderr)
        self.assertFalse(self.receipts.exists())
        self.assertFalse(self.runs.exists())

    def test_receipts_are_optional(self):
        proc = self.cli(receipt=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(self.receipts.exists())
        self.assertTrue((self.repo / 'evaluation/logs/video_bio_benchmark/dataset_run.log').is_file())


if __name__ == '__main__':
    unittest.main()
