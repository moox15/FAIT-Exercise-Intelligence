# Live Camera Mode (experimental)

FAIT includes a browser webcam mode for local Streamlit runs. It uses
`streamlit-webrtc` to receive browser camera frames and runs
MediaPipe Pose Landmarker in VIDEO mode in the local Python process.

## Run

~~~bash
python -m pip install -r requirements.txt
python scripts/download_pose_model.py
streamlit run app.py
~~~

Open the local Streamlit URL, allow camera access in the browser, choose the
side-view capture declaration, then start the Live Camera session. Stop the
WebRTC session to release the webcam and pose model.

## Current scope and limitations

- Live overlay shows the pose skeleton, experimental squat repetition count,
  and state-machine phase.
- The Streamlit metrics panel refreshes while the camera is running.
- The current repetition counter uses the existing experimental bilateral
  knee-angle state machine. It is not validated ground truth.
- Only a declared side view is accepted for experimental live counting.
- The per-frame gate requires all eight shoulder/hip/knee/ankle landmarks,
  visibility of at least 0.5, and a small frame-edge margin. Invalid frames
  reset motion tracking rather than guessing.
- This is not form assessment, medical advice, or a safety certification.
- When running locally, browser frames are processed by the Python process on
  the same computer. A remote/cloud deployment would send camera frames to
  that server and needs a separate privacy review and secure transport.
- Browser camera permission is generally available on localhost or HTTPS.
- No video is recorded or saved by this live mode.
