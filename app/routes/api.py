"""Versioned capture and local analysis API."""
from pathlib import Path
import secrets
import importlib.util
import shutil

from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.exceptions import RequestEntityTooLarge

from ..services.media import MediaError, cleanup_expired, current_recording, delete_recording, save_recording
from ..services.analysis_jobs import BusyError

api = Blueprint("api", __name__)


def media_root():
    return Path(current_app.config["UPLOAD_DIRECTORY"])


def analysis_manager():
    return current_app.extensions["analysis_manager"]


def current_meta(rid):
    manager = analysis_manager()
    with manager.lock:
        return current_recording(media_root(), rid, current_app.config["UPLOAD_RETENTION_HOURS"], preserve=manager.is_active(rid))


def csrf_valid():
    expected = session.get("capture_csrf", "")
    received = request.headers.get("X-CSRF-Token", "")
    return bool(expected and received and secrets.compare_digest(expected, received))


@api.after_request
def private_response(response):
    if request.path.startswith(("/api/v1/recordings", "/api/v1/analysis")):
        response.headers["Cache-Control"] = "no-store"
    return response


@api.errorhandler(RequestEntityTooLarge)
def too_large(_error):
    return jsonify(error="Video is larger than the configured upload limit."), 413


@api.get("/health")
def health():
    return jsonify(status="ok", service="interviewai", version="2.0.0-dev")


@api.get("/readiness")
def readiness():
    vision = bool(importlib.util.find_spec("mediapipe") and shutil.which("ffmpeg"))
    speech = bool(importlib.util.find_spec("faster_whisper") and shutil.which("ffmpeg") and all((Path(current_app.config["WHISPER_MODEL_DIR"]) / name).is_file() for name in ("model.bin", "config.json", "tokenizer.json")))
    ready = vision and speech
    return jsonify(status="ready" if ready else "partial" if vision or speech else "not_ready", inference_ready=ready, vision_available=vision, speech_available=speech, reason="Dependency and model-file check, not an inference test"), 200 if ready else 503


@api.route("/recordings/current", methods=["GET", "DELETE"])
def current():
    rid = session.get("recording_id")
    if request.method == "DELETE":
        if not csrf_valid():
            return jsonify(error="Invalid session token. Reload the page and try again."), 403
        manager = analysis_manager()
        with manager.lock:
            if manager.is_active(rid):
                return jsonify(error="Wait for the running analysis before deleting the recording."), 409
            try:
                delete_recording(media_root(), rid)
            except OSError:
                current_app.logger.exception("Recording deletion failed")
                return jsonify(error="Could not delete the recording. Try again."), 503
        session.pop("recording_id", None)
        return jsonify(recording=None)
    meta = current_meta(rid)
    if meta is None:
        session.pop("recording_id", None)
    return jsonify(recording=meta)


@api.post("/recordings")
def upload_recording():
    if not csrf_valid():
        return jsonify(error="Invalid session token. Reload the page and try again."), 403
    if request.form.get("consent") != "yes":
        return jsonify(error="Confirm permission to upload and store this recording."), 400
    source = request.form.get("source")
    if source not in {"live", "upload"}:
        return jsonify(error="Invalid recording source."), 400
    file = request.files.get("video")
    if not file or not file.filename:
        return jsonify(error="Choose a video file first."), 400
    root = media_root()
    manager = analysis_manager()
    if manager.is_active(session.get("recording_id")):
        return jsonify(error="Wait for the running analysis before replacing the recording."), 409
    try:
        with manager.lock:
            cleanup_expired(root, current_app.config["UPLOAD_RETENTION_HOURS"], excluded=(manager.active,))
        rid, meta = save_recording(root, file, source, current_app.config["MAX_VIDEO_SECONDS"])
        with manager.lock:
            try:
                if manager.is_active(session.get("recording_id")):
                    delete_recording(root, rid)
                    return jsonify(error="Wait for the running analysis before replacing the recording."), 409
                delete_recording(root, session.get("recording_id"))
            except OSError:
                delete_recording(root, rid)
                raise
    except MediaError as exc:
        return jsonify(error=str(exc)), exc.status
    except OSError:
        current_app.logger.exception("Temporary recording storage failed")
        return jsonify(error="Video storage is temporarily unavailable."), 503
    session["recording_id"] = rid
    return jsonify(recording=meta), 201


@api.route("/analysis/current", methods=["GET", "POST"])
def analysis():
    rid = session.get("recording_id")
    if request.method == "POST" and not csrf_valid():
        return jsonify(error="Invalid session token. Reload the page and try again."), 403
    meta = current_meta(rid)
    if not meta:
        return jsonify(error="Save a recording before starting analysis."), 404
    manager = current_app.extensions["analysis_manager"]
    if request.method == "GET":
        return jsonify(manager.status(media_root(), rid))
    try:
        state = manager.start(media_root(), rid, meta, dict(current_app.config))
        return jsonify(state), 202 if state["status"] == "running" else 200
    except BusyError as exc:
        return jsonify(error=str(exc)), 409
    except FileNotFoundError:
        return jsonify(error="Recording unavailable. Save a new video."), 404
