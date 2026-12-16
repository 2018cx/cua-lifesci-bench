import importlib.util, struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('task_mod', HERE / 'main.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def _fake_png(w=1200, h=900):
    head = b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>II', w, h) + b'\x08\x02\x00\x00\x00' + b'\x00' * 4
    return head + b'\x00' * 20000

class MockSession:
    def __init__(self): self.files = {}
    async def run_command(self, cmd, check=False):
        if 'pymol' in cmd:
            self.files['/home/cua/out/pocket.png'] = _fake_png()
            self.files['/home/cua/out/pocket.pse'] = b'}q' + b'ATOM CYS 6LU7' + b'\x00' * 40000
        class R:
            stdout = ''; stderr = ''; return_code = 0
        return R()
    async def write_file(self, path, content): self.files[path] = content.encode()
    async def write_bytes(self, path, data): self.files[path] = bytes(data)
    async def read_file(self, path): return self.files[path].decode()
    async def read_bytes(self, path): return self.files[path]
    async def file_exists(self, path): return path in self.files

def _run(coro):
    import asyncio; return asyncio.run(coro)

def test_config():
    tasks = mod.load(); assert len(tasks) == 1 and tasks[0].task_id == 'pymol-6lu7-pocket'

def test_solve_scores_full():
    cfg = mod.load()[0]; s = MockSession()
    _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    assert _run(mod.evaluate(cfg, s)) == [1.0]

def test_empty_scores_zero():
    cfg = mod.load()[0]; s = MockSession()
    assert _run(mod.evaluate(cfg, s)) == [0.0]

def test_missing_png_partial():
    cfg = mod.load()[0]; s = MockSession()
    _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s)); del s.files['/home/cua/out/pocket.png']
    sc = _run(mod.evaluate(cfg, s))[0]; assert 0.5 <= sc < 1.0

def test_corrupt_partial():
    cfg = mod.load()[0]; s = MockSession()
    _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    for k in list(s.files):
        if k.startswith('/home/cua/out/'): s.files[k] = b'garbage'
    assert _run(mod.evaluate(cfg, s))[0] < 1.0