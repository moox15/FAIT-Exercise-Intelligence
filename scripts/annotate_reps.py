"""Keyboard-driven manual video annotation for complete squat timestamps."""
from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
from typing import Iterable

CSV_COLUMN = "rep_completion_timestamp_ms"


def frame_timestamp_ms(frame_index: int, fps: float) -> int:
    if frame_index < 0:
        raise ValueError("frame_index must be non-negative")
    if fps <= 0:
        raise ValueError("fps must be positive")
    return round(frame_index * 1000.0 / fps)


def normalize_timestamps(values: Iterable[int]) -> list[int]:
    normalized = sorted(set(int(value) for value in values))
    if any(value < 0 for value in normalized):
        raise ValueError("timestamps must be non-negative")
    return normalized


def load_annotations(path: Path) -> list[int]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or CSV_COLUMN not in reader.fieldnames:
            raise ValueError(f"Annotation CSV must contain {CSV_COLUMN} column")
        values = []
        for line_number, row in enumerate(reader, 2):
            raw = (row.get(CSV_COLUMN) or "").strip()
            if not raw:
                continue
            try:
                values.append(int(raw))
            except ValueError as exc:
                raise ValueError(
                    f"Invalid integer timestamp on CSV line {line_number}: {raw!r}"
                ) from exc
    return normalize_timestamps(values)


def save_annotations(path: Path, timestamps: Iterable[int]) -> None:
    values = normalize_timestamps(timestamps)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=[CSV_COLUMN])
            writer.writeheader()
            for timestamp in values:
                writer.writerow({CSV_COLUMN: timestamp})
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def run_annotation(video_path: Path, output_path: Path, step_frames: int = 1) -> None:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("OpenCV is required. Install requirements.txt first.") from exc

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    if fps <= 0 or total_frames <= 0:
        capture.release()
        raise RuntimeError("Video metadata is invalid: FPS or frame count is unavailable.")

    timestamps = load_annotations(output_path)
    frame_index = 0
    window_name = "FAIT Ground Truth Annotator"
    print("\nFAIT Manual Annotation")
    print("SPACE: mark current frame as completed rep")
    print("Z: undo latest timestamp | J/L: move backward/forward")
    print("A/D: move backward/forward by 10 frames | Q: save and quit")
    print("Annotate the instant the participant returns to the agreed top position.")
    print(f"Video: {video_path} | FPS: {fps:.3f} | Frames: {total_frames}")
    print(f"Existing annotations loaded: {len(timestamps)}\n")

    try:
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        while True:
            frame_index = max(0, min(frame_index, total_frames - 1))
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            ok, frame = capture.read()
            if not ok:
                print(f"Could not decode frame {frame_index}; stopping.")
                break

            timestamp = frame_timestamp_ms(frame_index, fps)
            lines = [
                f"Frame {frame_index + 1}/{total_frames} | {timestamp} ms",
                f"Annotations: {len(timestamps)}",
                "SPACE mark | Z undo | J/L +/-1 frame | A/D +/-10 | Q save & quit",
            ]
            for index, line in enumerate(lines):
                cv2.putText(frame, line, (16, 30 + index * 28),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (40, 230, 80), 2,
                            cv2.LINE_AA)
            cv2.imshow(window_name, frame)
            key = cv2.waitKeyEx(0)
            key_code = key & 0xFF

            if key_code == ord("q"):
                break
            if key_code == ord(" "):
                if timestamp not in timestamps:
                    timestamps.append(timestamp)
                    timestamps.sort()
                    save_annotations(output_path, timestamps)
                    print(f"Marked: {timestamp} ms (total {len(timestamps)})")
                else:
                    print(f"Timestamp already annotated: {timestamp} ms")
            elif key_code == ord("z"):
                if timestamps:
                    removed = timestamps.pop()
                    save_annotations(output_path, timestamps)
                    print(f"Removed latest timestamp: {removed} ms")
                else:
                    print("No annotation to undo.")
            elif key_code == ord("j"):
                frame_index -= step_frames
            elif key_code == ord("l"):
                frame_index += step_frames
            elif key_code == ord("a"):
                frame_index -= step_frames * 10
            elif key_code == ord("d"):
                frame_index += step_frames * 10
    finally:
        save_annotations(output_path, timestamps)
        capture.release()
        cv2.destroyAllWindows()
        print(f"Saved {len(timestamps)} annotations to: {output_path}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Manually annotate complete repetition timestamps from a video."
    )
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path,
                        help="Ground-truth CSV output; existing annotations are resumed.")
    parser.add_argument("--step-frames", type=int, default=1,
                        help="Frames to move with J/L (default: 1).")
    args = parser.parse_args()
    if args.step_frames < 1:
        parser.error("--step-frames must be >= 1")
    if not args.video.is_file():
        parser.error(f"Video does not exist: {args.video}")
    run_annotation(args.video, args.output, args.step_frames)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
