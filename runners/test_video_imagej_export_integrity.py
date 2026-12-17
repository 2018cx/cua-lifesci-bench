"""Offline integration checks for paired synthetic geometric image exports."""
import asyncio
import io
import json
import struct
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from runners.video_imagej_family import IJ_DIR, ROI_DIR, evaluate_task


class Session:
    def __init__(self, files):
        self.files = files

    async def file_exists(self, path):
        return path in self.files

    async def read_bytes(self, path):
        return self.files[path]

    async def read_file(self, path):
        return self.files[path].decode()


def rectangles_archive(count):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for index in range(count):
            roi = bytearray(64)
            roi[:4] = b"Iout"
            roi[6] = 1  # rectangle
            left = 20 * index
            struct.pack_into(">hhhh", roi, 8, 0, left, 10, left + 10)
            archive.writestr(f"rect-{index}.roi", roi)
    return buffer.getvalue()


class ExportIntegrityTests(unittest.TestCase):
    def evaluate(self, areas, roi_count, variant="count"):
        field = "Shape01"
        files = {
            f"{IJ_DIR}/{field}_results.csv": (
                "Area,Mean,Circ.\n" + "".join(f"{area},255,0.80\n" for area in areas)
            ).encode(),
            f"{ROI_DIR}/{field}_rois.zip": rectangles_archive(roi_count),
        }
        expected = {
            "rows": [{"Field": field, "N_Objects": 2, "Mean_Area": 25, "Mean_Circ": 0.80}],
            "field_counts": {field: 2},
            "pixel_sizes": {field: 0.5},
        }
        with tempfile.TemporaryDirectory() as directory:
            here = Path(directory)
            (here / "reference").mkdir()
            (here / "reference" / "expected.json").write_text(json.dumps(expected), encoding="utf-8")
            return asyncio.run(evaluate_task(None, Session(files), here, {"variant": variant}))

    def test_consistent_exports_get_native_artifact_credit(self):
        for variant in ("count", "batch"):
            with self.subTest(variant=variant):
                self.assertEqual(self.evaluate([25, 25], 2, variant), [0.4])

    def test_rounding_is_allowed(self):
        self.assertEqual(self.evaluate([24.99, 25.01], 2), [0.4])

    def test_inconsistent_counts_get_no_native_artifact_credit(self):
        self.assertEqual(self.evaluate([25], 2), [0.0])

    def test_inconsistent_scaled_areas_get_no_native_artifact_credit(self):
        self.assertEqual(self.evaluate([10, 10], 2), [0.0])

    def test_nonfinite_and_nonpositive_areas_get_no_native_artifact_credit(self):
        for area in ("nan", "inf", -25, 0):
            with self.subTest(area=area):
                self.assertEqual(self.evaluate([25, area], 2), [0.0])


if __name__ == "__main__":
    unittest.main()
