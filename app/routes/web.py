"""Public web pages."""
from pathlib import Path
import secrets

from flask import Blueprint, current_app, make_response, render_template, session

web = Blueprint("web", __name__)

FEATURES = (
    {"icon": "◉", "title": "Eye contact", "description": "Explore estimated gaze direction and camera-facing patterns over time."},
    {"icon": "◡", "title": "Facial movement", "description": "Review visible expression changes, without inferring internal emotions."},
    {"icon": "↕", "title": "Posture", "description": "Observe visible head and shoulder alignment when landmarks are available."},
    {"icon": "≋", "title": "Speech pace", "description": "Reflect on speaking rate, pauses and the rhythm of your answers."},
    {"icon": "“", "title": "Filler words", "description": "Find recurring verbal fillers and review their context in a transcript."},
    {"icon": "✋", "title": "Hand gestures", "description": "Explore visible hand movements and gesture patterns during practice."},
)


@web.get("/")
def index():
    image = Path(current_app.static_folder) / "images" / "interview-practice.webp"
    return render_template("index.html", features=FEATURES, hero_image=image.is_file())


def capture_page(mode):
    token = session.setdefault("capture_csrf", secrets.token_urlsafe(32))
    config = current_app.config
    response = make_response(render_template("capture.html", mode=mode, csrf_token=token,
                           max_bytes=max(0, config["MAX_CONTENT_LENGTH"] - 65536),
                           max_recording_seconds=min(config["MAX_RECORDING_SECONDS"], config["MAX_VIDEO_SECONDS"]),
                           max_video_seconds=config["MAX_VIDEO_SECONDS"], retention_hours=config["UPLOAD_RETENTION_HOURS"]))
    response.headers["Cache-Control"] = "no-store"
    return response


@web.get("/live")
def live():
    return capture_page("live")


@web.get("/upload")
def upload():
    return capture_page("upload")


@web.get("/analysis")
def analysis_page():
    token = session.setdefault("capture_csrf", secrets.token_urlsafe(32))
    response = make_response(render_template("analysis.html", csrf_token=token))
    response.headers["Cache-Control"] = "no-store"
    return response
