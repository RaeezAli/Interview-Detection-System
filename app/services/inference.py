"""CPU post-recording analysis: fixed-rate relative timeline and independent modalities."""
from __future__ import annotations

import json
import shutil
import subprocess
import threading
import time
from pathlib import Path

from ..detectors.aggregate import summarize_vision
from ..detectors.contracts import DetectionState, Observation
from ..detectors.speech import transcribe
from ..detectors.vision import VisionEngine

DETECTORS = ("gaze", "facial_movement", "posture", "gestures")
FRAME_SIZE = 480


def media_frames(path, duration, hz, timeout):
    import numpy as np
    # FFmpeg creates a constant-rate grid on a relative time axis (not raw frame indices).
    command = ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
        "-format_whitelist", "mov,matroska,webm,avi", "-i", str(path.resolve()), "-map", "0:V:0",
        "-an", "-sn", "-dn", "-t", str(duration), "-vf",
        f"setpts=PTS-STARTPTS,fps={hz}:start_time=0,scale={FRAME_SIZE}:{FRAME_SIZE}:force_original_aspect_ratio=decrease,pad={FRAME_SIZE}:{FRAME_SIZE}:(ow-iw)/2:(oh-ih)/2",
        "-pix_fmt", "rgb24", "-f", "rawvideo", "-threads", "1", "pipe:1"]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    timer = threading.Timer(timeout, process.kill)
    timer.daemon = True; timer.start()
    try:
        size = FRAME_SIZE * FRAME_SIZE * 3
        index = 0
        while True:
            raw = process.stdout.read(size)
            if not raw:
                break
            if len(raw) != size:
                raise RuntimeError("Incomplete decoded frame")
            yield round(index / hz, 3), np.frombuffer(raw, dtype=np.uint8).reshape((FRAME_SIZE, FRAME_SIZE, 3))
            index += 1
        if process.wait() != 0:
            raise RuntimeError("Video decode failed or timed out")
    finally:
        timer.cancel()
        if process.poll() is None:
            process.kill()
        process.wait()
        process.stdout.close()


def run_analysis(path: Path, meta: dict, config: dict, update):
    start = time.monotonic()
    hz = config["ANALYSIS_SAMPLE_HZ"]
    duration = meta["duration_seconds"]
    results = {key: [] for key in DETECTORS}
    warnings = []
    version = None
    engine = None
    try:
        engine = VisionEngine()
        version = engine.version
        update(5, "Analyzing visual landmarks")
        for t, frame in media_frames(path, duration, hz, config["ANALYSIS_TIMEOUT_SECONDS"]):
            try:
                observations = engine.analyze(frame, t)
            except Exception:
                observations = [Observation(name, t, DetectionState.ERROR, reason="Frame inference failed") for name in DETECTORS]
            for observation in observations:
                results[observation.detector].append(observation)
            update(min(65, 5 + int(60 * (t + 1/hz) / max(duration, 0.1))), "Analyzing visual landmarks")
    except Exception:
        warnings.append("Visual inference was unavailable or incomplete. Confirm MediaPipe, FFmpeg and the ML dependencies are installed.")
    finally:
        if engine is not None:
            engine.close()
    count = len(results["gaze"])
    update(70, "Transcribing speech (CPU inference may take a while)")
    model_dir = Path(config["WHISPER_MODEL_DIR"])
    speech = transcribe(path, model_dir, duration, meta["has_audio"])
    provenance = None
    try:
        provenance = json.loads((model_dir / "provenance.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    update(95, "Preparing observable measurements")
    vision = summarize_vision(results, count)
    if not any(value["status"] == "observed" for value in vision.values()) and speech["status"] != "observed":
        warnings.append("No reliable measurements were obtained. Check lighting, framing, audio and model setup.")
    return {"schema_version": 1, "duration_seconds": duration, "sample_hz": hz, "sample_count": count,
        "vision": vision, "speech": speech, "warnings": warnings,
        "models": {"mediapipe_holistic_version": version, "whisper": provenance},
        "processing_seconds": round(time.monotonic() - start, 2)}
