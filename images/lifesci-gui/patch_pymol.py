p = "/usr/lib/python3/dist-packages/pymol/__init__.py"
s = open(p).read()
old = "from imp import find_module"
new = """try:
    from imp import find_module
except ImportError:
    from importlib.util import find_spec
    def find_module(name, path=None):
        spec = find_spec(name, path)
        if spec is None:
            raise ImportError(name)
        return (None, spec.origin, None)
"""
if old in s:
    s = s.replace(old, new, 1)
    open(p, "w").write(s)
    print("patched")
else:
    print("already patched or pattern missing")
