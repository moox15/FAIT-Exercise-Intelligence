"""Keyboard-driven manual annotation of squat movement-phase intervals."""
from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
from typing import Any

PHASES = {
    "1": "setup",
    "2": "descent",
    "3": "bottom_transition",
    "4": "ascent",
    "5": "return_to_top",
}
COLUMNS = [
    "rep_index", "phase", "start_ms", "end_ms",
    "annotator_id", "protocol_version", "notes",
]


def validate_segments(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized = []
    for index, raw in enumerate(segments, 1):
        try:
            rep_index = int(raw["rep_index"])
            start_ms = int(raw["start_ms"])
            end_ms = int(raw["end_ms"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Segment {index}: rep_index/start_ms/end_ms must be integers") from exc
        phase = str(raw.get("phase", "")).strip()
        if rep_index < 1:
            raise ValueError(f"Segment {index}: rep_index must be >= 1")
        if phase not in set(PHASES.values()):
            raise ValueError(f"Segment {index}: unknown phase {phase!r}")
        if start_ms < 0 or end_ms <= start_ms:
            raise ValueError(f"Segment {index}: expected 0 <= start_ms < end_ms")
        normalized.append({
            "rep_index": rep_index, "phase": phase,
            "start_ms": start_ms, "end_ms": end_ms,
            "annotator_id": str(raw.get("annotator_id", "")).strip(),
            "protocol_version": str(raw.get("protocol_version", "phase-v1")).strip(),
            "notes": str(raw.get("notes", "")).strip(),
        })

    ordered = sorted(normalized, key=lambda item: (item["start_ms"], item["end_ms"]))
    for previous, current in zip(ordered, ordered[1:]):
        if current["start_ms"] < previous["end_ms"]:
            raise ValueError(
                f"Overlapping intervals: {previous['start_ms']}-{previous['end_ms']} "
                f"and {current['start_ms']}-{current['end_ms']}"
            )
    return sorted(normalized, key=lambda item: (item["rep_index"], item["start_ms"]))


def load_segments(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not set(COLUMNS).issubset(reader.fieldnames):
            raise ValueError("Phase CSV must contain columns: " + ", ".join(COLUMNS))
        return validate_segments(list(reader))


def save_segments(path: Path, segments: list[dict[str, Any]]) -> None:
    values = validate_segments(segments)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(values)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def run_annotation(video_path: Path, output_path: Path, annotator_id: str,
                   step_frames: int = 1) -> None:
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

    segments = load_segments(output_path)
    rep_index = max((item["rep_index"] for item in segments), default=0) + 1
    selected_phase = "setup"
    pending_start: int | None = None
    frame_index = 0
    window = "FAIT Phase Annotator"
    print("\nFAIT Phase Annotation")
    print("1-5 select phase | B set interval start | E finish/save interval")
    print("R next repetition | U undo last segment | J/L +/-1 frame")
    print("A/D +/-10 frames | Q save and quit")
    print("Phases: setup, descent, bottom_transition, ascent, return_to_top")
    print("Review the original video without relying on model predictions where possible.")

    try:
        cv2.namedWindow(window, cv2.WINDOW_NORMAL)
        while True:
            frame_index = max(0, min(frame_index, total_frames - 1))
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            ok, frame = capture.read()
            if not ok:
                print(f"Could not decode frame {frame_index}; stopping.")
                break
            timestamp = round(frame_index * 1000.0 / fps)
            phase_lines = [f"{key}: {value}" for key, value in PHASES.items()]
            lines = [
                f"Frame {frame_index + 1}/{total_frames} | {timestamp} ms",
                f"Rep {rep_index} | Selected: {selected_phase} | Segments: {len(segments)}",
                f"Pending start: {pending_start if pending_start is not None else 'none'}",
                "1-5 phase | B start | E end/save | R next rep | U undo | Q quit",
            ] + phase_lines
            for index, line in enumerate(lines):
                cv2.putText(frame, line, (12, 24 + index * 24),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (40, 230, 80), 2,
                            cv2.LINE_AA)
            cv2.imshow(window, frame)
            key = cv2.waitKeyEx(0)
            code = key & 0xFF
            if code == ord("q"):
                break
            if code in (ord("1"), ord("2"), ord("3"), ord("4"), ord("5")):
                if pending_start is not None:
                    print("Finish or cancel the pending interval before changing phase.")
                else:
                    selected_phase = PHASES[chr(code)]
            elif code == ord("b"):
                if pending_start is not None:
                    print("An interval is already open; press E or Q first.")
                else:
                    pending_start = timestamp
                    print(f"Start {selected_phase} at {timestamp} ms")
            elif code == ord("e"):
                if pending_start is None:
                    print("No pending start. Press B first.")
                elif timestamp <= pending_start:
                    print("End must be later than start; move forward and press E.")
                else:
                    candidate = {
                        "rep_index": rep_index, "phase": selected_phase,
                        "start_ms": pending_start, "end_ms": timestamp,
                        "annotator_id": annotator_id,
                        "protocol_version": "phase-v1", "notes": "",
                    }
                    try:
                        updated = validate_segments(segments + [candidate])
                    except ValueError as exc:
                        print(f"Segment rejected: {exc}")
                    else:
                        segments = updated
                        save_segments(output_path, segments)
                        pending_start = None
                        print(f"Saved {selected_phase}: {candidate['start_ms']}-{timestamp} ms")
            elif code == ord("r"):
                if pending_start is None:
                    rep_index += 1
                    print(f"Now annotating rep {rep_index}")
                else:
                    print("Finish the pending interval before starting another rep.")
            elif code == ord("u"):
                if segments:
                    removed = segments.pop()
                    save_segments(output_path, segments)
                    print(f"Removed: {removed['phase']} rep {removed['rep_index']}")
                else:
                    print("No segment to undo.")
            elif code == ord("j"):
                frame_index -= step_frames
            elif code == ord("l"):
                frame_index += step_frames
            elif code == ord("a"):
                frame_index -= step_frames * 10
            elif code == ord("d"):
                frame_index += step_frames * 10
    finally:
        save_segments(output_path, segments)
        capture.release()
        cv2.destroyAllWindows()
        print(f"Saved {len(segments)} phase intervals to {output_path}")
        if pending_start is not None:
            print("An unfinished interval was not saved; restart from its start frame.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Manually annotate non-overlapping squat movement-phase intervals."
    )
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--annotator-id", required=True,
                        help="Pseudonymous reviewer ID; do not use a real name or email.")
    parser.add_argument("--step-frames", type=int, default=1)
    args = parser.parse_args()
    if not args.video.is_file():
        parser.error(f"Video does not exist: {args.video}")
    if args.step_frames < 1:
        parser.error("--step-frames must be >= 1")
    if not args.annotator_id.strip():
        parser.error("--annotator-id must not be empty")
    run_annotation(args.video, args.output, args.annotator_id, args.step_frames)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
