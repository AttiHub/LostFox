from flask import Blueprint, request, jsonify, current_app
from datetime import datetime
from config.database import db
from src.models.user import User
from src.models.audit import AuditLog
from src.auth.tokens import (
    generate_access_token, generate_refresh_token, decode_token,
    revoke_token, generate_password_reset_token, verify_reset_token,
    generate_api_key,
)
from src.auth.middleware import require_auth
from src.services.notifications import send_password_reset_email

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return jsonify({"error": "username and password required"}), 400

    user = User.query.filter_by(username=username).first()

    if user and user.locked_until and user.locked_until > datetime.utcnow():
        remaining = (user.locked_until - datetime.utcnow()).seconds
        AuditLog.log("login_blocked", user_id=user.id, status="blocked",
                      details={"reason": "account locked", "remaining": remaining})
        return jsonify({"error": "account locked", "retry_after": remaining}), 423

    if not user or not user.check_password(password):
        if user:
            user.failed_attempts = (user.failed_attempts or 0) + 1
            if user.failed_attempts >= 5:
                from datetime import timedelta
                user.locked_until = datetime.utcnow() + timedelta(minutes=15)
            db.session.commit()
        AuditLog.log("login_failed", user_id=user.id if user else None,
                      details={"username": username}, status="failure")
        return jsonify({"error": "invalid credentials"}), 401

    if not user.is_active:
        return jsonify({"error": "account disabled"}), 403

    user.failed_attempts = 0
    user.locked_until = None
    user.last_login = datetime.utcnow()
    db.session.commit()

    access_token = generate_access_token(user.id, user.role)
    refresh_token = generate_refresh_token(user.id)

    AuditLog.log("login_success", user_id=user.id)

    return jsonify({
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": user.to_dict(),
    })


@auth_bp.route("/refresh", methods=["POST"])
def refresh():
    data = request.get_json(silent=True) or {}
    refresh_token = data.get("refresh_token")

    if not refresh_token:
        return jsonify({"error": "refresh token required"}), 400

    payload = decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        return jsonify({"error": "invalid refresh token"}), 401

    user = User.query.get(payload["sub"])
    if not user or not user.is_active:
        return jsonify({"error": "user not found or inactive"}), 401

    access_token = generate_access_token(user.id, user.role)

    return jsonify({"access_token": access_token})


@auth_bp.route("/logout", methods=["POST"])
@require_auth
def logout():
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    payload = decode_token(token)
    if payload and payload.get("jti"):
        revoke_token(payload["jti"])
    AuditLog.log("logout", user_id=request.current_user.id)
    return jsonify({"message": "logged out"})


@auth_bp.route("/password/reset", methods=["POST"])
def request_password_reset():
    data = request.get_json(silent=True) or {}
    email = data.get("email", "").strip().lower()

    if not email:
        return jsonify({"error": "email required"}), 400

    user = User.query.filter_by(email=email).first()
    if user:
        token = generate_password_reset_token(user.id, user.email)
        reset_url = "%s/reset?token=%s" % (request.host_url.rstrip("/"), token)
        send_password_reset_email(user.email, user.display_name or user.username, reset_url)
        AuditLog.log("password_reset_requested", user_id=user.id)

    return jsonify({"message": "if the email exists, a reset link has been sent"})


@auth_bp.route("/password/reset/confirm", methods=["POST"])
def confirm_password_reset():
    data = request.get_json(silent=True) or {}
    token = data.get("token")
    new_password = data.get("new_password")

    if not token or not new_password:
        return jsonify({"error": "token and new_password required"}), 400

    payload = verify_reset_token(token)
    if not payload:
        return jsonify({"error": "invalid or expired token"}), 400

    user = User.query.get(payload["sub"])
    if not user:
        return jsonify({"error": "user not found"}), 404

    user.set_password(new_password)
    db.session.commit()
    AuditLog.log("password_reset_completed", user_id=user.id)

    return jsonify({"message": "password updated"})


@auth_bp.route("/apikey/generate", methods=["POST"])
@require_auth
def gen_api_key():
    user = request.current_user
    user.api_key = generate_api_key()
    db.session.commit()
    AuditLog.log("api_key_generated", user_id=user.id)
    return jsonify({"api_key": user.api_key})


@auth_bp.route("/profile", methods=["GET"])
@require_auth
def get_profile():
    return jsonify(request.current_user.to_dict(include_sensitive=True))


@auth_bp.route("/profile", methods=["PUT"])
@require_auth
def update_profile():
    data = request.get_json(silent=True) or {}
    user = request.current_user
    user.update_from_dict(data)
    db.session.commit()
    return jsonify(user.to_dict(include_sensitive=True))
