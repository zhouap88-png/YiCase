"""Swagger / OpenAPI 规范解析 → 端点列表。支持 Swagger 2.0 和 OpenAPI 3.0。"""
from __future__ import annotations

import json
from typing import Any


def parse_spec(raw: dict[str, Any]) -> dict[str, Any]:
    """解析 Swagger/OpenAPI JSON,返回标准化的元信息 + 端点列表。

    Returns:
        {
          "version": "2.0" | "3.0.x",
          "title": str,
          "base_url": str | None,
          "endpoints": [
            {"method": "get", "path": "/users", "summary": ..., "description": ...,
             "tags": [...], "parameters": [...], "request_body": ..., "responses": ...},
            ...
          ]
        }
    """
    version = _detect_version(raw)
    info = raw.get("info", {})
    title = info.get("title", "")

    if version == "2.0":
        base_url = _build_base_url_v2(raw)
        endpoints = _parse_paths_v2(raw)
    else:
        base_url = _build_base_url_v3(raw)
        endpoints = _parse_paths_v3(raw)

    return {
        "version": version,
        "title": title,
        "base_url": base_url,
        "endpoints": endpoints,
    }


# ── 内部实现 ──────────────────────────────────────────────

_METHODS = {"get", "post", "put", "delete", "patch", "options", "head"}


def _detect_version(raw: dict[str, Any]) -> str:
    if "swagger" in raw:
        return "2.0"
    return raw.get("openapi", "3.0.0")


def _build_base_url_v2(raw: dict[str, Any]) -> str | None:
    host = raw.get("host")
    if not host:
        return None
    base_path = raw.get("basePath", "")
    schemes = raw.get("schemes", ["https"])
    scheme = schemes[0] if schemes else "https"
    return f"{scheme}://{host}{base_path}"


def _build_base_url_v3(raw: dict[str, Any]) -> str | None:
    servers = raw.get("servers", [])
    if not servers:
        return None
    return servers[0].get("url")


def _parse_paths_v2(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Swagger 2.0 解析。"""
    endpoints: list[dict[str, Any]] = []
    paths = raw.get("paths", {})
    # 全局参数
    global_params = raw.get("parameters", {})

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method in _METHODS:
            op = path_item.get(method)
            if not isinstance(op, dict):
                continue
            params = _merge_params_v2(
                path_item.get("parameters", []),
                op.get("parameters", []),
                global_params,
            )
            endpoints.append({
                "method": method.upper(),
                "path": path,
                "summary": op.get("summary"),
                "description": op.get("description"),
                "tags": op.get("tags"),
                "parameters": params,
                "request_body": _extract_body_v2(params),
                "responses": _simplify_responses(op.get("responses", {})),
            })
    return endpoints


def _parse_paths_v3(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """OpenAPI 3.0 解析。"""
    endpoints: list[dict[str, Any]] = []
    paths = raw.get("paths", {})

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        # 路径级参数
        path_params = _normalize_params_v3(path_item.get("parameters", []))
        for method in _METHODS:
            op = path_item.get(method)
            if not isinstance(op, dict):
                continue
            op_params = _normalize_params_v3(op.get("parameters", []))
            merged = _dedupe_params(path_params, op_params)
            req_body = _extract_request_body_v3(op.get("requestBody"))
            endpoints.append({
                "method": method.upper(),
                "path": path,
                "summary": op.get("summary"),
                "description": op.get("description"),
                "tags": op.get("tags"),
                "parameters": merged,
                "request_body": req_body,
                "responses": _simplify_responses(op.get("responses", {})),
            })
    return endpoints


# ── 参数辅助 ──────────────────────────────────────────────

def _merge_params_v2(
    path_params: list[dict],
    op_params: list[dict],
    global_params: dict[str, dict],
) -> list[dict[str, Any]]:
    """合并 Swagger 2.0 的路径级 + 操作级 + 全局参数($ref)。"""
    resolved: list[dict[str, Any]] = []
    for p in path_params + op_params:
        if "$ref" in p:
            ref_name = p["$ref"].rsplit("/", 1)[-1]
            p = global_params.get(ref_name, p)
        resolved.append({
            "name": p.get("name", ""),
            "in": p.get("in", "query"),
            "required": p.get("required", False),
            "type": p.get("type", p.get("schema", {}).get("type", "string")),
            "description": p.get("description"),
        })
    return _dedupe_params([], resolved)


def _normalize_params_v3(params: list[dict | Any]) -> list[dict[str, Any]]:
    """OpenAPI 3.0 参数标准化(取 schema.type)。"""
    out: list[dict[str, Any]] = []
    for p in params:
        if not isinstance(p, dict):
            continue
        schema = p.get("schema", {})
        out.append({
            "name": p.get("name", ""),
            "in": p.get("in", "query"),
            "required": p.get("required", False),
            "type": schema.get("type", "string"),
            "description": p.get("description"),
        })
    return out


def _dedupe_params(
    path_params: list[dict[str, Any]],
    op_params: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """操作级参数覆盖路径级同名参数。"""
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    for p in path_params:
        seen[(p["name"], p["in"])] = p
    for p in op_params:
        seen[(p["name"], p["in"])] = p
    return list(seen.values())


def _extract_body_v2(params: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Swagger 2.0: in=body 的参数就是 request body。"""
    for p in params:
        if p.get("in") == "body":
            return {"type": p.get("type", "object"), "description": p.get("description")}
    return None


def _extract_request_body_v3(rb: dict | None) -> dict[str, Any] | None:
    """OpenAPI 3.0 requestBody → 简化表示。"""
    if not rb or not isinstance(rb, dict):
        return None
    content = rb.get("content", {})
    # 优先 application/json
    json_ct = content.get("application/json", {})
    schema = json_ct.get("schema", {})
    return {
        "required": rb.get("required", False),
        "content_type": "application/json" if json_ct else next(iter(content), None),
        "schema": _simplify_schema(schema),
    }


def _simplify_responses(responses: dict[str, Any]) -> dict[str, Any]:
    """把 responses 简化为 {status_code: {description, schema}}。"""
    out: dict[str, Any] = {}
    for code, resp in responses.items():
        if not isinstance(resp, dict):
            continue
        entry: dict[str, Any] = {"description": resp.get("description", "")}
        # v3: content → application/json → schema
        content = resp.get("content", {})
        if content:
            json_ct = content.get("application/json", {})
            schema = json_ct.get("schema")
            if schema:
                entry["schema"] = _simplify_schema(schema)
        # v2: schema directly
        elif "schema" in resp:
            entry["schema"] = _simplify_schema(resp["schema"])
        out[str(code)] = entry
    return out


def _simplify_schema(schema: dict[str, Any] | None) -> dict[str, Any] | None:
    """取 JSON Schema 的关键字段,避免嵌套过深。"""
    if not schema or not isinstance(schema, dict):
        return None
    return {
        "type": schema.get("type"),
        "properties": list(schema.get("properties", {}).keys()) if schema.get("properties") else None,
        "required": schema.get("required"),
        "items": schema.get("items", {}).get("type") if schema.get("items") else None,
    }
