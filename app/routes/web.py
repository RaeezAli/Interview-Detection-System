"""Public web pages."""
from pathlib import Path

from flask import Blueprint, current_app, render_template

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
