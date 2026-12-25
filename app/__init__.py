"""InterviewAI application factory."""
from pathlib import Path

import click
from flask import Flask

from .services.media import cleanup_expired
from .services.analysis_jobs import AnalysisManager

from .config import load_config
from .routes.web import web
from .routes.api import api


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(load_config(config))
    app.config.setdefault("UPLOAD_DIRECTORY", str(Path(app.instance_path) / "recordings"))
    app.extensions["analysis_manager"] = AnalysisManager()

    @app.cli.command("cleanup-uploads")
    def cleanup_uploads():
        count = cleanup_expired(Path(app.config["UPLOAD_DIRECTORY"]), app.config["UPLOAD_RETENTION_HOURS"])
        click.echo(f"Removed {count} expired recording(s).")

    app.register_blueprint(web)
    app.register_blueprint(api, url_prefix="/api/v1")
    return app
