"""FAIT Exercise Intelligence — lightweight Arabic web UI."""
from __future__ import annotations
import json, tempfile
from pathlib import Path
import cv2
import numpy as np
import mediapipe as mp
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

from src.pose.landmark_adapter import mediapipe_landmarks_to_named
from src.kinematics.exercise_features import extract_squat_kinematics
from src.kinematics.biomechanical_features import (
    SquatRepFeatureAccumulator,
    extract_squat_biomechanical_features,
)
from src.kinematics.squat_state_machine import SquatRepCounter
from src.ingestion.temporal_quality import audit_pose_stream, make_temporal_quality_record
from src.validation.camera_view import audit_camera_view
from src.validation.session_pipeline import build_session_validation_report
from src.feedback.session_feedback import build_session_feedback, build_feedback_audio
from src.dataset.assessment_dataset import build_dataset_bundle, assessment_stub
from src.validation.squat_assessment_report import build_squat_assessment_report

ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "models" / "pose_landmarker_lite.task"
POSE_CONNECTIONS = mp.tasks.vision.PoseLandmarksConnections.POSE_LANDMARKS

def landmark_record(index, lm, coordinate_space="image_normalized"):
    item = {"id": index, "x": float(lm.x), "y": float(lm.y), "z": float(lm.z), "coordinate_space": coordinate_space}
    for key in ("visibility", "presence"):
        value = getattr(lm, key, None)
        if value is not None: item[key] = float(value)
    return item

def draw_pose(frame, landmarks):
    h, w = frame.shape[:2]
    points = {}
    for i, lm in enumerate(landmarks):
        x, y = int(lm.x * w), int(lm.y * h)
        points[i] = (x, y)
        visibility = getattr(lm, "visibility", 1.0)
        if visibility is None or visibility >= 0.35:
            cv2.circle(frame, (x, y), max(3, w // 320), (70, 220, 150), -1, cv2.LINE_AA)
    for edge in POSE_CONNECTIONS:
        a, b = int(edge.start), int(edge.end)
        if a in points and b in points:
            cv2.line(frame, points[a], points[b], (255, 190, 85), max(2, w // 640), cv2.LINE_AA)

def draw_arabic_text(frame, text, position, *, font_size=24, fill=(245, 248, 255)):
    """Draw Arabic UI text on OpenCV frames using Pillow and an available Arabic font."""
    candidates = [
        ROOT / "assets" / "fonts" / "NotoSansArabic-Regular.ttf",
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"),
    ]
    font = ImageFont.load_default()
    for candidate in candidates:
        if candidate.is_file():
            try:
                font = ImageFont.truetype(str(candidate), font_size)
                break
            except OSError:
                continue
    image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(image)
    x, y = position
    # Shape Arabic glyphs and apply the Unicode bidirectional algorithm before
    # drawing. This avoids depending on Pillow's optional libraqm build.
    display_text = get_display(arabic_reshaper.reshape(text))
    draw.text((x, y), display_text, font=font, fill=fill, anchor="ra")
    return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


def analyze_video(video_bytes, suffix, progress, declared_camera_view):
    with tempfile.TemporaryDirectory(prefix="fait_ui_") as temp:
        source, output = Path(temp) / ("input" + suffix), Path(temp) / "annotated.mp4"
        source.write_bytes(video_bytes)
        cap = cv2.VideoCapture(str(source))
        if not cap.isOpened(): raise RuntimeError("تعذّر فتح الفيديو. جرّب MP4 أو ملف فيديو آخر.")
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not fps or fps <= 0 or fps > 120: fps = 25.0
        width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if width <= 0 or height <= 0:
            cap.release()
            raise RuntimeError("أبعاد الفيديو غير صالحة.")
        writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
        if not writer.isOpened():
            cap.release()
            raise RuntimeError("تعذّر إنشاء الفيديو الناتج.")
        records, quality_records, camera_frames, detected, frame_index = [], [], [], 0, 0
        rep_counter = SquatRepCounter()
        rep_accumulator = SquatRepFeatureAccumulator()
        rep_summaries = []
        previous_feature_record = None
        last_frame_timestamp_ms = None
        options = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL_PATH)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO, num_poses=1,
            min_pose_detection_confidence=0.5, min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5)
        try:
            with mp.tasks.vision.PoseLandmarker.create_from_options(options) as landmarker:
                while True:
                    ok, frame = cap.read()
                    if not ok: break
                    frame_index += 1
                    # Use the video's constant-FPS timeline, not processing wall-clock time.
                    # Variable-frame-rate videos require timestamp-aware preprocessing.
                    timestamp_ms = int((frame_index - 1) * 1000.0 / fps)
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    result = landmarker.detect_for_video(
                        mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), timestamp_ms)
                    if result.pose_landmarks:
                        pose = result.pose_landmarks[0]
                        camera_frames.append(mediapipe_landmarks_to_named(
                            pose, coordinate_space="normalized_image"))
                        draw_pose(frame, pose)
                        detected += 1
                        world_pose = result.pose_world_landmarks[0] if result.pose_world_landmarks else None
                        named_world = (mediapipe_landmarks_to_named(
                            world_pose, coordinate_space="mediapipe_world") if world_pose else {})
                        quality_records.append(make_temporal_quality_record(
                            frame_index - 1, timestamp_ms, named_world,
                            pose_available=bool(named_world)))
                        kinematics = extract_squat_kinematics(named_world)
                        knees = kinematics["angles"]
                        bilateral_valid = knees["left_knee"]["valid"] and knees["right_knee"]["valid"]
                        bilateral_mean = ((knees["left_knee"]["value_degrees"] +
                                           knees["right_knee"]["value_degrees"]) / 2.0
                                          if bilateral_valid else None)
                        if (last_frame_timestamp_ms is not None and
                                timestamp_ms - last_frame_timestamp_ms > rep_counter.max_gap_ms):
                            rep_accumulator.abort()
                        last_frame_timestamp_ms = timestamp_ms
                        rep_state = rep_counter.update(bilateral_mean,timestamp_ms,valid=bilateral_valid)
                        if rep_state["event"] in {
                            "descent_aborted", "rep_rejected_too_short",
                            "invalid_timestamp", "invalid_landmarks",
                            "invalid_angle", "angle_out_of_range",
                        }:
                            rep_accumulator.abort()
                        biomechanical = extract_squat_biomechanical_features(
                            kinematics, timestamp_ms, previous=previous_feature_record)
                        previous_feature_record = {
                            "timestamp_ms": timestamp_ms,
                            "features": biomechanical,
                        }
                        if rep_state["event"] == "descent_started":
                            rep_accumulator.start(timestamp_ms)
                        if rep_state["event"] == "returned_to_bottom":
                            # A fresh upward attempt starts after each return to the bottom.
                            rep_accumulator.start(timestamp_ms)
                        if rep_accumulator.start_timestamp_ms is not None:
                            rep_accumulator.update(timestamp_ms, rep_state["phase"], biomechanical)
                        if rep_state["event"] == "rep_completed":
                            rep_summaries.append(rep_accumulator.finish(timestamp_ms))
                        records.append({"schema_version":"0.4","frame_index":frame_index,
                            "timestamp_ms":timestamp_ms,"pose_provider":"mediapipe_pose_landmarker",
                            "landmark_schema":"mediapipe_pose_33","coordinate_space":"image_normalized",
                            "pose_detected":True,
                            "landmarks":[landmark_record(i, lm, "normalized_image") for i, lm in enumerate(pose)],
                            "world_landmarks":[landmark_record(i, lm, "mediapipe_world") for i, lm in enumerate(world_pose)] if world_pose else [],
                            "kinematics":kinematics,"biomechanical_features":biomechanical,
                            "rep_tracking":rep_state})
                        label, color = "تم رصد الجسم بنجاح · ٣٣ نقطة", (70, 220, 150)
                    else:
                        camera_frames.append({})
                        quality_records.append(make_temporal_quality_record(
                            frame_index - 1, timestamp_ms, {}, pose_available=False))
                        rep_accumulator.abort()
                        last_frame_timestamp_ms = timestamp_ms
                        rep_state = rep_counter.update(None,timestamp_ms,valid=False)
                        invalid_kinematics = {"angles": {}}
                        biomechanical = extract_squat_biomechanical_features(
                            invalid_kinematics, timestamp_ms, previous=previous_feature_record)
                        previous_feature_record = {
                            "timestamp_ms": timestamp_ms,
                            "features": biomechanical,
                        }
                        records.append({"schema_version":"0.4","frame_index":frame_index,
                            "timestamp_ms":timestamp_ms,"pose_provider":"mediapipe_pose_landmarker",
                            "landmark_schema":"mediapipe_pose_33","coordinate_space":"image_normalized",
                            "pose_detected":False,"biomechanical_features":biomechanical,
                            "rep_tracking":rep_state})
                        label, color = "لم يتم رصد الجسم في هذه اللقطة", (80, 170, 240)
                    cv2.rectangle(frame, (0,0), (width,46), (20,27,43), -1)
                    frame = draw_arabic_text(frame, label, (width - 16, 8), font_size=22, fill=color)
                    writer.write(frame)
                    if total > 0 and frame_index % 3 == 0: progress(min(frame_index / total, 1.0))
        finally:
            cap.release()
            writer.release()
        attempt_summaries = rep_counter.finalize(last_frame_timestamp_ms)
        quality_report = audit_pose_stream(
            quality_records,
            expected_landmarks=(
                "left_shoulder", "right_shoulder",
                "left_hip", "right_hip",
                "left_knee", "right_knee",
                "left_ankle", "right_ankle",
            ),
            minimum_landmark_coverage=1.0,
            min_visibility=0.5,
            require_visibility=True,
            min_presence=0.5,
        )
        camera_report = audit_camera_view(
            camera_frames,
            declared_view=declared_camera_view,
            allowed_views=("side", "front"),
            required_landmarks=(
                "left_shoulder", "right_shoulder",
                "left_hip", "right_hip",
                "left_knee", "right_knee",
                "left_ankle", "right_ankle",
            ),
            min_visibility=0.5,
            minimum_in_frame_coverage=0.90,
        )
        quality_report["camera_view_quality"] = camera_report
        session_validation = build_session_validation_report(
            quality_report, camera_report
        )
        quality_report["session_validation"] = session_validation
        # Preserve the existing temporal status contract for downstream UI
        # while using the unified report as the authoritative measurement gate.
        if session_validation["status"] == "review_required":
            quality_report["status"] = "review_required"
        elif session_validation["status"] == "insufficient_data":
            quality_report["status"] = "insufficient_data"
        # Add trainee rep/phase overlays only after both audits pass.
        if session_validation["measurements_display_allowed"]:
            measured_output = Path(temp) / "annotated_with_metrics.mp4"
            metric_cap = cv2.VideoCapture(str(output))
            metric_writer = cv2.VideoWriter(
                str(measured_output), cv2.VideoWriter_fourcc(*"mp4v"),
                fps, (width, height)
            )
            if metric_cap.isOpened() and metric_writer.isOpened():
                metric_index = 0
                while True:
                    ok, metric_frame = metric_cap.read()
                    if not ok:
                        break
                    state = records[metric_index].get("rep_tracking", {}) if metric_index < len(records) else {}
                    phase_labels = {
                        "waiting_for_top": "في انتظار وضع البداية",
                        "setup": "وضع البداية",
                        "descent": "النزول",
                        "bottom_transition": "أدنى نقطة",
                        "ascent": "الصعود",
                        "return_to_top": "العودة لوضع البداية",
                    }
                    phase_text = phase_labels.get(state.get("phase"), "غير معروف")
                    count_text = f"العدات: {state.get('rep_count', 0)}  |  المرحلة: {phase_text}"
                    cv2.rectangle(metric_frame, (0,46), (width,116), (20,27,43), -1)
                    metric_frame = draw_arabic_text(metric_frame, count_text, (width - 16, 48), font_size=22, fill=(90,235,190))
                    if state.get("event") == "rep_completed":
                        metric_frame = draw_arabic_text(metric_frame, "اكتملت عدة", (width - 16, 84), font_size=20, fill=(90,235,190))
                    metric_writer.write(metric_frame)
                    metric_index += 1
            metric_cap.release()
            metric_writer.release()
            if measured_output.is_file() and measured_output.stat().st_size > 0:
                measured_output.replace(output)
        return (output.read_bytes(),
                "\n".join(json.dumps(r, separators=(",",":")) for r in records),
                frame_index, detected, rep_summaries, attempt_summaries, quality_report)
def quality_issue_ar(issue):
    labels = {
        "empty_stream": "لا توجد بيانات حركة في الفيديو.",
        "fewer_than_two_frames": "عدد الإطارات غير كافٍ للتحليل.",
        "frame_index_gaps_observed": "لوحظت فجوات في تسلسل إطارات الفيديو.",
        "non_monotonic_order": "ترتيب الإطارات أو التوقيت غير منتظم.",
        "pose_not_detected_in_some_frames": "لم يتم رصد الجسم في بعض الإطارات.",
        "timestamp_gap_exceeds_configured_limit": "توجد فجوة زمنية أكبر من الحد المسموح.",
        "cadence_deviates_from_configured_fps": "معدل الإطارات يختلف عن المعدل المحدد.",
        "mean_landmark_coverage_below_configured_minimum": "تغطية نقاط الجسم أقل من الحد المطلوب.",
        "landmark_visibility_below_configured_minimum": "مستوى ظهور بعض نقاط الجسم أقل من المطلوب.",
        "required_landmark_visibility_missing": "بيانات ظهور بعض النقاط المطلوبة مفقودة.",
        "landmark_presence_below_configured_minimum": "مستوى توافر بعض نقاط الجسم أقل من المطلوب.",
        "required_landmark_presence_missing": "بيانات توافر بعض النقاط المطلوبة مفقودة.",
        "declared_camera_view_not_supported": "زاوية التصوير المختارة غير مدعومة لهذا التمرين.",
        "no_camera_frames_available": "لم تتوفر إطارات لفحص زاوية التصوير.",
        "required_image_landmarks_missing": "بعض نقاط الجسم المطلوبة غير ظاهرة.",
        "required_landmarks_near_or_outside_frame_boundary": "بعض نقاط الجسم قريبة من حافة الصورة أو خارجها.",
        "image_landmark_visibility_below_minimum": "وضوح بعض نقاط الجسم أقل من الحد المطلوب.",
        "in_frame_landmark_coverage_below_minimum": "ظهور نقاط الجسم داخل الإطار أقل من النسبة المطلوبة.",
        "landmark_visibility_missing": "بيانات ظهور بعض النقاط المطلوبة مفقودة.",
    }
    return labels.get(issue, "ملاحظة جودة تحتاج إلى مراجعة.")


def camera_view_ar(view):
    return {
        "side": "جانبية",
        "front": "أمامية",
        "oblique": "مائلة",
        "unknown": "غير معروفة",
    }.get(view, "غير معروفة")


st.set_page_config(page_title="FAIT | مساعد التدريب الذكي", page_icon="🏃", layout="wide")
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;500;600;700;800;900&display=swap');
:root{--bg:#080f1d;--surface:#101b2d;--surface2:#14233a;--line:#263b57;--muted:#94a8c2;--text:#edf4ff;--mint:#5ee0b4;--blue:#78aaff}
html,body,[class*="css"]{font-family:'Cairo',sans-serif;direction:rtl;text-align:right}
.stApp,[data-testid="stAppViewContainer"]{background:radial-gradient(ellipse at 82% -10%,#1b3657 0%,#0b1424 42%,#080f1d 100%);color:var(--text);direction:rtl}
.block-container{max-width:1320px;padding:2.2rem 2.5rem 4rem}
#MainMenu,footer{visibility:hidden}
header[data-testid="stHeader"]{background:transparent}
h1,h2,h3,h4{color:#f5f8ff!important;font-weight:800!important;letter-spacing:-.4px}
h1{font-size:2.35rem!important} h2{font-size:1.55rem!important} h3{font-size:1.2rem!important}
p,li,label,.stMarkdown{color:#d6e1f0}
small,.stCaption,.stCaption p{color:var(--muted)!important}
hr{border-color:#263951!important;margin:2rem 0}
.hero{position:relative;overflow:hidden;padding:34px 38px;border:1px solid #2a4566;border-radius:26px;background:linear-gradient(115deg,rgba(22,48,78,.98),rgba(12,24,42,.96) 65%,rgba(14,40,53,.95));margin:0 0 26px;box-shadow:0 22px 60px rgba(0,0,0,.2)}
.hero:after{content:"";position:absolute;width:280px;height:280px;border-radius:50%;border:1px solid rgba(94,224,180,.13);left:-70px;top:-130px;box-shadow:0 0 0 28px rgba(94,224,180,.025),0 0 0 58px rgba(94,224,180,.02)}
.eyebrow,.live-kicker{color:var(--mint);font-size:12px;font-weight:800;letter-spacing:1.6px}
.hero h1{font-size:36px!important;margin:8px 0 7px!important}
.hero p{color:#b8c8dc;margin:0;font-size:15px;max-width:760px}
.live-shell{padding:23px 28px;border:1px solid #2a4566;border-radius:20px;background:linear-gradient(110deg,#132943,#101d30);margin:10px 0 18px}
.live-title{color:#f4f8ff;font-size:22px;font-weight:800;margin:4px 0}
.live-subtitle{color:#aebdd2;font-size:14px;margin:0}
.panel,[data-testid="stVerticalBlockBorderWrapper"]{border:1px solid var(--line);border-radius:18px;background:rgba(15,27,45,.78);padding:18px}
[data-testid="stMetric"]{background:linear-gradient(145deg,#142640,#101d30);border:1px solid #2b4563;padding:17px 18px;border-radius:17px;box-shadow:0 8px 22px rgba(0,0,0,.12)}
[data-testid="stMetricLabel"]{color:#aebfd4!important;font-weight:700}
[data-testid="stMetricValue"]{color:var(--mint)!important;font-weight:800}
[data-testid="stMetricDelta"]{font-size:12px}
.stButton>button,.stDownloadButton>button{border:1px solid #3a5977;border-radius:13px;min-height:46px;font-weight:800;color:#eaf5ff;background:linear-gradient(135deg,#1c3855,#172b43);transition:all .18s ease}
.stButton>button:hover,.stDownloadButton>button:hover{border-color:var(--mint);color:#fff;transform:translateY(-1px);background:linear-gradient(135deg,#214763,#193c47)}
.stButton>button[kind="primary"]{background:linear-gradient(110deg,#16a77d,#42d5a4);color:#06241d;border:0}
.stButton>button:disabled{opacity:.42}
[data-testid="stFileUploader"]{background:#0d192a;border:1px dashed #45617f;border-radius:17px;padding:14px}
[data-testid="stFileUploader"] section{border:0}
[data-testid="stFileUploader"] button{border-radius:10px}
.stSelectbox>div>div,.stTextInput>div>div,.stNumberInput>div>div{background:#0d192a;border:1px solid #304762;border-radius:12px;color:#edf4ff}
[data-baseweb="select"]>div{background:#0d192a;border-color:#304762}
.stAlert{border-radius:14px;border:1px solid #344b67;background:#12243a}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid #2a405c;border-radius:14px;overflow:hidden}
[data-testid="stExpander"]{border:1px solid #2a405c;border-radius:14px;background:#101e31}
[data-testid="stExpander"] summary{font-weight:700}
[data-testid="stTabs"] button{font-weight:800;color:#aebfd4}
[data-testid="stTabs"] button[aria-selected="true"]{color:var(--mint);border-bottom-color:var(--mint)}
[data-testid="stVideo"],[data-testid="stAudio"]{border-radius:16px;overflow:hidden}
.stProgress>div>div>div>div{background:linear-gradient(90deg,#20b98a,#74e7bd)}
.stCaption{font-size:12px}
.live-status{padding:16px 18px;border:1px solid #31506e;border-radius:15px;background:linear-gradient(120deg,#132a43,#112237);color:#dce9f7;margin:12px 0}
.live-status strong{color:var(--mint);font-size:16px}
.live-hint{padding:13px 15px;border-radius:13px;background:#142943;color:#c2d2e6;font-size:13px}
.note{color:#9fb0c7;font-size:12px}
code,pre{direction:ltr;text-align:left}
@media(max-width:800px){.block-container{padding:1rem 1rem 3rem}.hero{padding:24px}.hero h1{font-size:28px!important}.live-shell{padding:18px}}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero" dir="rtl">
<div class="eyebrow">FAIT / MOVEMENT INTELLIGENCE</div>
<h1>مساحة تحليل الحركة الذكية</h1>
<p>حلّل جلسات التمرين، راقب نقاط الجسم والزوايا، وراجع جودة البيانات من لوحة واحدة — مع فصل واضح بين القياس التجريبي وتقييم الأداء.</p>
</div>""", unsafe_allow_html=True)


st.markdown("""
<div class="live-shell" dir="rtl">
  <div class="live-kicker">FAIT TRAINING STUDIO · LIVE SESSION</div>
  <div class="live-title">ابدأ تمرينك — وشوف جسمك مباشرة</div>
  <div class="live-subtitle">الكاميرا في الواجهة، والإرشادات على جنبك. النظام يتابع ظهور جسمك ومراحل حركة السكوات لحظيًا.</div>
</div>
""", unsafe_allow_html=True)
live_view = st.selectbox("زاوية التصوير", ["side", "front", "oblique", "unknown"], format_func=lambda value: {"side": "جانبي", "front": "أمامي", "oblique": "مائل", "unknown": "غير محدد"}[value], key="live_camera_view")
if live_view != "side":
    st.info("لعدّ السكوات في النسخة الحالية، اختار تصوير جانبي ثابت. باقي الزوايا غير مدعومة للعدّ التجريبي.")
if not MODEL_PATH.is_file():
    st.warning("ملف MediaPipe غير موجود. نفّذ: python scripts/download_pose_model.py")
else:
    from streamlit_webrtc import RTCConfiguration, WebRtcMode, webrtc_streamer
    from src.live_camera import LiveSquatProcessor
    camera_col, coach_col = st.columns([2.15, 1], gap="large")
    with camera_col:
        st.markdown("#### 📷 الكاميرا المباشرة")
        live_ctx = webrtc_streamer(key="fait_live_squat_camera", mode=WebRtcMode.SENDRECV, video_processor_factory=lambda: LiveSquatProcessor(str(MODEL_PATH), declared_view=live_view), media_stream_constraints={"video": True, "audio": False}, rtc_configuration=RTCConfiguration({"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]}), async_processing=True)
        st.caption("خلّي الكاميرا ثابتة، واظهر جسمك كاملًا من الكتف لحد القدم.")
    with coach_col:
        st.markdown("#### 🧭 مساعدك أثناء التمرين")
        @st.fragment(run_every="500ms")
        def render_live_metrics():
            processor = live_ctx.video_processor
            if processor is None:
                st.markdown("**جاهز للبدء؟**")
                st.info("اضغط Start واسمح للمتصفح باستخدام الكاميرا. قف على بُعد يسمح بظهور جسمك كاملًا.")
                st.markdown("**قبل ما تبدأ**")
                st.markdown("- خلي الموبايل/اللابتوب ثابت.")
                st.markdown("- خلي التصوير جانبيًا.")
                st.markdown("- تأكد إن الركبتين والقدمين ظاهرين.")
                return
            snapshot = processor.snapshot()
            st.session_state["fait_live_latest_snapshot"] = snapshot
            phase = snapshot.get("phase", "waiting_for_top")
            cues = {
                "waiting_for_top": ("ابدأ من الوقوف", "قف مستقيمًا واثبت لحظة حتى يلتقط النظام وضع البداية."),
                "setup": ("أنت في وضع البداية", "ابدأ النزول بهدوء عندما تكون مستعدًا."),
                "descent": ("مرحلة النزول", "استمر في النزول بتحكم، وحافظ على ثبات الكاميرا."),
                "bottom_transition": ("نقطة تغيير الاتجاه", "ابدأ الصعود تدريجيًا من غير حركة مفاجئة."),
                "ascent": ("مرحلة الصعود", "واصل الصعود حتى ترجع لوضع الوقوف."),
                "return_to_top": ("العودة للوقوف", "اكمل الوقوف بالكامل قبل بدء العدة التالية."),
            }
            cue_title, cue_body = cues.get(phase, ("في انتظار الحركة", "قف في مجال رؤية الكاميرا."))
            metric_count, metric_angle = st.columns(2)
            metric_count.metric("العدات المكتملة", snapshot["rep_count"])
            angle = snapshot.get("smoothed_knee_angle_degrees")
            metric_angle.metric("زاوية الركبة المرصودة", f"{angle:.1f}°" if angle is not None else "غير متاحة")
            side_label = {"left": "اليسرى", "right": "اليمنى"}.get(snapshot.get("active_side"), "غير محدد")
            st.caption(f"الجانب المستخدم في التتبع: {side_label} · زاوية ثلاثية الأبعاد تجريبية")
            st.markdown(f"**المرحلة الحالية: {snapshot['phase_ar']}**")
            st.markdown(f'<div class="live-status"><strong>{cue_title}</strong><br>{cue_body}</div>', unsafe_allow_html=True)
            status = snapshot.get("status", "")
            if "التتبّع وقياس زاوية الركبة يعملان" in status:
                st.success("تم رصد سلسلة مفاصل صالحة وقياس زاوية الركبة.")
            else:
                st.warning(status)
                fixes = {
                    "هذا النموذج التجريبي يتطلب زاوية جانبية": "غيّر مكان الكاميرا لتكون على جانبك.",
                    "أبعاد إطار الكاميرا غير صالحة": "أعد تشغيل الكاميرا أو حدّث الصفحة.",
                    "بعض نقاط الجسم المطلوبة غير ظاهرة": "ارجع خطوة للخلف حتى تظهر الركبتان والقدمان.",
                    "بيانات وضوح نقاط الجسم غير متاحة": "حسّن الإضاءة وتأكد أن جسمك واضح.",
                    "ابتعد قليلًا أو حسّن الإضاءة لإظهار الجسم": "ابتعد قليلًا عن الكاميرا أو زوّد الإضاءة.",
                    "اجعل الجسم كاملًا داخل إطار الكاميرا": "حرّك الكاميرا للخلف حتى يظهر جسمك كاملًا.",
                    "الجسم ظاهر، لكن قياس الركبتين غير مكتمل — ثبّت وضعك وحسّن الإضاءة": "خلّي الركبتين واضحتين من غير تداخل، وحسّن الإضاءة.",
                    "لم يتم رصد الجسم": "قف أمام الكاميرا واظهر جسمك كاملًا.",
                }
                st.info(fixes.get(status, "ثبّت الكاميرا واظهر جسمك كاملًا داخل الصورة."))
            event_sequence = snapshot.get("event_sequence", 0)
            if snapshot.get("last_event") == "rep_completed":
                st.success("اكتملت عدة تجريبية.")
                st.caption("العدّ يؤكد اكتمال دورة زاوية فقط، ولا يعني أن الأداء صحيح.")
            if event_sequence and st.session_state.get("fait_last_audio_event") != event_sequence:
                st.session_state["fait_last_audio_event"] = event_sequence
                if snapshot.get("last_event") == "rep_completed":
                    import io, wave, math, struct
                    sample_rate = 16000
                    count = int(sample_rate * 0.18)
                    samples = [int(32767 * 0.18 * math.sin(2 * math.pi * 880 * i / sample_rate)) for i in range(count)]
                    audio_buffer = io.BytesIO()
                    with wave.open(audio_buffer, "wb") as wav:
                        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(sample_rate)
                        wav.writeframes(struct.pack("<" + "h" * len(samples), *samples))
                    st.audio(audio_buffer.getvalue(), format="audio/wav", autoplay=True)
            st.caption(f"جودة التتبع: {snapshot['detected_frames']} إطار واضح من {snapshot['processed_frames']} إطار تم تحليله.")
            st.caption("الإرشادات الحالية لمراحل الحركة وجودة الرصد فقط. لا يصدر النظام حكمًا بصحة الأداء أو خطئه قبل اعتماد مؤشرات التقييم.")
        render_live_metrics()
        st.caption("بعد الضغط على Stop من مشغل الكاميرا، اضغط هنا لإنهاء الجلسة وتجهيز تقريرك.")
        if st.button("إنهاء الجلسة وحفظ النتيجة", key="fait_finalize_live", use_container_width=True):
            final_snapshot = st.session_state.get("fait_live_latest_snapshot")
            processor = live_ctx.video_processor
            if processor is not None:
                final_snapshot = processor.finalize_session()
            if final_snapshot:
                st.session_state["fait_live_report"] = final_snapshot
                st.success("تم تجهيز ملخص الجلسة. تقدر تراجعه وتحمله من هنا.")
            else:
                st.warning("لم يتم التقاط بيانات جلسة بعد. شغّل الكاميرا وابدأ الحركة أولًا.")
st.markdown("---")

if st.session_state.get("fait_live_report"):
    live_report = st.session_state["fait_live_report"]
    st.markdown("## 📋 تقرير التمرين اللايف")
    live_assessment = build_squat_assessment_report(
        rep_summaries=[],
        completed_rep_count=int(live_report.get("rep_count", 0)),
        quality_status="unknown",
        source="live_camera",
    )
    st.markdown("### 🧠 هل تمرّنت بشكل صحيح؟")
    st.warning("**" + live_assessment["overall_label_ar"] + "**")
    st.write(live_assessment["summary_ar"])
    live_assess_cols = st.columns(3)
    live_assess_cols[0].metric("العدات المسجلة", live_assessment["completed_rep_count"])
    live_assess_cols[1].metric("عدات تم تقييمها", 0)
    live_assess_cols[2].metric("حالة النموذج", "غير معتمد")
    st.caption(live_assessment["next_step_ar"])
    st.caption("ملخص الجلسة الأخيرة محفوظ داخل جلسة التطبيق. القياسات تجريبية ولا تمثل تقييمًا لصحة الأداء.")
    rep_total = int(live_report.get("rep_count", 0))
    detected = int(live_report.get("detected_frames", 0))
    processed = int(live_report.get("processed_frames", 0))
    coverage = (100.0 * detected / processed) if processed else 0.0
    report_cols = st.columns(4)
    report_cols[0].metric("العدات المسجلة", rep_total)
    report_cols[1].metric("مدة الجلسة", f'{live_report.get("session_duration_seconds", 0.0):.1f} ثانية')
    mean_angle = live_report.get("angle_mean_degrees")
    report_cols[2].metric("متوسط زاوية الركبة", f"{mean_angle:.1f}°" if mean_angle is not None else "—")
    report_cols[3].metric("نسبة رصد الجسم", f"{coverage:.1f}%")
    low_angle, high_angle = st.columns(2)
    low = live_report.get("angle_min_degrees")
    high = live_report.get("angle_max_degrees")
    low_angle.metric("أقل زاوية ركبة مرصودة", f"{low:.1f}°" if low is not None else "—")
    high_angle.metric("أكبر زاوية ركبة مرصودة", f"{high:.1f}°" if high is not None else "—")
    live_events = live_report.get("event_log", [])
    rep_events = [event for event in live_events if event.get("event") == "rep_completed"]
    st.markdown("### توقيت العدّات")
    if rep_events:
        st.dataframe([{
            "العدة": event.get("rep_count"),
            "التوقيت من بداية الجلسة (ثانية)": event.get("elapsed_seconds"),
            "زاوية الركبة عند العدّ": (
                f'{event["knee_angle_degrees"]:.1f}°'
                if event.get("knee_angle_degrees") is not None else "—"
            ),
        } for event in rep_events], use_container_width=True, hide_index=True)
    else:
        st.info("لم تُسجّل أي عدة مكتملة في هذه الجلسة.")
    with st.expander("عرض سجل مراحل الحركة والأحداث"):
        if live_events:
            st.dataframe([{
                "الحدث": event.get("event"),
                "التوقيت (ثانية)": event.get("elapsed_seconds"),
                "المرحلة": event.get("phase"),
                "العداد": event.get("rep_count"),
                "زاوية الركبة": (
                    f'{event["knee_angle_degrees"]:.1f}°'
                    if event.get("knee_angle_degrees") is not None else "—"
                ),
            } for event in live_events], use_container_width=True, hide_index=True)
        else:
            st.write("لا توجد أحداث مسجلة.")
    live_report["assessment_report"] = live_assessment
    report_json = json.dumps(live_report, ensure_ascii=False, indent=2)
    st.download_button(
        "⬇️ تحميل تقرير الجلسة (JSON)", report_json,
        file_name="fait_live_session_report.json",
        mime="application/json", use_container_width=True,
    )
    st.caption("متوسط الزاوية هو متوسط العينات الصالحة للجانب الذي اختاره المتتبع، وليس زاوية مثالية أو درجة تقييم.")
    if st.button("إخفاء التقرير", key="fait_hide_live_report"):
        del st.session_state["fait_live_report"]
        st.rerun()

st.markdown("---")

left, right = st.columns([1.05,1.45], gap="large")
with left:
    st.markdown('<div class="panel" dir="rtl">', unsafe_allow_html=True)
    st.subheader("🎬 ابدأ تحليل فيديو")
    catalog_path = ROOT / "exercises" / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    exercise_options = catalog["exercises"]
    selected = st.selectbox(
        "اختر التمرين الذي ستتدرب عليه",
        exercise_options,
        format_func=lambda item: item["display_name_ar"]
    )
    if not selected["supported_for_form_assessment"]:
        st.info("تعريف التمرين مبدئي وغير معتمد لتقييم صحة الأداء حتى الآن. هنستخدمه لاختيار سياق الجلسة وعرض نقاط الجسم فقط.")
    camera_view_label = st.selectbox(
        "زاوية الكاميرا",
        ["side", "front", "oblique", "unknown"],
        format_func=lambda value: {
            "side": "جانبي", "front": "أمامي",
            "oblique": "مائل", "unknown": "غير معروف",
        }[value],
        help="اختار الزاوية الفعلية للتصوير. النظام لا يتعرف على اتجاه الكاميرا تلقائيًا.",
    )
    st.caption("نسخة السكوات الحالية تشترط اختيار زاوية التصوير الجانبية، وهذا شرط تجريبي لم يُعتمد علميًا بعد.")
    uploaded = st.file_uploader("اختر فيديو التمرين من جهازك", type=["mp4","mov","avi","m4v"])
    st.caption("يفضّل تصوير الجسم بالكامل، بإضاءة جيدة، والكاميرا ثابتة.")
    analyze = st.button("ابدأ تحليل الحركة", use_container_width=True, disabled=uploaded is None)
    st.markdown('<p class="note">النسخة الحالية تعرض نقاط الجسم والقياسات التجريبية فقط، ولا تحكم على صحة الأداء.</p></div>', unsafe_allow_html=True)
with right:
    st.markdown('<div class="panel" dir="rtl">', unsafe_allow_html=True)
    st.subheader("🧠 مراحل التحليل")
    st.markdown("1. **إدخال الفيديو** — قراءة الفيديو وتجهيز الإطارات.\n2. **تقدير وضع الجسم** — استخراج ٣٣ نقطة من الجسم.\n3. **فحص النقاط** — التأكد من صلاحية النقاط وثقتها.\n4. **حفظ النتائج** — فيديو موضح عليه الهيكل الحركي وملف البيانات.")
    st.markdown("</div>", unsafe_allow_html=True)

if analyze and uploaded is not None:
    if not MODEL_PATH.is_file():
        st.error("ملف الموديل مش موجود. نفّذ الأمر: python scripts/download_pose_model.py")
    else:
        progress = st.progress(0, text="جاري تحليل الفيديو...")
        try:
            video_data, jsonl_data, frames, detected, rep_summaries, attempt_summaries, quality_report = analyze_video(
                uploaded.getvalue(), Path(uploaded.name).suffix.lower() or ".mp4", progress.progress, camera_view_label)
            progress.progress(1.0, text="اكتمل التحليل")
            valid_kinematics = []
            for line in jsonl_data.splitlines():
                kin = json.loads(line).get("kinematics", {})
                if kin.get("valid"):
                    valid_kinematics.append(kin)
            latest_rep_state = {"rep_count":0,"phase":"waiting_for_top"}
            for line in jsonl_data.splitlines():
                record = json.loads(line)
                if record.get("rep_tracking"): latest_rep_state = record["rep_tracking"]
            st.session_state["analysis"] = {"video":video_data,"jsonl":jsonl_data,
                "frames":frames,"detected":detected,"name":Path(uploaded.name).stem,
                "valid_kinematics":valid_kinematics,"rep_state":latest_rep_state,
                "rep_summaries":rep_summaries,"attempt_summaries":attempt_summaries,"quality_report":quality_report,
                "exercise_id":selected.get("id", "bodyweight_squat"),"camera_view":camera_view_label,
                "assessment_report":build_squat_assessment_report(
                    rep_summaries=rep_summaries,
                    quality_status=quality_report.get("session_validation", {}).get("status", "unknown"),
                    source="uploaded_video",
                )}
        except Exception as exc:
            st.error("تعذّر تحليل الفيديو. تأكد من صيغة الملف وسلامته ثم حاول مرة أخرى.")
            with st.expander("تفاصيل تقنية للمراجعة"):
                st.code(str(exc))

result = st.session_state.get("analysis")
if result:
    st.markdown("---")
    st.markdown("## 📊 نتيجة الجلسة")
    assessment = result.get("assessment_report") or build_squat_assessment_report(
        rep_summaries=result.get("rep_summaries", []),
        quality_status=result.get("quality_report", {}).get("session_validation", {}).get("status", "unknown"),
        source="uploaded_video",
    )
    st.markdown("### 🧠 تقييم صحة الأداء")
    st.warning("**" + assessment["overall_label_ar"] + "**")
    st.write(assessment["summary_ar"])
    assess_cols = st.columns(3)
    assess_cols[0].metric("العدات التي تم تحليلها", assessment["completed_rep_count"])
    assess_cols[1].metric("عدات أمكن تقييمها", 0)
    assess_cols[2].metric("حالة النموذج", "غير معتمد")
    st.caption(assessment["next_step_ar"])
    if assessment["rep_results"]:
        st.dataframe([{
            "العدة": item["rep_number"],
            "حكم FAIT": item["label_ar"],
            "السبب": "لا يوجد نموذج سكوات معتمد حتى الآن",
        } for item in assessment["rep_results"]], use_container_width=True, hide_index=True)
    a,b,c = st.columns(3)
    ratio = 100 * result["detected"] / result["frames"] if result["frames"] else 0
    a.markdown(f'<div class="metric"><small>إجمالي الإطارات</small><strong>{result["frames"]:,}</strong></div>', unsafe_allow_html=True)
    b.markdown(f'<div class="metric"><small>إطارات ظهر فيها الجسم</small><strong>{result["detected"]:,}</strong></div>', unsafe_allow_html=True)
    c.markdown(f'<div class="metric"><small>نسبة اكتشاف وضع الجسم</small><strong>{ratio:.1f}%</strong></div>', unsafe_allow_html=True)
    quality_report = result.get("quality_report", {})
    session_validation = quality_report.get("session_validation", {})
    quality_status = session_validation.get("status", "insufficient_data")
    st.markdown("### 🧪 فحص جودة بيانات الحركة")
    quality_labels = {
        "data_quality_usable_for_measurements": "اجتازت الجلسة فحوصات جودة البيانات الأولية",
        "review_required": "الجلسة تحتاج إلى مراجعة قبل عرض القياسات",
        "insufficient_data": "البيانات غير كافية للتحليل",
    }
    st.info(quality_labels.get(quality_status, "حالة جودة البيانات غير معروفة"))
    quality_issues = session_validation.get("issues", [])
    if quality_issues:
        issue_messages = [
            quality_issue_ar(item["code"])
            for item in quality_issues
        ]
        st.write("ملاحظات جودة البيانات:", " ".join(dict.fromkeys(issue_messages)))
    camera_quality = quality_report.get("camera_view_quality", {})
    if camera_quality:
        st.markdown("#### 📷 فحص زاوية التصوير وظهور الجسم داخل الإطار")
        st.write(
            "زاوية التصوير المختارة:", camera_view_ar(camera_quality.get("declared_view")),
            "· تغطية النقاط داخل الإطار:",
            f"{camera_quality.get('in_frame_landmark_coverage', 0) * 100:.1f}%",
        )
        st.caption("اتجاه الكاميرا يحدده المستخدم ولا يكتشفه النظام تلقائيًا. وفحص الإطار لا يثبت معايرة الكاميرا أو صلاحية القياسات من الناحية الحركية.")
    confidence_quality = quality_report.get("confidence_quality", {})
    visibility_quality = confidence_quality.get("visibility", {})
    presence_quality = confidence_quality.get("presence", {})
    visibility_coverage = visibility_quality.get("mean_coverage_ratio")
    if visibility_coverage is not None:
        st.write(
            "نسبة ظهور النقاط المطلوبة:",
            f"{visibility_coverage * 100:.1f}%"
            f" · مستوى ثقة منخفض: {visibility_quality.get('low_confidence_count', 0)}"
            f" · قيمة مفقودة: {visibility_quality.get('missing_count', 0)}",
        )
    presence_coverage = presence_quality.get("mean_coverage_ratio")
    if presence_coverage is not None:
        st.write(
            "نسبة توافر النقاط (عند توفرها):",
            f"{presence_coverage * 100:.1f}%"
            f" · ثقة منخفضة: {presence_quality.get('low_confidence_count', 0)}"
            f" · قيمة مطلوبة مفقودة: {presence_quality.get('missing_count', 0)}",
        )
    st.caption("هذا فحص لجودة البيانات فقط، وليس اعتمادًا علميًا أو حكمًا على صحة الأداء.")

    quality_usable = session_validation.get("measurements_display_allowed", False)
    trainee_feedback = build_session_feedback(
        result.get("jsonl", ""), result.get("rep_summaries", [])
    )
    st.markdown("### 🏋️ شاشة المتدرب")
    if quality_usable:
        dash_a, dash_b, dash_c, dash_d = st.columns(4)
        dash_a.metric("العدات المكتملة (تجريبي)", trainee_feedback["rep_count"])
        dash_b.metric("مدة الفيديو", f'{trainee_feedback["video_duration_seconds"]:.1f} ثانية')
        dash_c.metric("متوسط زمن النزول حتى بداية الصعود", (
            f'{trainee_feedback["average_rep_duration_seconds"]:.2f} ثانية'
            if trainee_feedback["average_rep_duration_seconds"] is not None else "—"
        ))
        dash_d.metric("مرحلة التمرين", trainee_feedback["current_phase_ar"])
        st.caption("يُسجَّل العدّ عند بدء الصعود بعد الوصول إلى أدنى نقطة؛ لذلك فالمدة المعروضة هي من بداية النزول حتى بداية الصعود، وليست زمن دورة كاملة أو حكمًا على صحة الأداء.")
        if trainee_feedback["completed_rep_events"] or trainee_feedback["tracking_warning_events"]:
            st.audio(build_feedback_audio(trainee_feedback), format="audio/wav")
            st.caption("المقطع الصوتي: نغمة عند اكتمال عدة، ونغمة مختلفة عند انقطاع التتبع. يُشغّل بعد انتهاء تحليل الفيديو وليس أثناء التمرين.")
        else:
            st.info("لا توجد عدات مكتملة أو انقطاعات تتبع لتوليد تنبيه صوتي.")
        if trainee_feedback["rep_durations_seconds"]:
            st.markdown("**المدة من بداية النزول حتى بداية الصعود لكل عدة محسوبة**")
            st.dataframe([
                {"العدة": index, "من بداية النزول إلى بداية الصعود (ثانية)": round(duration, 2)}
                for index, duration in enumerate(trainee_feedback["rep_durations_seconds"], start=1)
            ], use_container_width=True, hide_index=True)
    else:
        st.info(
            f'زمن الفيديو المرصود: {trainee_feedback["video_duration_seconds"]:.1f} ثانية. '
            "تم إيقاف عرض العدّ والقياسات لأن جودة التتبع تحتاج مراجعة."
        )
    st.warning(
        "تقييم صحة الحركة والتنبيه لتصحيح وضع الجسم غير مفعّلين: تعريف السكوات الحالي تجريبي "
        "ولم يُعتمد على بيانات مرجعية ومراجعة مختصين."
    )
    if quality_usable:
        rep_state = result.get("rep_state", {})
        st.markdown("### 🔁 تتبّع التكرارات (تجريبي)")
        rep_col, phase_col = st.columns(2)
        rep_col.metric("العدات المكتملة", rep_state.get("rep_count", 0))
        phase_col.metric("مرحلة التمرين", trainee_feedback["current_phase_ar"])
        st.caption("العدّ تجريبي ويعتمد على متوسط زاويتي الركبتين وحدود قابلة للضبط؛ لم يُعتمد بعد على فيديوهات مرجعية.")
        st.markdown("### 🔎 تقرير محاولات الحركة")
        attempts = result.get("attempt_summaries", [])
        if attempts:
            attempt_rows = []
            status_labels = {"completed": "مكتملة", "incomplete": "غير مكتملة", "interrupted": "انقطع التتبع", "rejected": "مرفوضة"}
            for attempt in attempts:
                peak = attempt.get("maximum_ascent_angle_degrees")
                minimum = attempt.get("minimum_knee_angle_degrees")
                attempt_rows.append({
                    "المحاولة": attempt.get("attempt_number"),
                    "الحالة": status_labels.get(attempt.get("status"), "قيد المراجعة"),
                    "أقل زاوية ركبة": f'{minimum:.1f}°' if minimum is not None else "—",
                    "أعلى زاوية أثناء الصعود": f'{peak:.1f}°' if peak is not None else "—",
                    "العودة لأسفل الحركة": attempt.get("bottom_return_count", 0),
                    "السبب": attempt.get("reason", ""),
                })
            st.dataframe(attempt_rows, use_container_width=True, hide_index=True)
            st.caption("هذا التقرير يشرح قرارات عدّاد الحركة التجريبي فقط، ولا يصنّف صحة الأداء.")
        else:
            st.info("لم تبدأ محاولة حركة مكتشفة في هذا الفيديو.")
        st.markdown("### ⏱️ لحظات تسجيل العدّات")
        event_rows = []
        for line in result.get("jsonl", "").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            state = record.get("rep_tracking", {})
            if state.get("event") == "rep_completed":
                event_rows.append({
                    "العدة": len(event_rows) + 1,
                    "التوقيت داخل الفيديو (ثانية)": round(record.get("timestamp_ms", 0) / 1000.0, 3),
                    "زاوية الركبة عند بداية الصعود": (
                        f'{state["smoothed_knee_angle_degrees"]:.1f}°'
                        if state.get("smoothed_knee_angle_degrees") is not None else "—"
                    ),
                })
        if event_rows:
            st.dataframe(event_rows, use_container_width=True, hide_index=True)
        st.caption("التوقيت والزاوية يحددان لحظة إطلاق حدث العدّ التجريبي، ولا يثبتان اكتمال المدى الحركي أو صحة التكنيك.")
        st.markdown("### 📈 ملخص القياسات لكل تكرار محسوب")
        rep_summaries = result.get("rep_summaries", [])
        if rep_summaries:
            for index, summary in enumerate(rep_summaries, start=1):
                with st.expander(f"العدة {index} · {summary['duration_seconds']:.2f} ثانية"):
                    st.write("مدة الحركة:", f"{summary['duration_seconds']:.2f} ثانية")
                    st.write("مدة المراحل (مللي ثانية):", summary["phase_durations_ms"])
                    rom_rows = []
                    joint_labels = {
                        "left_knee": "الركبة اليسرى",
                        "right_knee": "الركبة اليمنى",
                        "left_hip": "الورك الأيسر",
                        "right_hip": "الورك الأيمن",
                    }
                    for joint, item in summary["range_of_motion"].items():
                        rom_rows.append({
                            "المفصل": joint_labels.get(joint, "غير معروف"),
                            "مدى الحركة (درجة)": (round(item["range_degrees"], 1)
                                          if item["valid"] else "غير كافٍ"),
                            "عدد العينات الصالحة": item["valid_sample_count"],
                        })
                    st.dataframe(rom_rows, use_container_width=True, hide_index=True)
                    knee_summary = summary["bilateral_asymmetry_summary"]["knee"]
                    hip_summary = summary["bilateral_asymmetry_summary"]["hip"]
                    st.write("متوسط الفرق بين الركبتين:",
                             f"{knee_summary['mean_absolute_difference_degrees']:.1f}°"
                             if knee_summary["valid"] else "غير متاح")
                    st.write("متوسط الفرق بين الوركين:",
                             f"{hip_summary['mean_absolute_difference_degrees']:.1f}°"
                             if hip_summary["valid"] else "غير متاح")
        else:
            st.info("لم يتم تسجيل تكرار مكتمل صالح لعرض ملخص قياس.")
    else:
        st.warning("تم إخفاء عدّ التكرارات وملخصات الزوايا لهذه الجلسة لأن جودة التتبع لم تجتز الفحص. يمكنك مشاهدة الفيديو وتحميل البيانات الخام للمراجعة.")

    st.markdown("### 🎥 الفيديو بعد إظهار نقاط الجسم")
    st.video(result["video"])
    d1,d2,d3 = st.columns(3)
    d1.download_button("⬇️ تحميل الفيديو المحلّل",result["video"],
        file_name=f'{result["name"]}_pose.mp4',mime="video/mp4",use_container_width=True)
    d2.download_button("⬇️ تحميل بيانات نقاط الجسم",result["jsonl"],
        file_name=f'{result["name"]}_landmarks.jsonl',mime="application/x-ndjson",use_container_width=True)
    quality_json = json.dumps(quality_report, ensure_ascii=False, indent=2)
    d3.download_button("⬇️ تقرير جودة البيانات",quality_json,
        file_name=f'{result["name"]}_temporal_quality.json',mime="application/json",use_container_width=True)
    dataset_bundle = build_dataset_bundle(
        result["jsonl"],
        session_id=f'{result["name"]}_{result["frames"]}frames',
        exercise_id=result.get("exercise_id", "bodyweight_squat"),
        camera_view=result.get("camera_view", "unknown"),
        quality_report=quality_report,
    )
    st.download_button(
        "🧠 تنزيل حزمة Dataset للتعلم",
        dataset_bundle,
        file_name=f'{result["name"]}_fait_dataset.zip',
        mime="application/zip",
        use_container_width=True,
    )
    st.info(
        "حالة تقييم الذكاء الاصطناعي: غير محسوم حاليًا. "
        "تم تجهيز بيانات الـLandmarks والـWorld Landmarks والقياسات للتجميع، "
        "لكن لا يوجد حتى الآن موديل تقييم سكوات مُعتمد يسمح بتصنيف الفيديو تلقائيًا إلى صحيح أو خطأ. "
        "لن نضع بيانات غير مؤكدة في أي فئة تدريب."
    )
    valid_kinematics = result.get("valid_kinematics", [])
    st.markdown("### 📐 زوايا المفاصل ثلاثية الأبعاد")
    if quality_usable and valid_kinematics:
        latest = valid_kinematics[-1]["angles"]
        angle_cols = st.columns(4)
        labels = [("left_knee","الركبة اليسرى"),("right_knee","الركبة اليمنى"),
                  ("left_hip","الورك الأيسر"),("right_hip","الورك الأيمن")]
        for col, (key, label) in zip(angle_cols, labels):
            angle = latest[key]
            value = angle["value_degrees"]
            col.metric(label, f"{value:.1f}°" if angle["valid"] and value is not None else "غير متاح")
        st.caption(f"عدد الإطارات التي احتوت على الزوايا الأربع الصالحة: {len(valid_kinematics)}. المعروض آخر إطار صالح.")
    elif quality_usable:
        st.info("لم تتوفر نقاط الجسم ثلاثية الأبعاد بجودة كافية لحساب الزوايا. لن نخمن القيم.")
    else:
        st.info("لم نعرض زوايا المفاصل لأن فحص جودة البيانات يتطلب مراجعة هذه الجلسة.")

    st.caption("الزوايا قياسات هندسية أولية وليست تقييمًا لصحة الأداء أو توصية تدريبية أو طبية.")
    st.caption("نسبة الاكتشاف تقيس ظهور نقاط الجسم في الإطارات فقط، وليست درجة لجودة أداء التمرين أو تقييمًا طبيًا.")

st.markdown("---")
st.markdown('<p style="text-align:center;color:#71849e;font-size:12px">FAIT • نموذج بحثي تجريبي • ليس أداة للتقييم الطبي</p>',unsafe_allow_html=True)
