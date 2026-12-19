# Arabic-first interface

## Language policy

The trainee-facing application is Arabic-first:
- all page titles, instructions, controls, metrics, warnings, result labels, and download actions are Arabic;
- layout direction is right-to-left, while code, JSON, and technical identifiers remain left-to-right where appropriate;
- the annotated video uses Arabic status, repetition-count, and phase overlays;
- exercise names and camera-view choices are displayed in Arabic;
- quality-audit issue codes are translated into plain Arabic before they are shown to trainees.

Brand names and established technical names such as FAIT, MediaPipe, Python, and JSONL may remain in Latin characters where that improves clarity.

## Arabic text in exported video

OpenCV's default text renderer does not shape Arabic script. The app therefore uses Pillow together with `arabic-reshaper` and `python-bidi` to shape Arabic glyphs and apply bidirectional text ordering before drawing, with an available Arabic-capable font. It checks the project font directory, Windows Arial, and common Linux DejaVu/Noto font locations. A font may be bundled at `assets/fonts/NotoSansArabic-Regular.ttf` to make rendering consistent across deployment environments.

## Release check

Before release, visually inspect:
1. Arabic right-to-left layout in the browser.
2. Arabic labels and phase names in the annotated MP4.
3. Arabic text in quality warnings and download controls.
4. Fallback font behavior on Windows and Linux.
