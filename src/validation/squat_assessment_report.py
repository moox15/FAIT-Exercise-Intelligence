"""User-facing squat assessment report with conservative abstention."""
from __future__ import annotations

from typing import Any, Mapping, Sequence


def build_squat_assessment_report(
    *,
    rep_summaries: Sequence[Mapping[str, Any]],
    quality_status: str,
    source: str = "uploaded_video",
    model_version: str | None = None,
    completed_rep_count: int | None = None,
) -> dict[str, Any]:
    """Build a clear report without fabricating correctness labels.

    The current squat definition is draft and there is no validated form model.
    Rep boundaries and measurement quality are not evidence of correct form.
    """
    quality_ok = quality_status == "data_quality_usable_for_measurements"
    rep_count = len(rep_summaries) if completed_rep_count is None else max(0, int(completed_rep_count))
    reps = []
    for index in range(1, rep_count + 1):
        summary = rep_summaries[index - 1] if index <= len(rep_summaries) else {}
        reps.append({
            "rep_number": index,
            "status": "cannot_assess",
            "label_ar": "غير محسوم",
            "reason": "no_validated_squat_form_assessor",
            "measurements_available": bool(summary),
        })

    return {
        "schema_version": "fait_squat_assessment_v1",
        "exercise_id": "bodyweight_squat",
        "source": source,
        "overall_status": "cannot_assess",
        "overall_label_ar": "لا يمكن الحكم على صحة الأداء حاليًا",
        "summary_ar": (
            "تم تحليل الحركة واستخراج القياسات، لكن نموذج تقييم صحة السكوات "
            "لم يُعتمد بعد. لذلك لن نصنّف الأداء إلى صحيح أو خطأ."
        ),
        "quality_status": quality_status,
        "quality_gate_passed": quality_ok,
        "completed_rep_count": rep_count,
        "rep_results": reps,
        "model": {
            "name": None,
            "version": model_version,
            "validated": False,
        },
        "training_eligible": False,
        "next_step_ar": (
            "سيُفعّل الحكم الآلي بعد بناء بيانات مرجعية موثوقة وتدريب النموذج "
            "واختباره على أشخاص لم يشاركوا في التدريب."
        ),
    }
