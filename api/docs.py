"""Declare routes with their request and response types.

Each route validates its input, wraps its output in {"data": ...} and documents itself, so the
OpenAPI document cannot drift from the code. React types can be generated from that document.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import wraps
from typing import Any

from flask import Blueprint, Response, jsonify, request
from pydantic import BaseModel, TypeAdapter

from .errors import ApiError
from .schemas import ErrorEnvelope, PageMeta

API_PREFIX = "/api/v1"


@dataclass
class Page:
    """A slice of a longer list. Serialised as data plus total, limit and offset."""

    items: list
    total: int
    limit: int
    offset: int


@dataclass
class Documented:
    method: str
    path: str
    summary: str
    tag: str
    status: int
    body: type[BaseModel] | None
    query: type[BaseModel] | None
    response: Any
    paged: bool
    errors: tuple[int, ...]
    multipart: dict[str, str] | None
    binary: bool
    multipart_required: tuple[str, ...] = ("file", "exercise")


REGISTRY: list[Documented] = []


def _parse_json(model: type[BaseModel]) -> BaseModel:
    payload = request.get_json(silent=True)
    if payload is None:
        raise ApiError(400, "invalid_json", "The request body must be valid JSON.")
    return model.model_validate(payload)


def route(
    blueprint: Blueprint,
    path: str,
    method: str = "GET",
    *,
    summary: str,
    tag: str,
    response: Any = None,
    status: int = 200,
    body: type[BaseModel] | None = None,
    query: type[BaseModel] | None = None,
    paged: bool = False,
    errors: tuple[int, ...] = (),
    multipart: dict[str, str] | None = None,
    binary: bool = False,
    multipart_required: tuple[str, ...] = ("file", "exercise"),
):
    def decorator(handler):
        adapter = TypeAdapter(list[response] if paged else response) if response is not None else None

        @wraps(handler)
        def wrapper(**kwargs):
            if body is not None:
                kwargs["body"] = _parse_json(body)
            if query is not None:
                kwargs["query"] = query.model_validate(request.args.to_dict())
            result = handler(**kwargs)
            if isinstance(result, Response):
                return result
            if adapter is None:
                return "", 204
            if paged:
                meta = PageMeta(total=result.total, limit=result.limit, offset=result.offset)
                return jsonify({"data": adapter.dump_python(result.items, mode="json"), "meta": meta.model_dump()}), status
            return jsonify({"data": adapter.dump_python(result, mode="json")}), status

        blueprint.add_url_rule(path, endpoint=handler.__name__, view_func=wrapper, methods=[method])
        REGISTRY.append(Documented(method, path, summary, tag, status, body, query, response, paged, errors, multipart, binary, multipart_required))
        return wrapper

    return decorator


# ---------------------------------------------------------------- OpenAPI


def _schema(python_type: Any, components: dict[str, Any]) -> dict[str, Any]:
    schema = TypeAdapter(python_type).json_schema(ref_template="#/components/schemas/{model}")
    components.update(schema.pop("$defs", {}))
    if isinstance(python_type, type) and issubclass(python_type, BaseModel):
        # Named components give generated TypeScript types proper names.
        components[python_type.__name__] = schema
        return {"$ref": f"#/components/schemas/{python_type.__name__}"}
    return schema


def _openapi_path(path: str) -> tuple[str, list[dict[str, Any]]]:
    parameters = []

    def replace(match: re.Match[str]) -> str:
        converter, name = match.group(1), match.group(2)
        parameters.append({"name": name, "in": "path", "required": True, "schema": {"type": "integer" if converter == "int" else "string"}})
        return "{" + name + "}"

    return API_PREFIX + re.sub(r"<(?:(\w+):)?(\w+)>", replace, path), parameters


def openapi_document() -> dict[str, Any]:
    components: dict[str, Any] = {}
    paths: dict[str, Any] = {}
    _schema(ErrorEnvelope, components)

    for item in REGISTRY:
        path, parameters = _openapi_path(item.path)
        operation: dict[str, Any] = {"summary": item.summary, "tags": [item.tag], "operationId": f"{item.method.lower()}{re.sub(r'[^a-zA-Z0-9]+', '_', item.path)}"}

        if item.query is not None:
            query_schema = item.query.model_json_schema(ref_template="#/components/schemas/{model}")
            components.update(query_schema.pop("$defs", {}))
            required = set(query_schema.get("required", []))
            parameters += [{"name": name, "in": "query", "required": name in required, "schema": spec} for name, spec in query_schema.get("properties", {}).items()]
        if parameters:
            operation["parameters"] = parameters

        if item.body is not None:
            operation["requestBody"] = {"required": True, "content": {"application/json": {"schema": _schema(item.body, components)}}}
        if item.multipart is not None:
            fields = {name: ({"type": "string", "format": "binary"} if kind == "file" else {"type": "string" if kind == "string" else kind}) for name, kind in item.multipart.items()}
            operation["requestBody"] = {"required": True, "content": {"multipart/form-data": {"schema": {"type": "object", "properties": fields, "required": list(item.multipart_required)}}}}

        responses: dict[str, Any] = {}
        if item.binary:
            responses[str(item.status)] = {"description": "The media file. Supports byte-range requests for seeking.", "content": {"video/mp4": {}, "image/jpeg": {}}}
        elif item.response is None:
            responses[str(item.status)] = {"description": "Done, with no content."}
        else:
            inner = _schema(list[item.response] if item.paged else item.response, components)
            properties = {"data": inner}
            if item.paged:
                properties["meta"] = _schema(PageMeta, components)
            responses[str(item.status)] = {"description": "Success", "content": {"application/json": {"schema": {"type": "object", "properties": properties, "required": list(properties)}}}}
        for code in (*item.errors, *((422,) if item.body or item.query else ())):
            responses.setdefault(str(code), {"description": "See error.code and error.message", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}}})
        operation["responses"] = responses
        paths.setdefault(path, {})[item.method.lower()] = operation

    return {
        "openapi": "3.1.0",
        "info": {
            "title": "FORMVISION AI API",
            "version": "1.0.0",
            "description": "Personal trainer plans, exercise library, form analysis, workout history and progression. General guidance only, not medical advice.",
        },
        "paths": paths,
        "components": {"schemas": components},
    }
