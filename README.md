# InterviewAI 2.0

Multimodal interview practice and self-directed behavioral feedback, built as an MLOps semester project. The goal is to report observable signals, not infer competence, personality, honesty or true confidence, or automate hiring decisions.

## Status: Phase 3 — recording and upload

Implemented: Flask application factory, environment configuration, separate web and versioned API routes, honest liveness/readiness endpoints, detector observation contract and automated foundation tests. Phase 2 adds a responsive single-page landing website, a concept preview, planned metrics, interview mode descriptions and accessible FAQ disclosures. Phase 3 adds live webcam and microphone recording, local capture feedback, video upload and private temporary storage. Full AI inference, reports and deployment are not implemented yet. Run client state tests with Node.js 22+ using `node --test tests/test_capture_js.cjs`.

### Run locally (Python 3.12)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python run.py
```

Open http://127.0.0.1:5000/ . The API liveness endpoint is `/api/v1/health`; `/api/v1/readiness` returns 503 until the inference pipeline exists. Run checks with `python -m unittest discover -s tests -v`.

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

Delete saved recordings through the capture workspace. Expired recordings are removed on a later upload or by running `flask --app run:app cleanup-uploads`; schedule this command before deployment. Storage is not production-ready for multi-worker hosting, and actual AI analysis is reserved for Phase 4.
