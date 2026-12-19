# Unified Session Validation Pipeline v0.1

## Purpose

The session pipeline combines the existing temporal pose-stream audit and camera/framing audit into one deterministic, conservative session-level data-quality decision.

It is a quality gate, not an exercise-form classifier, scientific validation result, or medical assessment.

## Component checks

- Temporal audit: frame ordering, timestamp intervals, pose availability, expected landmark coverage, visibility, and configured presence confidence.
- Camera audit: operator-declared view, required image-space landmarks, visibility, frame-edge proximity, and in-frame coverage.

The component reports remain available in the exported quality JSON. The unified report records each issue with its source component so the UI can explain the reason without losing provenance.

## Session decisions

| Status | Meaning | Measurement display |
|---|---|---|
| `data_quality_usable_for_measurements` | Both component audits explicitly returned their expected usable statuses | Allowed by this data-quality gate only |
| `review_required` | Either component requests review, or a component returns an unknown status | Blocked |
| `insufficient_data` | The temporal audit reports insufficient data | Blocked |

The gate fails closed: missing or unexpected component statuses do not grant measurement display.

## Safety and interpretation

- `measurements_display_allowed` only controls whether experimental measurements and rep summaries may be shown.
- `automated_form_assessment_permitted` is always false.
- `safety_gate_replaced` is always false.
- The independent safety gate remains authoritative and must be applied separately.
- A usable data-quality status does not prove correct, safe, or biomechanically valid exercise technique.
- Camera orientation is still declared by the operator; it is not automatically classified.
- Corrective coaching, form verdicts, and aggregate scores remain disabled.

## Arabic interface

The Streamlit UI displays the unified session status and deduplicated issue explanations in Arabic. The exported JSON retains stable machine-readable issue codes and component provenance.

## Validation

The module has unit tests for usable, review, insufficient, unknown-status, invalid-input, issue-provenance, and safety-boundary behavior. These tests must pass in CI and on the target environment before the pipeline is considered operationally verified.
