# Camera View and Framing Audit v0.1

## Scope

The camera audit is an input-quality gate for the current squat prototype. It does not classify camera orientation. The operator declares the view in the Streamlit interface. Only a declared side view is accepted by the current prototype capture protocol; front, oblique, and unknown declarations require review.

This restriction is an operational pilot setting, not a scientifically validated camera-view recommendation. The selected value is not proof of the actual camera orientation.

## Framing checks

For each processed frame, the audit inspects eight required image-normalized landmarks: left/right shoulder, hip, knee, and ankle. It reports:
- Missing required image landmarks or missing/invalid visibility.
- Visibility below the configured 0.5 operational minimum.
- Required landmarks within 2% of the image boundary or outside the frame.
- Overall valid in-frame landmark observation coverage.

The initial coverage requirement is 90%. These values are configurable engineering thresholds for the prototype, not universal biomechanical standards. A camera audit issue changes the session quality status to review_required, which suppresses joint-angle and repetition displays.

## Run and interpretation

The Streamlit workflow runs this audit automatically and includes the report under camera_view_quality in the downloadable session quality JSON.

A successful result means only that the declared view passed the current operational allow-list and the required image landmarks passed framing checks. It does not prove camera calibration, perspective suitability, anatomical accuracy, or exercise form validity.

## Next validation work

- Independently review actual camera views rather than trusting operator declarations.
- Collect consented recordings with documented camera height, distance, orientation, and movement of the camera.
- Compare framing reports with reviewer observations of truncation and occlusion.
- Validate each exercise and each view separately before expanding allow-lists.
- Do not add camera calibration or perspective correction unless a defined measurement requirement and validation protocol justify it.