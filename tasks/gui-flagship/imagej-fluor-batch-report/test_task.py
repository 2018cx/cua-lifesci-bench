import asyncio, importlib.util, tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('task_mod', HERE / 'main.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)


class MockSession:
    def __init__(self, files=None):
        self.files = dict(files or {})
    async def run_command(self, cmd, check=False):
        class R:
            stdout = ''; stderr = ''; return_code = 0
        return R()
    async def write_file(self, path, content):
        self.files[path] = content.encode()
    async def write_bytes(self, path, data):
        self.files[path] = bytes(data)
    async def read_file(self, path):
        return self.files[path].decode()
    async def read_bytes(self, path):
        return self.files[path]
    async def file_exists(self, path):
        return path in self.files


def _golden_files():
    files = {}
    with tarfile.open(HERE / 'reference' / 'golden_artifacts.tar.gz') as tf:
        for m in tf.getmembers():
            if m.isfile():
                files['/home/cua/out/' + m.name.lstrip('./')] = tf.extractfile(m).read()
    return files


def test_config():
    t = mod.load(); assert len(t) == 1 and t[0].task_id == 'imagej-fluor-batch-report'


def test_golden_full_pass():
    s = MockSession(_golden_files())
    assert asyncio.run(mod.evaluate(mod.load()[0], s)) == [1.0]


def test_empty_zero():
    assert asyncio.run(mod.evaluate(mod.load()[0], MockSession())) == [0.0]


def test_missing_xcf_partial():
    files = _golden_files()
    files.pop('/home/cua/out/fluorescence_figure.xcf')
    sc = asyncio.run(mod.evaluate(mod.load()[0], MockSession(files)))[0]
    assert 0.7 <= sc < 1.0


def test_missing_ods_partial():
    files = _golden_files()
    files.pop('/home/cua/out/fluorescence_analysis.ods')
    sc = asyncio.run(mod.evaluate(mod.load()[0], MockSession(files)))[0]
    assert 0.4 <= sc < 0.8


def test_corrupt_all_files_low():
    files = {k: b'garbage' for k in _golden_files()}
    sc = asyncio.run(mod.evaluate(mod.load()[0], MockSession(files)))[0]
    assert sc < 0.1


def test_fabricated_flat_xcf_not_full():
    files = _golden_files()
    # minimal fake XCF header only (no named layers)
    files['/home/cua/out/fluorescence_figure.xcf'] = b'gimp xcf v011\x00' + b'\x00' * 100
    sc = asyncio.run(mod.evaluate(mod.load()[0], MockSession(files)))[0]
    assert sc < 1.0
