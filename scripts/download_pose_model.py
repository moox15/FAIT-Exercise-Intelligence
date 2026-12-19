"""Download the official MediaPipe Pose Landmarker Lite task model."""
from pathlib import Path
from urllib.request import urlopen

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
)
MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "pose_landmarker_lite.task"


def main() -> None:
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    if MODEL_PATH.exists() and MODEL_PATH.stat().st_size > 0:
        print(f"Model already exists: {MODEL_PATH}")
        return

    print(f"Downloading MediaPipe Pose Landmarker model to: {MODEL_PATH}")
    try:
        with urlopen(MODEL_URL, timeout=60) as response:
            data = response.read()
    except Exception as exc:
        raise SystemExit(f"Model download failed: {exc}") from exc

    if not data:
        raise SystemExit("Downloaded model file is empty.")

    MODEL_PATH.write_bytes(data)
    print(f"Download complete ({len(data):,} bytes).")


if __name__ == "__main__":
    main()
