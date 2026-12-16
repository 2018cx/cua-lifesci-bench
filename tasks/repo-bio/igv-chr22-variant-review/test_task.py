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
        if 'solve_variants.py' in cmd:
            e = mod._exp()
            self.files['/home/cua/out/variant_summary.json'] = json.dumps(e['summary'], indent=2).encode()
            rows = ['sample,n_alt_alleles,n_het,n_hom_alt,n_hom_ref,alt_fraction']
            for r in e['sample_stats']:
                rows.append('%s,%d,%d,%d,%d,%.4f' % (r['sample'], r['n_alt_alleles'], r['n_het'], r['n_hom_alt'], r['n_hom_ref'], r['alt_fraction']))
            self.files['/home/cua/out/sample_stats.csv'] = ('\n'.join(rows) + '\n').encode()
        if 'igv -b' in cmd:
            e = mod._exp(); p = e['summary']['lead_pos']
            self.files['/home/cua/out/igv_session.xml'] = ('<?xml version="1.0"?><Session genome="/home/cua/data/chr22.mini.fa" locus="22:%d-%d" version="8"><Resources><Resource path="/home/cua/data/genotypes.vcf" type="vcf"/></Resources></Session>' % (p-1500, p+1500)).encode()
            head = b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>II', 1150, 717) + b'\x08\x02\x00\x00\x00' + b'\x00' * 4
            self.files['/home/cua/out/igv_review.png'] = head + b'\x00' * 10000
        class R:
            stdout = ''; stderr = ''; return_code = 0
        return R()
    async def write_file(self, path, content): self.files[path] = content.encode()
    async def write_bytes(self, path, data): self.files[path] = bytes(data)
    async def read_file(self, path): return self.files[path].decode()
    async def read_bytes(self, path): return self.files[path]
    async def file_exists(self, path): return path in self.files
def test_config():
    t = mod.load(); assert len(t) == 1 and t[0].task_id == 'igv-chr22-variant-review'
def test_solve_full():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    assert _run(mod.evaluate(cfg, s)) == [1.0]
def test_empty_zero():
    cfg = mod.load()[0]; assert _run(mod.evaluate(cfg, MockSession())) == [0.0]
def test_missing_igv_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s)); del s.files['/home/cua/out/igv_review.png']; del s.files['/home/cua/out/igv_session.xml']
    sc = _run(mod.evaluate(cfg, s))[0]; assert 0.5 <= sc < 1.0
def test_corrupt_partial():
    cfg = mod.load()[0]; s = MockSession(); _run(mod.setup(cfg, s)); _run(mod.solve(cfg, s))
    for k in list(s.files):
        if k.startswith('/home/cua/out/'): s.files[k] = b'garbage'
    assert _run(mod.evaluate(cfg, s))[0] < 1.0