#!/usr/bin/env python3
"""Keep PLY vertices whose centres project inside all marked subject boxes."""
import argparse
import json
from pathlib import Path

import numpy as np
from plyfile import PlyData
import pycolmap


def crop(dataset, source, boxes, destination):
    model = pycolmap.Reconstruction(dataset / "sparse")
    ply = PlyData.read(source)
    if [e.name for e in ply.elements] != ["vertex"]:
        raise ValueError("Expected a point or splat PLY with only a vertex element.")
    if not isinstance(boxes, dict) or not boxes:
        raise ValueError("Supply at least one registered image and its pixel box.")
    v = ply["vertex"].data
    xyz = np.column_stack([v[k] for k in ("x", "y", "z")])
    keep = np.ones(len(xyz), dtype=bool)
    for name, bounds in boxes.items():
        image = model.find_image_with_name(name)
        if image is None:
            raise ValueError(f"{name!r} is absent from the registered model.")
        left, top, right, bottom = bounds
        if not np.isfinite(bounds).all() or left >= right or top >= bottom:
            raise ValueError(f"Invalid [left, top, right, bottom] for {name!r}")
        camera = model.camera(image.camera_id)
        ids = np.flatnonzero(keep)
        eye = image.cam_from_world() * xyz[ids]
        front = eye[:, 2] > 0
        keep[ids] = False
        if front.any():
            pixels = camera.img_from_cam(eye[front])
            inside = ((pixels[:, 0] >= left) & (pixels[:, 0] <= right) &
                      (pixels[:, 1] >= top) & (pixels[:, 1] <= bottom))
            keep[ids[front][inside]] = True
        if not keep.any():
            raise ValueError(f"No centres remain at {name!r}. Check pixel coordinates, views and scene frame.")
    ply["vertex"].data = v[keep]
    with destination.open("xb") as f:
        ply.write(f)
    print(f"{destination}: retained {keep.sum()} of {len(v)} vertices")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for label in ("dataset", "source", "boxes", "destination"):
        p.add_argument(label, type=Path)
    args = p.parse_args()
    try:
        crop(args.dataset, args.source, json.loads(args.boxes.read_text()), args.destination)
    except (ValueError, TypeError, AttributeError, KeyError, RuntimeError, OSError) as error:
        p.exit(1, f"{p.prog}: {error}\n")
