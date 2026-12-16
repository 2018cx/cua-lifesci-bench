import importlib.util, json, struct
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('task_mod', HERE / 'main.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def _run(c):
    import asyncio; return asyncio.run(c)
class MockSession:
    def __init__(self): self.files = {}
    async def run_command(self, cmd, check=False):
        if 'solve_lifelines.py' in cmd:
            e = mod._exp()
            self.files['/home/cua/out/km_summary.json'] = json.dumps(e, indent=2).encode()
            lines = ['group,n,events,median_survival,survival_365']
            lines.append('overall,%d,%d,%.1f,%.4f' % (e['n_patients'], e['n_events'], e['median_overall'], e['surv_365_overall']))
            lines.append('male,%d,%d,%.1f,%.4f' % (e['n_male'], e['n_events_male'], e['median_male'], e['surv_365_male']))
            lines.append('female,%d,%d,%.1f,%.4f' % (e['n_female'], e['n_events_female'], e['median_female'], e['surv_365_female']))
            self.files['/home/cua/out/sex_survival.csv'] = ('\n'.join(lines) + '\n').encode()
            lines = ['variable,coef,hazard_ratio,p_value']
            for v in ('age', 'male', 'ph.ecog'):
                c = e['cox'][v]; lines.append('%s,%.4f,%.4f,%.6f' % (v, c['coef'], c['hazard_ratio'], c['p_value']))
            self.files['/home/cua/out/cox_model.csv'] = ('\n'.join(lines) + '\n').encode()
            head = b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>II', 1000, 600) + b'\x08\x02\x00\x00\x00' + b'\x00' * 4
            self.files['/home/cua/out/survival_plot.png'] = head + b'\x00' * 12000
        class R:
            stdout = ''; stderr = ''; return_code = 0
        return R()
    async def write_file(self, path, content): self.files[path] = content.encode()
    async def write_bytes(self, path, data): self.files[path] = bytes(data)
    async def read_file(self, path): return self.files[path].decode()
    async def read_bytes(self, path): return self.files[path]
    async def file_exists(self, path): return path in self.files
def test_config():
    t = mod.load(); assert len(t) == 1 and t[0].task_id == 'lifelines-lung-survival-report'
def test_solve_full():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    assert _run(mod.evaluate(cfg, s)) == [1.0]
def test_empty_zero():
    cfg = mod.load()[0]; assert _run(mod.evaluate(cfg, MockSession())) == [0.0]
def test_missing_odt_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s)); del s.files['/home/cua/out/survival_report.odt']
    sc = _run(mod.evaluate(cfg, s))[0]; assert 0.6 <= sc < 1.0
def test_corrupt_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    for k in list(s.files):
        if k.startswith('/home/cua/out/'): s.files[k] = b'garbage'
    assert _run(mod.evaluate(cfg, s))[0] < 1.0