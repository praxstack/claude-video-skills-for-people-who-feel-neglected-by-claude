# Security

## Report a problem

Please report a vulnerability privately: open the repository's **Security** tab and choose **Report a vulnerability**
(GitHub private vulnerability reporting). Do not open a public issue for it. You should get a reply within a week.

The latest release is the supported one.

## What the skills do on your machine

Know this before you install:

- The skills are instructions and scripts that an AI agent runs with your user's permissions. They run Python, Node,
  ffmpeg and a headless Chromium.
- They install packages per film project with `pip` and `npm`, and may create a Python environment in
  `~/.cache/video-skills/venv`.
- They download the Kokoro voice model (about 330 MB) from the kokoro-onnx GitHub releases to `~/.cache/kokoro` and
  check its SHA-256. The Piper fallback downloads a voice from Hugging Face.
- The edge-tts fallback, and the optional `edge_voice_swap.py` in a delivered film, send the narration text to
  Microsoft's speech service. Kokoro and Piper run offline.
- They do not need or read any API key.

The findings of the October 2026 security and quality audit are in [`audit/`](audit).
