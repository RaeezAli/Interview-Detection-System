# InterviewAI 2.0

Multimodal interview practice and self-directed behavioral feedback, built as an MLOps semester project. The goal is to report observable signals, not infer competence, personality, honesty or true confidence, or automate hiring decisions.

## Status: Phase 4 — multimodal detection engine

Implemented: Flask application factory, environment configuration, separate web and versioned API routes, honest liveness/readiness endpoints, detector observation contract and automated foundation tests. Phase 2 adds a responsive single-page landing website, a concept preview, planned metrics, interview mode descriptions and accessible FAQ disclosures. Phase 3 adds live webcam and microphone recording, local capture feedback, video upload and private temporary storage. Phase 4 adds MediaPipe visual landmarks, hand movement, local Faster-Whisper transcription, session-scoped background analysis and an initial measurement summary. The full dashboard, benchmark and production deployment are planned later. Run client state tests with Node.js 22+ using `node --test tests/test_capture_js.cjs`.

### Run locally (Python 3.12)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python run.py
```

Open http://127.0.0.1:5000/ . The API liveness endpoint is `/api/v1/health`; `/api/v1/readiness` checks whether the ML packages, FFmpeg and local speech checkpoint are present. Run checks with `python -m unittest discover -s tests -v`.

Linux/macOS: use `python3.12 -m venv .venv`, `source .venv/bin/activate`, and `cp .env.example .env` instead of the Windows commands above.

## Roadmap

1. Foundation: secure configuration, modular package, contracts and tests.
2. Landing page and interview entry flows.
3. Webcam/microphone capture with lightweight local feedback (capture availability, framing and visible landmark signals); upload flow and full analysis afterward.
4. Detector implementations: gaze, observable facial movements, posture, speech pace, fillers and hand movement. Use real timestamps, unavailable states, calibrated thresholds and model provenance.
5. Report: observable metrics, timestamped timelines, transcript and practice suggestions; avoid unsupported confidence scores.
6. Reproducible benchmark: consented data, participant-level splits, baseline comparison, versioned configurations, evaluation and latency measurements; integrate DVC and MLflow.
7. Job queue, persistent report storage, Docker and CI/CD. Validate failure handling, privacy and resource use.
8. Deploy after CPU/RAM benchmarking; monitor latency, errors and coverage. Retention and deletion controls are required before public use.

## Development principles

- The original `main` history remains intact; develop on `interviewai-v2` and review before merging.
- Keep `.env`, recordings, private annotations and model weights out of Git.
- Production must use a configured secret, HTTPS and a production server. The local server is for development only.
- Do not treat missing evidence as a poor score. Version and evaluate every detector before claiming accuracy improvements.
- Only add ML dependencies when a detector is implemented and benchmarked.

### Recording and uploads

Install FFmpeg (including `ffprobe`) and confirm `ffprobe -version` works in your terminal. Camera and microphone access require a supported browser on localhost or HTTPS. Start with `/live` or `/upload`. The live workspace measures device status, microphone signal and approximate image brightness; its framing overlay is a guide, not a face detector. Videos remain local until you give consent and save.

Supported uploads: MP4, MOV, WebM, MKV and AVI. FFprobe checks container, video stream, resolution and duration; missing audio is reported, not fabricated. The defaults are 100 MB request size, 15 minutes uploaded video, five minutes live capture and 24 hours temporary retention. Change settings in `.env`. The server stores one active recording per signed browser session outside static assets; saving another replaces the previous one. Use a stable secret for persistent session access.

Delete saved recordings through the capture workspace. Expired recordings are removed on a later upload or by running `flask --app run:app cleanup-uploads`; schedule this command before deployment. Storage is not production-ready for multi-worker hosting, and only one analysis can run at a time in the local server.

### Enable Phase 4 inference (Python 3.12)

On the existing development branch, activate your virtual environment and run:

```powershell
python -m pip install -r requirements-ml.txt
python scripts/setup_models.py
ffmpeg -version
ffprobe -version
python run.py
```

The setup command downloads the pinned multilingual Faster-Whisper Base checkpoint (~140 MB) to `models/whisper-base` and records its repository/revision. The model files are not committed. Inference runs locally on CPU. MediaPipe 0.10.21 ships its Holistic models with the Python package. Start the app, record or upload, confirm consent, save, then select **Analyze saved video** and start analysis. Existing results can be rerun after adding missing models. A full interactive dashboard is planned for Phase 5.

Measurements include horizontal iris centering (not actual eye contact), normalized visible facial movement, shoulder and optional torso/head alignment, relative hand motion, transcription, estimated words per speaking minute, pauses between ASR segments, and a limited English filler lexicon. Non-English fillers are unavailable. A frame without visible landmarks is not a zero score. Video is sampled on a relative fixed-rate FFmpeg timeline at 2 samples/second by default; this is not original frame-by-frame timing. Hand thresholds and gaze heuristics are provisional, not calibrated or validated. ASR can omit fillers or misrecognize words. One primary person and one audio stream are assumed; avoid interviews with multiple speakers or people in the frame. No hiring or confidence score is generated.

The development server runs one background analysis at a time; status is polled and results stored privately beside the uploaded recording. Source video and report are deleted together. The video decoder has a configurable timeout; CPU ASR may take longer, and production worker limits and job recovery are scheduled for later. Do not deploy this prototype publicly yet.

Check tests with `python -m unittest discover -s tests -v`, and `node --test tests/test_capture_js.cjs`. Actual MediaPipe and ASR smoke tests run when packages/checkpoint are available.
