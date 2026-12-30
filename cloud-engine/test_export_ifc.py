"""Regression test for hosted cuts on perpendicular wall axes."""

from pathlib import Path
import tempfile
import unittest
import numpy as np
from export_ifc import write


class ExportTest(unittest.TestCase):
    def test_perpendicular(self):
        with tempfile.TemporaryDirectory() as folder:
            for axis in [0, 1]:
                wall = [3.0, 0.2, 3.0]
                opening = [0.8, 0.24, 2.0]
                shift = [1.0, -0.02, 0.0]
                if axis:
                    for a in (wall, opening, shift):
                        a[:2] = a[1::-1]
                m = np.eye(4)
                m[:3, 3] = shift
                base = dict(
                    level="Storey", floor=0.0, properties={"Evidence": "Fixture"}
                )
                items = [
                    dict(base, id="wall", ifc="IfcWall", matrix=np.eye(4), size=wall),
                    dict(
                        base,
                        id="opening",
                        ifc="IfcOpeningElement",
                        host="wall",
                        matrix=m,
                        size=opening,
                    ),
                ]
                check = write(items, Path(folder) / "test.ifc")
                self.assertEqual(check["verified_host_cuts"], 1)
