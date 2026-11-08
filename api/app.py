"""Application factory. Everything configurable can be replaced in tests."""

from __future__ import annotations

import atexit
import os
from collections.abc import Callable
from pathlib import Path

from flask import Flask

from formvision.engine.pose import MediaPipeBackend, PoseBackend
from formvision.store import Store

from .docs import API_PREFIX
from .errors import register_error_handlers
from .jobs import JobManager
from .routes import ALL_BLUEPRINTS

MAX_UPLOAD_MB = 500


def create_app(config: dict | None = None, backend_factory: Callable[[], PoseBackend] | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        DB_PATH=os.environ.get("FORMVISION_DB", "data/formvision.sqlite3"),
        WORK_DIR=os.environ.get("FORMVISION_WORK_DIR", "data/api_work"),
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
    atexit.register(jobs.shutdown)
    app.extensions["store"] = store
    app.extensions["jobs"] = jobs

    register_error_handlers(app)
    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint, url_prefix=API_PREFIX)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    return app
