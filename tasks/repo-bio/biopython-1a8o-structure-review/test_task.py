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
        if 'solve_struct.py' in cmd:
            e = mod._exp()
            self.files['/home/cua/out/structure_summary.json'] = json.dumps(e['summary'], indent=2).encode()
            cols = ['chain','resnum','resname','n_atoms','ca_x','ca_y','ca_z','mean_bfactor']
            lines = [','.join(cols)]
            for r in e['residues']:
                lines.append('%s,%d,%s,%d,%.3f,%.3f,%.3f,%.2f' % (r['chain'], r['resnum'], r['resname'], r['n_atoms'], r['ca_x'], r['ca_y'], r['ca_z'], r['mean_bfactor']))
            self.files['/home/cua/out/residue_table.csv'] = ('\n'.join(lines) + '\n').encode()
        if 'pymol' in cmd:
            head = b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>II', 1200, 900) + b'\x08\x02\x00\x00\x00' + b'\x00' * 4
            self.files['/home/cua/out/structure.png'] = head + b'\x00' * 16000
            self.files['/home/cua/out/structure.pse'] = b'}q' + b'ATOM MSE 1A8O' + b'\x00' * 40000
        class R:
            stdout = ''; stderr = ''; return_code = 0
        return R()
    async def write_file(self, path, content): self.files[path] = content.encode()
    async def write_bytes(self, path, data): self.files[path] = bytes(data)
    async def read_file(self, path): return self.files[path].decode()
    async def read_bytes(self, path): return self.files[path]
    async def file_exists(self, path): return path in self.files
def test_config():
    t = mod.load(); assert len(t) == 1 and t[0].task_id == 'biopython-1a8o-structure-review'
def test_solve_full():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    assert _run(mod.evaluate(cfg, s)) == [1.0]
def test_empty_zero():
    cfg = mod.load()[0]; assert _run(mod.evaluate(cfg, MockSession())) == [0.0]
def test_missing_pse_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s)); del s.files['/home/cua/out/structure.pse']
    sc = _run(mod.evaluate(cfg, s))[0]; assert 0.6 <= sc < 1.0
def test_corrupt_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    for k in list(s.files):
        if k.startswith('/home/cua/out/'): s.files[k] = b'garbage'
    assert _run(mod.evaluate(cfg, s))[0] < 1.0