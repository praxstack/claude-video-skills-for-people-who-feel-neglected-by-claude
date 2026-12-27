# Security

## Report a problem

Please report a vulnerability privately: open the repository's **Security** tab and choose **Report a vulnerability**
(GitHub private vulnerability reporting). Do not open a public issue for it. This project has one maintainer, who replies as soon as they can.

The latest release is the supported one.

## What the skills do on your machine

Know this before you install:

- The skills are instructions and scripts that an AI agent runs with your user's permissions. They run Python, Node,
  ffmpeg and a headless Chromium.
- They install Node packages per film project with `npm`. Python packages are installed with `pip` into the Python
  you run them with, or its user site; where pip refuses, they make their own environment in
  `~/.cache/video-skills/venv`.
- Where no Chrome or Chromium is found, they ask for `npx playwright install chromium`, which downloads a browser.
- They download the Kokoro voice model (about 330 MB) from the kokoro-onnx GitHub releases to `~/.cache/kokoro` and
  check its SHA-256. The Piper fallback downloads a voice from Hugging Face to `~/.cache/piper` and checks its MD5
  (the only checksum its publisher lists).
- The speech check in QA installs faster-whisper, which downloads a Whisper model from Hugging Face on first use.
- The edge-tts fallback, and the optional `edge_voice_swap.py` in a delivered film, send the narration text to
  Microsoft's speech service. Kokoro and Piper run offline.
- They do not need or read any API key.

The findings of the October 2026 security and quality audit are in [`audit/`](audit).
