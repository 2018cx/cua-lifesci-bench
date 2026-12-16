"""Contract tests for the ImageJ task, without a desktop."""
import asyncio
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageOps
import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("imagej_task", HERE / "main.py")
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


class Session:
    def __init__(self, files=None):
        self.files = files or {}
        self.commands = []

    async def file_exists(self, path): return path in self.files
    async def read_file(self, path): return self.files[path]
    async def read_bytes(self, path): return self.files[path]
    async def write_file(self, path, data): self.files[path] = data
    async def write_bytes(self, path, data): self.files[path] = data
    async def run_command(self, cmd, *, check): self.commands.append(cmd)


def png(img):
    b = io.BytesIO()
    img.save(b, format="PNG")
    return b.getvalue()


def example(variant):
    with Image.open(HERE / "setup" / variant["image"]) as image:
        # Independent from the scorer's Pillow point transform.
        binary = bytes(255 if value < 121 else 0 for value in image.getdata())
        mask = Image.frombytes("L", image.size, binary)
    return f",Area,%Area\n1,{len(binary)},{100 * binary.count(255) / len(binary):.6f}\n", mask


def evaluate(v, files):
    return asyncio.run(mod.evaluate(SimpleNamespace(metadata=v), Session(files)))


def test_two_variants_registered():
    assert {t.metadata["name"] for t in mod.load()} == {"fieldA", "fieldB"}


@pytest.mark.parametrize("variant", mod.TASK_VARIANTS)
def test_valid_pair(variant):
    csv, mask = example(variant)
    assert evaluate(variant, {mod.OUT_CSV: csv, mod.OUT_MASK: png(mask)}) == [1]


@pytest.mark.parametrize("kind", ["csv-only", "missing-csv", "wrong-number", "nan",
    "ambiguous-header", "extra-row", "other-variant", "reordered-mask",
    "inverted", "wrong-size", "corrupt-png"])
def test_invalid_pair(kind):
    v, other = mod.TASK_VARIANTS
    csv, mask = example(v)
    files = {mod.OUT_CSV: csv, mod.OUT_MASK: png(mask)}
    if kind == "csv-only": files.pop(mod.OUT_MASK)
    if kind == "missing-csv": files.pop(mod.OUT_CSV)
    if kind == "wrong-number": files[mod.OUT_CSV] = "%Area\n20\n"
    if kind == "nan": files[mod.OUT_CSV] = "%Area\nnan\n"
    if kind == "ambiguous-header": files[mod.OUT_CSV] = "%Area,area fraction\n15,15\n"
    if kind == "extra-row": files[mod.OUT_CSV] += "2,262144,15\n"
    if kind == "other-variant": files[mod.OUT_MASK] = png(example(other)[1])
    if kind == "reordered-mask": files[mod.OUT_MASK] = png(ImageOps.mirror(mask))
    if kind == "inverted": files[mod.OUT_MASK] = png(ImageOps.invert(mask))
    if kind == "wrong-size": files[mod.OUT_MASK] = png(mask.crop((0, 0, 500, 500)))
    if kind == "corrupt-png": files[mod.OUT_MASK] = b"not an image"
    assert evaluate(v, files) == [0]


@pytest.mark.parametrize("variant", mod.TASK_VARIANTS)
def test_setup_and_oracle_use_application(variant):
    session = Session()
    task = SimpleNamespace(metadata=variant)
    asyncio.run(mod.setup(task, session))
    asyncio.run(mod.solve(task, session))
    assert any(f"rm -f {mod.OUT_CSV} {mod.OUT_MASK}" in x for x in session.commands)
    assert variant["image"] in session.files[mod.OPEN_MACRO]
    assert 'imagej -macro' in "\n".join(session.commands)
    assert 'run("Measure")' in session.files[mod.ORACLE_MACRO]
    assert mod.OUT_CSV not in session.files and mod.OUT_MASK not in session.files
