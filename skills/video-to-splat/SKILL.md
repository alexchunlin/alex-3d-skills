---
name: video-to-splat
description: Reconstruct a stationary object or scene from a moving phone video locally. Use for Gaussian splats, sparse point clouds, orbitable previews and rough CAD fit references.
---

# Video to Gaussian splat

Use FFmpeg to sample the clip, CPU PyCOLMAP to recover cameras and coloured points, and Brush to train a Gaussian PLY on the local GPU. If the user wants a point cloud, stop after the camera solve. The footage and generated assets can stay on the machine throughout.

## Run

Set `SKILL` to this skill directory. Put FFmpeg on PATH. In a Python virtual environment install `pycolmap==4.2.1` and `plyfile==1.1.5`. For a splat, use the Brush v0.3.0 CLI for the host platform and a supported GPU. The released Apple Silicon binary is named `brush_app`. [PyCOLMAP](https://github.com/colmap/colmap/tree/main/python) · [Brush binaries](https://github.com/ArthurBrussee/brush/releases/tag/v0.3.0)

```sh
python "$SKILL/scripts/video_to_splat.py" solve "phone clip.mp4" scan
python "$SKILL/scripts/video_to_splat.py" train scan scan/preview --brush /path/to/brush_app
```

- Choose one continuous shot of a stationary subject. A sideways or orbiting camera move gives parallax. A fixed camera panning in place gives little depth. Use one lens and zoom setting for the shared-intrinsics solve. Trim cuts, motion blur and long static lead-ins. Multiple elevations help cover surfaces hidden in a single pass.
- `solve` samples at 4 fps by default. Set `--fps` for the speed of the camera move and clip duration. It uses sequential matching, selects the component with the most registered frames, writes `scan/points.ply`, and pairs undistorted images with their updated cameras in `scan/dataset`. Open the sparse PLY in CloudCompare or MeshLab. Use a fresh work directory for a changed sample.
- Inspect registered versus extracted frames, reprojection error in pixels, the recovered camera trajectory and the subject's coverage in the cloud. A sharp background can register even when the subject has few points. If coverage breaks mid-orbit, inspect the frames around the break, then try denser sampling or a better pass before training.
- `train` uses the existing dataset and a new output directory, so a GPU failure or a different training budget does not cost another solve. The default 3,500 steps reproduce the quick preview preset. `--steps` changes the budget. Deliver `scan/preview/splat.ply`. The helper checks for Gaussian colour, opacity, scales and rotation. With at least 24 registered views it holds out every 23rd image and exports evaluation renders. Compare each `eval_<steps>/<frame>.png` with `scan/dataset/images/<frame>.jpg` and orbit around the sides the user needs.

## Isolate the subject and inspect it

If the room dominates, mark loose rectangles around the **whole** subject in several separated, registered views. Use native pixels from `scan/dataset/images`, with the origin at top left. If marking on a resized preview, convert its coordinates back to the undistorted image dimensions. Save a JSON object keyed by the actual filenames, for example `{"000001.jpg":[90,20,1040,665],"000025.jpg":[140,30,1130,670]}`. The numbers are illustrative. Keep thin bars and protrusions inside every box.

```sh
python "$SKILL/scripts/crop_views.py" scan/dataset scan/preview/splat.ply boxes.json subject.ply
python "$SKILL/scripts/crop_views.py" scan/dataset scan/points.ply boxes.json subject-points.ply
```

The crop intersects the viewing cones at Gaussian or point centres and preserves the PLY fields. Inspect the retained count and orbit the result. Background inside all cones can survive, and a large Gaussian can extend beyond its centre. Keep the full exports for another crop.

For a shareable single-file viewer, convert the **Gaussian** PLY with the optional PlayCanvas CLI (Node.js 22 or newer). Choose a registered frame that shows the subject clearly. The settings helper uses its camera pose and the visible subject depth for the initial orbit view. Replace the example frame below with your chosen filename. npm downloads the tool on first use. An installed `splat-transform` binary also works offline. [SplatTransform](https://github.com/playcanvas/splat-transform)

```sh
python "$SKILL/scripts/viewer_settings.py" scan/dataset subject.ply 000025.jpg viewer.json
npx --yes --package=@playcanvas/splat-transform@3.12.0 splat-transform subject.ply --viewer-settings viewer.json orbit.html
```

## Using the scan around existing CAD

The solve has arbitrary scale and orientation. Fit a similarity transform using identifiable landmarks and a known physical dimension. Save the transform and apply it to the **point cloud** used in CAD. Validate it on a second dimension or held-out landmarks and record the residual in real units. A trained splat also carries anisotropic scale, orientation and directional colour, so use a splat-aware transform if the rendered asset needs aligning. Reflective hardware, thin cables, hidden faces and other poses of a moving mechanism need separate physical clearance allowances.
