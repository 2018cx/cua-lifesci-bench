import importlib.util, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('task_mod', HERE / 'main.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def _run(c):
    import asyncio; return asyncio.run(c)
class MockSession:
    def __init__(self): self.files = {}
    async def run_command(self, cmd, check=False):
        if 'solve_qsar.py' in cmd:
            e = mod._exp()
            self.files['/home/cua/out/qsar_metrics.json'] = json.dumps({k:e[k] for k in ('n_train_valid','n_test_valid','n_train_active','n_test_active','metrics')}, indent=2).encode()
            lines = ['smiles,label,probability']
            for r in e['predictions']:
                lines.append('%s,%d,%.6f' % (r['smiles'], r['label'], r['probability']))
            self.files['/home/cua/out/test_predictions.csv'] = ('\n'.join(lines) + '\n').encode()
            lines = ['Metric,Test_Score,Boot_Mean,CI_Lower,CI_Upper']
            for r in e['bootstrap']:
                lines.append('%s,%.6f,%.6f,%.6f,%.6f' % (r['Metric'], r['Test_Score'], r['Boot_Mean'], r['CI_Lower'], r['CI_Upper']))
            self.files['/home/cua/out/qsar_bootstrap.csv'] = ('\n'.join(lines) + '\n').encode()
        class R:
            stdout = ''; stderr = ''; return_code = 0
        return R()
    async def write_file(self, path, content): self.files[path] = content.encode()
    async def write_bytes(self, path, data): self.files[path] = bytes(data)
    async def read_file(self, path): return self.files[path].decode()
    async def read_bytes(self, path): return self.files[path]
    async def file_exists(self, path): return path in self.files
def test_config():
    t = mod.load(); assert len(t) == 1 and t[0].task_id == 'qsar-ecfp4-calibration'
def test_solve_full():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    assert _run(mod.evaluate(cfg, s)) == [1.0]
def test_empty_zero():
    cfg = mod.load()[0]; assert _run(mod.evaluate(cfg, MockSession())) == [0.0]
def test_missing_ods_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s)); del s.files['/home/cua/out/qsar_dashboard.ods']
    sc = _run(mod.evaluate(cfg, s))[0]; assert 0.5 <= sc < 1.0
def test_corrupt_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    for k in list(s.files):
        if k.startswith('/home/cua/out/'): s.files[k] = b'garbage'
    assert _run(mod.evaluate(cfg, s))[0] < 1.0