"""Flask application factory for Farm to Fork Phase 2 backend."""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from backend.config import CONFIG_MAP
from backend.extensions import store
from backend.routes import register_blueprints
from backend.schemas import ValidationError

ALLOWED_FRONTEND_PREFIXES = ("css/", "js/", "images/")


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Farm to Fork Flask application."""
    env_name = (config_name or os.environ.get("FLASK_ENV") or "development").lower()
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    app = Flask(__name__, static_folder=None)
    app.config.from_object(config_cls)

    if app.config.get("TESTING"):
        store.reset()

    register_blueprints(app)
    _register_frontend_routes(app)
    _register_error_handlers(app)

    return app


def _register_frontend_routes(app: Flask) -> None:
    """Serve the static frontend files safely without stale browser caching."""
    frontend_dir = Path(app.config["FRONTEND_DIR"])

    def _no_cache(response):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return response

    @app.get("/")
    def serve_homepage():
        return _no_cache(send_from_directory(frontend_dir, "index.html", max_age=0))

    @app.get("/<path:asset_path>")
    def serve_frontend_asset(asset_path: str):
        if asset_path == "index.html" or asset_path.startswith(ALLOWED_FRONTEND_PREFIXES):
            return _no_cache(send_from_directory(frontend_dir, asset_path, max_age=0))
        return jsonify({"error": "Resource not found."}), 404


def _register_error_handlers(app: Flask) -> None:
    """Return consistent JSON errors for API and validation failures."""

    @app.errorhandler(ValidationError)
    def handle_validation_error(err: ValidationError):
        payload = {"error": err.message}
        if err.field:
            payload["field"] = err.field
        return jsonify(payload), 400

    @app.errorhandler(404)
    def handle_not_found(_err):
        if request.path.startswith("/api"):
            return jsonify({"error": f"Endpoint '{request.path}' not found."}), 404
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_err):
        return jsonify({"error": f"Method {request.method} not allowed for '{request.path}'."}), 405

    @app.errorhandler(500)
    def handle_internal_error(_err):
        return jsonify({"error": "An unexpected server error occurred."}), 500
