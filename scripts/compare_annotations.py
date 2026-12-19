"""Compare two independent manual rep annotations and report disagreements."""
from __future__ import annotations

import argparse
import json
from functools import lru_cache
from pathlib import Path
from statistics import mean, median
from typing import Any

from scripts.annotate_reps import load_annotations


def compare_timestamps(
    annotator_a: list[int], annotator_b: list[int], tolerance_ms: int = 250
) -> dict[str, Any]:
    """Maximize one-to-one matches, then minimize total absolute timing error."""
    if tolerance_ms < 0:
        raise ValueError("tolerance_ms must be non-negative")
    a = sorted(int(value) for value in annotator_a)
    b = sorted(int(value) for value in annotator_b)
    if any(value < 0 for value in a + b):
        raise ValueError("timestamps must be non-negative")

    # State value: (number of matches, total absolute error, matched index pairs).
    @lru_cache(maxsize=None)
    def solve(i: int, j: int):
        if i >= len(a) or j >= len(b):
            return (0, 0, ())
        candidates = [solve(i + 1, j), solve(i, j + 1)]
        difference = abs(a[i] - b[j])
        if difference <= tolerance_ms:
            count, error, pairs = solve(i + 1, j + 1)
            candidates.append((count + 1, error + difference, ((i, j),) + pairs))
        # More matches wins; among ties, smaller total timing error wins.
        return min(candidates, key=lambda item: (-item[0], item[1], item[2]))

    matched_count, total_error, pairs = solve(0, 0)
    matched_a = {i for i, _ in pairs}
    matched_b = {j for _, j in pairs}
    matches = [
        {
            "annotator_a_timestamp_ms": a[i],
            "annotator_b_timestamp_ms": b[j],
            "absolute_difference_ms": abs(a[i] - b[j]),
        }
        for i, j in pairs
    ]
    unmatched_a = [value for i, value in enumerate(a) if i not in matched_a]
    unmatched_b = [value for j, value in enumerate(b) if j not in matched_b]
    precision = matched_count / len(a) if a else (1.0 if not b else 0.0)
    recall = matched_count / len(b) if b else (1.0 if not a else 0.0)
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )
    differences = [item["absolute_difference_ms"] for item in matches]
    return {
        "agreement_version": "0.1",
        "tolerance_ms": tolerance_ms,
        "annotator_a_count": len(a),
        "annotator_b_count": len(b),
        "matched_events": matched_count,
        "unmatched_annotator_a": unmatched_a,
        "unmatched_annotator_b": unmatched_b,
        "event_precision_a_to_b": precision,
        "event_recall_b_to_a": recall,
        "event_f1": f1,
        "mean_absolute_timestamp_difference_ms": mean(differences) if differences else None,
        "median_absolute_timestamp_difference_ms": median(differences) if differences else None,
        "matches": matches,
        "review_required": bool(unmatched_a or unmatched_b),
        "warning": (
            "Agreement statistics measure timestamp consistency only. They do not prove "
            "that either annotator is correct; disagreements require review and adjudication."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare two independent manual rep annotation CSV files."
    )
    parser.add_argument("--annotator-a", required=True, type=Path)
    parser.add_argument("--annotator-b", required=True, type=Path)
    parser.add_argument("--tolerance-ms", type=int, default=250)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report = compare_timestamps(
        load_annotations(args.annotator_a),
        load_annotations(args.annotator_b),
        args.tolerance_ms,
    )
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
