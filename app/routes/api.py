"""Versioned API; capture is available, inference is not yet implemented."""
from pathlib import Path
import secrets

from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.exceptions import RequestEntityTooLarge

from ..services.media import MediaError, cleanup_expired, current_recording, delete_recording, save_recording

api = Blueprint("api", __name__)


def media_root():
    return Path(current_app.config["UPLOAD_DIRECTORY"])


def csrf_valid():
    expected = session.get("capture_csrf", "")
    received = request.headers.get("X-CSRF-Token", "")
    return bool(expected and received and secrets.compare_digest(expected, received))


@api.after_request
def private_response(response):
    if request.path.startswith("/api/v1/recordings"):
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
    return jsonify(status="not_ready", inference_ready=False,
                   reason="Inference pipeline is not implemented yet"), 503


@api.route("/recordings/current", methods=["GET", "DELETE"])
def current():
    rid = session.get("recording_id")
    if request.method == "DELETE":
        if not csrf_valid():
            return jsonify(error="Invalid session token. Reload the page and try again."), 403
        try:
            delete_recording(media_root(), rid)
        except OSError:
            current_app.logger.exception("Recording deletion failed")
            return jsonify(error="Could not delete the recording. Try again."), 503
        session.pop("recording_id", None)
        return jsonify(recording=None)
    meta = current_recording(media_root(), rid, current_app.config["UPLOAD_RETENTION_HOURS"])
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
    try:
        cleanup_expired(root, current_app.config["UPLOAD_RETENTION_HOURS"])
        rid, meta = save_recording(root, file, source, current_app.config["MAX_VIDEO_SECONDS"])
        try:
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
