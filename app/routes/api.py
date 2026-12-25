"""Versioned API; liveness does not imply inference readiness."""
from flask import Blueprint, jsonify

api = Blueprint("api", __name__)


@api.get("/health")
def health():
    return jsonify(status="ok", service="interviewai", version="2.0.0-dev")


@api.get("/readiness")
def readiness():
    return jsonify(status="not_ready", inference_ready=False,
                   reason="Inference pipeline is not implemented yet"), 503
