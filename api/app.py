"""Application factory. Everything configurable can be replaced in tests."""

from __future__ import annotations

import atexit
import os
from collections.abc import Callable
from pathlib import Path

from flask import Flask, send_from_directory
from werkzeug.exceptions import NotFound

from formvision.engine.pose import MediaPipeBackend, PoseBackend
from formvision.store import Store

from .docs import API_PREFIX
from .errors import ApiError, register_error_handlers
from .jobs import JobManager
from .live import LiveManager
from .routes import ALL_BLUEPRINTS

MAX_UPLOAD_MB = 500
WEB_DIST = Path(__file__).resolve().parents[1] / "web" / "dist"


def create_app(config: dict | None = None, backend_factory: Callable[[], PoseBackend] | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        DB_PATH=os.environ.get("FORMVISION_DB", "data/formvision.sqlite3"),
        WORK_DIR=os.environ.get("FORMVISION_WORK_DIR", "data/api_work"),
        WEB_DIST=str(WEB_DIST),
        MAX_CONTENT_LENGTH=MAX_UPLOAD_MB * 1024 * 1024,
        JOB_TTL_S=3600.0,
        MAX_PENDING_JOBS=3,
        JSON_SORT_KEYS=False,
    )
    app.config.update(config or {})

    store = Store(app.config["DB_PATH"])
    jobs = JobManager(
        Path(app.config["WORK_DIR"]), store, backend_factory or MediaPipeBackend,
        ttl_s=app.config["JOB_TTL_S"], max_pending=app.config["MAX_PENDING_JOBS"],
    )
    live = LiveManager(store, backend_factory or MediaPipeBackend)
    atexit.register(jobs.shutdown)
    atexit.register(live.shutdown)
    app.extensions["store"] = store
    app.extensions["jobs"] = jobs
    app.extensions["live"] = live

    register_error_handlers(app)
    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint, url_prefix=API_PREFIX)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def frontend(path: str):
        """Serve the built React app from one local URL, so production needs no second server."""
        if path == "api" or path.startswith("api/"):
            raise NotFound()
        dist = Path(app.config["WEB_DIST"]).resolve()
        if not (dist / "index.html").exists():
            raise ApiError(404, "frontend_not_built", "The frontend hasn't been built yet. Run `npm run build` in the web folder.")
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(dist):
            # Built assets have hashed names, so they can be cached for good.
            max_age = 31536000 if path.startswith("assets/") else 3600
            return send_from_directory(dist, path, max_age=max_age)
        if path.startswith("assets/") or Path(path).suffix:
            raise NotFound()
        # Every other path is a screen in the app, which the browser's router will show.
        response = send_from_directory(dist, "index.html", max_age=0)
        response.headers["Cache-Control"] = "no-cache"
        return response

    return app
