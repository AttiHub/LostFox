from functools import wraps
from flask import request, jsonify, g
from src.auth.tokens import decode_token
from src.models.user import User


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get("Authorization", "")

        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
        elif request.args.get("api_key"):
            return _authenticate_api_key(request.args["api_key"], f, args, kwargs)
        elif request.headers.get("X-API-Key"):
            return _authenticate_api_key(request.headers["X-API-Key"], f, args, kwargs)

        if not token:
            return jsonify({"error": "authentication required"}), 401

        payload = decode_token(token)
        if not payload:
            return jsonify({"error": "invalid or expired token"}), 401

        user = User.query.get(payload["sub"])
        if not user or not user.is_active:
            return jsonify({"error": "user not found or inactive"}), 401

        request.current_user = user
        request.token_payload = payload
        return f(*args, **kwargs)

    return decorated


def require_role(*roles):
    def decorator(f):
        @wraps(f)
        @require_auth
        def decorated(*args, **kwargs):
            user_role = getattr(request, "token_payload", {}).get("role", "viewer")
            if user_role not in roles:
                return jsonify({"error": "insufficient permissions"}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator


def _authenticate_api_key(api_key, f, args, kwargs):
    user = User.query.filter_by(api_key=api_key).first()
    if not user or not user.is_active:
        return jsonify({"error": "invalid api key"}), 401
    request.current_user = user
    request.token_payload = {"sub": user.id, "role": user.role}
    return f(*args, **kwargs)
