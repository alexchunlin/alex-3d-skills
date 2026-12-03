"""Exercise the actual point/splat functions with two registered, offset cameras."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from plyfile import PlyData, PlyElement

sys.path.insert(0, str(Path(sys.argv.pop(1)) / "skills/video-to-splat/scripts"))
from crop_views import crop
from video_to_splat import check_splat
from viewer_settings import viewer_settings


class SplatChecks(unittest.TestCase):
    def test_two_camera_crop(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            model = root / "sparse"
            model.mkdir()
            (model / "cameras.txt").write_text("1 PINHOLE 100 100 50 50 50 50\n")
            (model / "images.txt").write_text(
                "1 1 0 0 0 0 0 0 1 a.jpg\n\n2 1 0 0 0 -1 0 0 1 b.jpg\n\n")
            (model / "points3D.txt").write_text("")
            xyz = ["x", "y", "z"]
            props = ["opacity", *[f"scale_{i}" for i in range(3)], *[f"rot_{i}" for i in range(4)],
                     *[f"f_dc_{i}" for i in range(3)], "f_rest_0"]
            data = np.zeros(3, dtype=[(n, "f4") for n in xyz + props])
            data["x"], data["z"], data["f_rest_0"] = [0, 1, 0], [5, 5, -5], [7, 8, 9]
            splat, cropped = root / "trained.ply", root / "subject.ply"
            PlyData([PlyElement.describe(data, "vertex")]).write(splat)
            boxes = {"a.jpg": [35, 40, 65, 60], "b.jpg": [38, 48, 42, 52]}
            crop(root, splat, boxes, cropped)
            self.assertEqual(check_splat(cropped), 1)
            np.testing.assert_array_equal(PlyData.read(cropped)["vertex"].data, data[:1])
            camera = viewer_settings(root, cropped, "b.jpg")["camera"]
            np.testing.assert_allclose(camera["position"], [-1, 0, 0])
            np.testing.assert_allclose(camera["target"], [-1, 0, 5])
            self.assertAlmostEqual(camera["fov"], 90)
            with self.assertRaises(FileExistsError):
                crop(root, splat, boxes, cropped)
            with self.assertRaisesRegex(ValueError, "No centres"):
                crop(root, splat, {"a.jpg": [0, 0, 1, 1]}, root / "empty.ply")
            self.assertFalse((root / "empty.ply").exists())
            points = root / "points.ply"
            sparse = np.zeros(1, dtype=[(n, "f4") for n in xyz])
            PlyData([PlyElement.describe(sparse, "vertex")]).write(points)
            with self.assertRaisesRegex(ValueError, "Invalid Gaussian splat"):
                check_splat(points)


if __name__ == "__main__":
    unittest.main()
