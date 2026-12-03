#!/usr/bin/env python3
"""Start the PlayCanvas orbit viewer at a registered capture viewpoint."""
import argparse
import json
from pathlib import Path

import numpy as np
from plyfile import PlyData
import pycolmap


def viewer_settings(dataset, source, frame):
    model = pycolmap.Reconstruction(dataset / "sparse")
    image = model.find_image_with_name(frame)
    if image is None:
        raise ValueError(f"{frame!r} is absent from the registered model.")
    camera = model.camera(image.camera_id)
    vertices = PlyData.read(source)["vertex"].data
    xyz = np.column_stack([vertices[key] for key in ("x", "y", "z")])
    pose = image.cam_from_world()
    eye = pose * xyz
    front = eye[eye[:, 2] > 0]
    if len(front):
        uv = camera.img_from_cam(front)
        front = front[((uv >= 0) & (uv < [camera.width, camera.height])).all(axis=1)]
    if not len(front):
        raise ValueError(f"No subject centres are visible in {frame!r}.")
    centre = image.projection_center()
    target = centre + pose.rotation.matrix()[2] * np.median(front[:, 2])
    # PlayCanvas imports Gaussian PLYs with a half-turn around the Z axis.
    axes = np.array([-1, -1, 1])
    fov = np.degrees(2 * np.arctan(camera.height / (2 * camera.focal_length_y)))
    # The compact PlayCanvas settings format is identified by an absent version key.
    return {"background": {"color": [0, 0, 0]}, "animTracks": [],
            "camera": {"position": (centre * axes).tolist(), "target": (target * axes).tolist(),
                       "fov": float(fov), "startAnim": "none"}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("frame")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        settings = viewer_settings(args.dataset, args.source, args.frame)
        with args.destination.open("x") as output:
            json.dump(settings, output)
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
