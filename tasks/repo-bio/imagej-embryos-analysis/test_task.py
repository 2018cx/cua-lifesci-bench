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
        if 'ij.jar' in cmd:
            e = mod._exp()
            rows = [' ,Area,Mean,Perim.,Circ.,AR,Round,Solidity']
            n = e['n_objects']
            for i in range(n):
                rows.append('%d,%.2f,255,120.0,%.4f,1.3,0.7,0.9' % (i+1, e['total_area']/n, e['mean_circularity']))
            self.files['/home/cua/out/embryos_results.csv'] = ('\n'.join(rows) + '\n').encode()
            head = b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>II', 1600, 1200) + b'\x08\x02\x00\x00\x00' + b'\x00' * 4
            self.files['/home/cua/out/embryos_overlay.png'] = head + b'\x00' * 25000
        class R:
            stdout = ''; stderr = ''; return_code = 0
        return R()
    async def write_file(self, path, content): self.files[path] = content.encode()
    async def write_bytes(self, path, data): self.files[path] = bytes(data)
    async def read_file(self, path): return self.files[path].decode()
    async def read_bytes(self, path): return self.files[path]
    async def file_exists(self, path): return path in self.files
def test_config():
    t = mod.load(); assert len(t) == 1 and t[0].task_id == 'imagej-embryos-analysis'
def test_solve_full():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    assert _run(mod.evaluate(cfg, s)) == [1.0]
def test_empty_zero():
    cfg = mod.load()[0]; assert _run(mod.evaluate(cfg, MockSession())) == [0.0]
def test_missing_ods_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s)); del s.files['/home/cua/out/embryos_review.ods']
    sc = _run(mod.evaluate(cfg, s))[0]; assert 0.5 <= sc < 1.0
def test_corrupt_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    for k in list(s.files):
        if k.startswith('/home/cua/out/'): s.files[k] = b'garbage'
    assert _run(mod.evaluate(cfg, s))[0] < 1.0