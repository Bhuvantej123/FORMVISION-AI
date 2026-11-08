"""One error shape for every failure: {"error": {"code", "message", "details"}}."""

from __future__ import annotations

import logging

from flask import Flask, jsonify
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from formvision.engine.media import MediaError
from formvision.trainer.planner import PlanRefused

logger = logging.getLogger(__name__)

_HTTP_CODES = {400: "bad_request", 404: "not_found", 405: "method_not_allowed", 415: "unsupported_media_type"}


class ApiError(Exception):
    """An expected failure. The message is safe and useful to show to the user."""

    def __init__(self, status: int, code: str, message: str, details: list | None = None) -> None:
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details or []


def not_found(what: str) -> ApiError:
    return ApiError(404, f"{what}_not_found", f"That {what.replace('_', ' ')} could not be found.")


def _body(code: str, message: str, details: list | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or []}}


def validation_details(error: ValidationError) -> list[dict]:
    """Say what is wrong with each field, without echoing what was sent."""
    return [{"field": ".".join(str(part) for part in item["loc"]), "message": item["msg"]} for item in error.errors()]


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def api_error(error: ApiError):
        return jsonify(_body(error.code, error.message, error.details)), error.status

    @app.errorhandler(ValidationError)
    def invalid(error: ValidationError):
        return jsonify(_body("validation_error", "Some of the information sent is not valid.", validation_details(error))), 422

    @app.errorhandler(PlanRefused)
    def safety_refused(error: PlanRefused):
        return jsonify(_body("safety_acceptance_required", str(error))), 403

    @app.errorhandler(MediaError)
    def media_error(error: MediaError):
        return jsonify(_body("unreadable_media", str(error))), 422

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(error: RequestEntityTooLarge):
        limit = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return jsonify(_body("file_too_large", f"This file is too large. The limit is {limit} MB.")), 413

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException):
        return jsonify(_body(_HTTP_CODES.get(error.code, "http_error"), error.description or "The request could not be completed.")), error.code

    @app.errorhandler(Exception)
    def unexpected(error: Exception):
        logger.exception("Unhandled API error")
        return jsonify(_body("internal_error", "Something went wrong on the server. Please try again.")), 500
