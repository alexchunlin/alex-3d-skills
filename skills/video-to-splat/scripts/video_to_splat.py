#!/usr/bin/env python3
"""Recover cameras and sparse points from a video, then train a Brush splat locally."""
import argparse
import math
from pathlib import Path
import shutil
import subprocess
import sys


def executable(name):
    path = shutil.which(name)
    if path is None:
        raise ValueError(f"Cannot find {name!r}. Install it or supply its executable path.")
    return str(Path(path).resolve())


def fresh_directory(path):
    if path.exists():
        raise ValueError(f"{path} already exists. Choose a new output directory.")
    path.mkdir(parents=True)


def solve(args):
    import pycolmap as colmap

    ffmpeg = executable("ffmpeg")
    if not args.video.is_file():
        raise ValueError(f"Video does not exist: {args.video}")
    if not math.isfinite(args.fps) or args.fps <= 0:
        raise ValueError("--fps must be positive and finite")
    work = args.work.resolve()
    fresh_directory(work)
    frames = work / "frames"
    frames.mkdir()
    subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-i", str(args.video.resolve()),
                    "-map", "0:v:0", "-vf", f"fps={args.fps},scale='min(1920,iw)':'min(1920,ih)':"
                    "force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos",
                    "-q:v", "2", str(frames / "%06d.jpg")], check=True)
    count = sum(1 for _ in frames.glob("*.jpg"))
    if count < 3:
        raise ValueError(f"Only {count} frames extracted. Use a longer moving shot or raise --fps.")
    db = work / "features.db"
    features = colmap.FeatureExtractionOptions()
    features.num_threads = 8
    features.sift.max_num_features = 5500
    colmap.extract_features(db, frames, camera_mode=colmap.CameraMode.SINGLE,
                            extraction_options=features, device=colmap.Device.cpu)
    matcher = colmap.FeatureMatchingOptions()
    matcher.num_threads = 8
    colmap.match_sequential(db, matching_options=matcher,
                            pairing_options=colmap.SequentialPairingOptions(overlap=7),
                            device=colmap.Device.cpu)
    sparse = work / "models"
    sparse.mkdir()
    models = colmap.incremental_mapping(db, frames, sparse)
    if not models:
        raise ValueError("No reconstruction. Inspect frames for blur, parallax and overlap.")
    index, best = max(models.items(), key=lambda item: item[1].num_reg_images())
    registered = best.num_reg_images()
    if registered < 3 or not best.num_points3D():
        raise ValueError(f"Degenerate model: {registered}/{count} registered frames, {best.num_points3D()} points.")
    best.export_PLY(work / "points.ply")
    print(f"Model {index} of {len(models)}: {registered}/{count} frames, "
          f"{best.num_points3D()} points, mean reprojection error "
          f"{best.compute_mean_reprojection_error():.2f} px", flush=True)
    colmap.undistort_images(work / "dataset", sparse / str(index), frames,
                            undistort_options=colmap.UndistortCameraOptions(max_image_size=1200),
                            num_threads=8)
    print(f"Sparse cloud: {work / 'points.ply'}\nBrush dataset: {work / 'dataset'}")


def check_splat(path):
    from plyfile import PlyData

    if not path.is_file():
        raise ValueError(f"Brush did not produce {path}. Check its log and GPU backend.")
    vertices = PlyData.read(path)["vertex"]
    fields = {"x", "y", "z", "opacity", *(f"f_dc_{i}" for i in range(3)),
              *(f"scale_{i}" for i in range(3)), *(f"rot_{i}" for i in range(4))}
    missing = fields.difference(vertices.data.dtype.names)
    if not vertices.count or missing:
        raise ValueError(f"Invalid Gaussian splat: {vertices.count} vertices, missing {sorted(missing)}")
    return vertices.count


def train(args):
    import pycolmap as colmap
    import plyfile  # Check the output reader before starting GPU work.

    brush = executable(args.brush)
    dataset = args.work.resolve() / "dataset"
    model = colmap.Reconstruction(dataset / "sparse")
    count = model.num_reg_images()
    if count < 3 or not model.num_points3D():
        raise ValueError("Brush requires registered cameras and sparse points. Run solve first.")
    if args.steps <= 0:
        raise ValueError("--steps must be positive")
    out = args.output.resolve()
    fresh_directory(out)
    cmd = [brush, str(dataset), "--total-steps", str(args.steps),
           "--refine-every", "75", "--growth-select-fraction", "0.16",
           "--growth-stop-iter", str(max(1, int(0.8 * args.steps))),
           "--max-splats", "450000", "--max-resolution", "1024", "--sh-degree", "1",
           "--export-every", str(args.steps), "--export-path", str(out), "--export-name", "splat.ply"]
    if count >= 24:
        cmd += ["--eval-split-every", "23", "--eval-every", str(args.steps), "--eval-save-to-disk"]
    subprocess.run(cmd, check=True)
    path = out / "splat.ply"
    print(f"Trained splat: {path} ({check_splat(path)} Gaussians)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="stage", required=True)
    poses = subs.add_parser("solve", help="sample frames, solve cameras and export a sparse PLY")
    poses.add_argument("video", type=Path)
    poses.add_argument("work", type=Path, help="new directory for frames, cloud and dataset")
    poses.add_argument("--fps", type=float, default=4.0)
    poses.set_defaults(run=solve)
    fit = subs.add_parser("train", help="train from an existing solve without re-extracting frames")
    fit.add_argument("work", type=Path)
    fit.add_argument("output", type=Path, help="new directory for the trained PLY and evaluation views")
    fit.add_argument("--brush", default="brush_app")
    fit.add_argument("--steps", type=int, default=3500)
    fit.set_defaults(run=train)
    options = parser.parse_args()
    try:
        options.run(options)
    except (ValueError, KeyError, OSError, RuntimeError, ImportError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
