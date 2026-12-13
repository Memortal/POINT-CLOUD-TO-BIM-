import unittest, tempfile, zipfile
from pathlib import Path
import numpy as np
from undet import read_binary,read_archive,layout,archive_member

class UndetTest(unittest.TestCase):
    def test_binary_and_crop(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);q=np.arange(300,dtype='<f4').reshape(100,3)/10
            grid=root/'Grid.pts';r=np.zeros((100,6),dtype='<f4');r[:,:3]=q;r.tofile(grid)
            coord=root/'GridSkelet.coordpts';q.tofile(coord)
            np.testing.assert_array_equal(read_binary(grid,100),q)
            np.testing.assert_array_equal(read_binary(coord,100),q)
            self.assertEqual(len(read_binary(grid,20)),20)
            cropped=read_binary(grid,100,[0,0,0,10,10,10])
            self.assertTrue((cropped<=10).all())
            z=root/'project.zip'
            with zipfile.ZipFile(z,'w') as f:f.write(grid,'Index/Grid.pts')
            np.testing.assert_array_equal(read_archive(z,100),q)
            grid.write_text('1 2 3\n4 5 6\n')
            self.assertIsNone(layout(grid))
    def test_path_guard(self):
        with self.assertRaises(ValueError):archive_member(['../Grid.pts'])
        with self.assertRaises(ValueError):archive_member(['a/Grid.pts','b/Grid.pts'])
if __name__=='__main__':unittest.main()
