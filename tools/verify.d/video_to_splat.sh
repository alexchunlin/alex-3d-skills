# Sparse versus Gaussian PLY and multi-view cropping. A GPU is unnecessary for these checks.
# watch: skills/video-to-splat/** tools/verify.d/video_to_splat_cases.py
splat_python=${SPLAT_PYTHON:-python3}
if "$splat_python" -I -c 'import pycolmap, plyfile' >/dev/null 2>&1; then
  if "$splat_python" -I "$ROOT/tools/verify.d/video_to_splat_cases.py" "$ROOT"; then
    ok "video-to-splat: projection, vertex attributes, empty crops and sparse PLY negative control"
  else
    bad "video-to-splat: crop or PLY check failed"
  fi
else
  nochecks "video-to-splat: set SPLAT_PYTHON to the skill venv to run its reconstruction-format checks"
fi
