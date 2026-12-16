import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('task_mod', HERE / 'main.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
class MockSession:
    def __init__(self): self.files = {}
    async def run_command(self, cmd, check=False):
        class R:
            stdout = ''; stderr = ''; return_code = 0
        return R()
    async def write_file(self, path, content): self.files[path] = content.encode()
    async def write_bytes(self, path, data): self.files[path] = bytes(data)
    async def read_file(self, path): return self.files[path].decode()
    async def read_bytes(self, path): return self.files[path]
    async def file_exists(self, path): return path in self.files
def _run(c):
    import asyncio; return asyncio.run(c)
def test_config():
    t = mod.load(); assert len(t) == 1 and t[0].task_id == 'impress-study-deck'
def test_solve_full():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    assert _run(mod.evaluate(cfg, s)) == [1.0]
def test_empty_zero():
    cfg = mod.load()[0]; assert _run(mod.evaluate(cfg, MockSession())) == [0.0]
def test_broken_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    s.files['/home/cua/out/study_deck.odp'] = b'garbage'
    assert _run(mod.evaluate(cfg, s))[0] == 0.0
def test_two_slides_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    from runners.gui_viz_lib import build_odp
    s.files['/home/cua/out/study_deck.odp'] = build_odp([['Title'], ['Results']])
    sc = _run(mod.evaluate(cfg, s))[0]; assert sc < 1.0