import unittest
from tempfile import TemporaryDirectory
import numpy as np
from survey import survey, pye57, Path


class Survey(unittest.TestCase):
    def test_round_trip(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "test.e57"
            data = {"cartesian"+k: np.arange(51, dtype=float)*i for i,k in enumerate("XYZ",1)}
            data["cartesianInvalidState"] = (np.arange(51)==7).astype("b")
            with pye57.E57(str(path), "w") as e:
                e.write_scan_raw(data, translation=np.array([1.,2.,3.]))
            report = survey(path,temp,11,5)
            scan = report["scans"][0]
            self.assertEqual(scan["valid"],50)
            self.assertEqual(scan["sampled"],11)
            with np.load(Path(temp)/report["sha256"]/scan["sample_file"]) as sample:
                self.assertNotIn(7,sample["record"])
                np.testing.assert_allclose(sample["xyz"], (sample["record"][:,None]+1)*[1,2,3])
            self.assertEqual(report,survey(path,temp,11,5))
