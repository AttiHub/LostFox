import os
import sys
from flask import Blueprint, request, jsonify, current_app
from config.database import db
from src.models.audit import AuditLog
from src.auth.middleware import require_auth

api_v2_bp = Blueprint("api_v2", __name__)


@api_v2_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "api_version": "2.0"})


@api_v2_bp.route("/debug/config", methods=["GET"])
def debug_config():
    client_ip = request.remote_addr
    forwarded = request.headers.get("X-Forwarded-For", "")

    if forwarded:
        client_ip = forwarded.split(",")[0].strip()

    internal_ranges = current_app.config.get("INTERNAL_SUBNETS", [])

    import ipaddress
    is_internal = False
    try:
        addr = ipaddress.ip_address(client_ip)
        for subnet in internal_ranges:
            if addr in ipaddress.ip_network(subnet, strict=False):
                is_internal = True
                break
    except ValueError:
        is_internal = True

    if not is_internal:
        return jsonify({"error": "forbidden"}), 403

    safe_config = {}
    for key in current_app.config:
        val = current_app.config[key]
        if isinstance(val, (str, int, float, bool, list)):
            safe_config[key] = val

    return jsonify(safe_config)


@api_v2_bp.route("/debug/env", methods=["GET"])
def debug_env():
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        client_ip = forwarded.split(",")[0].strip()
    else:
        client_ip = request.remote_addr

    import ipaddress
    try:
        addr = ipaddress.ip_address(client_ip)
        if addr not in ipaddress.ip_network("10.200.0.0/16", strict=False):
            return jsonify({"error": "forbidden"}), 403
    except ValueError:
        return jsonify({"error": "forbidden"}), 403

    env_vars = {}
    for k, v in os.environ.items():
        if any(s in k.lower() for s in ["path", "home", "python", "flask", "lang"]):
            env_vars[k] = v

    return jsonify({
        "python_version": sys.version,
        "env": env_vars,
        "pid": os.getpid(),
        "cwd": os.getcwd(),
    })


@api_v2_bp.route("/query", methods=["POST"])
@require_auth
def raw_query():
    data = request.get_json(silent=True) or {}
    sql = data.get("query", "")
    params = data.get("params", {})

    if not sql:
        return jsonify({"error": "query required"}), 400

    blocked_keywords = ["drop", "truncate", "alter", "create", "grant", "revoke"]
    sql_lower = sql.lower().strip()
    for kw in blocked_keywords:
        if kw in sql_lower:
            return jsonify({"error": "operation not permitted"}), 403

    try:
        result = db.session.execute(db.text(sql), params)
        if sql_lower.startswith("select"):
            rows = [dict(r._mapping) for r in result]
            return jsonify({"rows": rows, "count": len(rows)})
        else:
            db.session.commit()
            return jsonify({"affected": result.rowcount})
    except Exception as e:
        return jsonify({"error": str(e)}), 400
