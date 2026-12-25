"""InterviewAI application factory."""
from flask import Flask

from .config import load_config
from .routes.web import web
from .routes.api import api


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(load_config(config))
    app.register_blueprint(web)
    app.register_blueprint(api, url_prefix="/api/v1")
    return app
