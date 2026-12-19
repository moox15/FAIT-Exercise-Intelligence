from src.validation.squat_assessment_report import build_squat_assessment_report


def test_report_never_invents_correct_or_incorrect_labels():
    report = build_squat_assessment_report(
        rep_summaries=[{"duration_seconds": 1.2}, {"duration_seconds": 1.1}],
        quality_status="data_quality_usable_for_measurements",
    )
    assert report["overall_status"] == "cannot_assess"
    assert report["completed_rep_count"] == 2
    assert all(item["status"] == "cannot_assess" for item in report["rep_results"])
    assert report["training_eligible"] is False


def test_live_report_includes_rep_count_but_abstains():
    report = build_squat_assessment_report(
        rep_summaries=[],
        completed_rep_count=5,
        quality_status="unknown",
        source="live_camera",
    )
    assert report["source"] == "live_camera"
    assert report["completed_rep_count"] == 5
    assert report["overall_label_ar"] == "لا يمكن الحكم على صحة الأداء حاليًا"
    assert report["quality_gate_passed"] is False


def test_zero_reps_is_still_not_a_form_verdict():
    report = build_squat_assessment_report(
        rep_summaries=[],
        quality_status="data_quality_usable_for_measurements",
    )
    assert report["completed_rep_count"] == 0
    assert report["overall_status"] == "cannot_assess"
