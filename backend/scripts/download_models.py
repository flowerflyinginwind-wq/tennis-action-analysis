"""Download MediaPipe assets for offline use."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.cv.pose import download_pose_model, pose_model_path, pose_model_ready  # noqa: E402


def main() -> int:
    path = pose_model_path()
    if pose_model_ready():
        print(f"Pose model already present: {path}")
        return 0

    print("Downloading pose_landmarker_lite.task (one-time, ~6 MB)...")
    try:
        download_pose_model()
    except Exception as exc:
        print(f"Download failed: {exc}")
        print("Connect to the internet and run: python scripts/download_models.py")
        return 1

    print(f"Saved to {path}")
    print("Offline analysis is ready — no internet required for future runs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
