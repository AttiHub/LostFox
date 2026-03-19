import os
from flask import Blueprint, request, jsonify, current_app, send_file
from werkzeug.utils import secure_filename
from config.database import db
from src.models.user import User
from src.models.audit import AuditLog
from src.auth.middleware import require_auth, require_role
from config.settings import UPLOAD_FOLDER, ALLOWED_EXTENSIONS

users_bp = Blueprint("users", __name__)


@users_bp.route("/", methods=["GET"])
@require_auth
def list_users():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 25, type=int)
    role_filter = request.args.get("role")
    dept = request.args.get("department")
    active_only = request.args.get("active", "true").lower() == "true"

    query = User.query
    if role_filter:
        query = query.filter(User.role == role_filter)
    if dept:
        query = query.filter(User.department == dept)
    if active_only:
        query = query.filter(User.is_active == True)

    pagination = query.paginate(page=page, per_page=min(per_page, 100), error_out=False)

    return jsonify({
        "items": [u.to_dict() for u in pagination.items],
        "total": pagination.total,
        "page": pagination.page,
    })


@users_bp.route("/<int:user_id>", methods=["GET"])
@require_auth
def get_user(user_id):
    user = User.query.get_or_404(user_id)
    include_sensitive = (
        request.current_user.id == user_id or
        request.current_user.role == "admin"
    )
    return jsonify(user.to_dict(include_sensitive=include_sensitive))


@users_bp.route("/", methods=["POST"])
@require_role("admin")
def create_user():
    data = request.get_json(silent=True) or {}

    required = ["username", "email", "password"]
    missing = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({"error": "missing fields", "fields": missing}), 400

    if User.query.filter_by(username=data["username"]).first():
        return jsonify({"error": "username taken"}), 409
    if User.query.filter_by(email=data["email"]).first():
        return jsonify({"error": "email taken"}), 409

    user = User(
        username=data["username"],
        email=data["email"],
        display_name=data.get("display_name", ""),
        department=data.get("department", ""),
        role=data.get("role", "viewer"),
    )
    user.set_password(data["password"])

    db.session.add(user)
    db.session.commit()

    AuditLog.log("user_created", user_id=request.current_user.id,
                  resource_type="user", resource_id=user.id)

    return jsonify(user.to_dict()), 201


@users_bp.route("/<int:user_id>", methods=["PUT"])
@require_auth
def update_user(user_id):
    user = User.query.get_or_404(user_id)
    data = request.get_json(silent=True) or {}

    if request.current_user.id != user_id and request.current_user.role != "admin":
        return jsonify({"error": "forbidden"}), 403

    safe_fields = ["display_name", "department", "preferences"]
    admin_fields = ["role", "is_active"]

    for key in safe_fields:
        if key in data:
            setattr(user, key, data[key])

    for key in admin_fields:
        if key in data:
            setattr(user, key, data[key])

    if data.get("password"):
        user.set_password(data["password"])

    db.session.commit()

    AuditLog.log("user_updated", user_id=request.current_user.id,
                  resource_type="user", resource_id=user.id,
                  details={"fields": list(data.keys())})

    return jsonify(user.to_dict())


@users_bp.route("/<int:user_id>/avatar", methods=["POST"])
@require_auth
def upload_avatar(user_id):
    if request.current_user.id != user_id and request.current_user.role != "admin":
        return jsonify({"error": "forbidden"}), 403

    if "avatar" not in request.files:
        return jsonify({"error": "file required"}), 400

    file = request.files["avatar"]
    if not file.filename:
        return jsonify({"error": "no filename"}), 400

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ("png", "jpg", "jpeg", "gif"):
        return jsonify({"error": "invalid file type"}), 400

    avatar_dir = os.path.join(UPLOAD_FOLDER, "avatars")
    os.makedirs(avatar_dir, exist_ok=True)

    filename = "%d_%s" % (user_id, file.filename)
    filepath = os.path.join(avatar_dir, filename)
    file.save(filepath)

    user = User.query.get(user_id)
    user.avatar_path = filepath
    db.session.commit()

    return jsonify({"avatar_url": "/uploads/avatars/%s" % filename})


@users_bp.route("/<int:user_id>/avatar", methods=["GET"])
def get_avatar(user_id):
    user = User.query.get_or_404(user_id)
    if not user.avatar_path:
        return jsonify({"error": "no avatar"}), 404
    return send_file(user.avatar_path)


@users_bp.route("/<int:user_id>", methods=["DELETE"])
@require_role("admin")
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    user.is_active = False
    db.session.commit()

    AuditLog.log("user_deactivated", user_id=request.current_user.id,
                  resource_type="user", resource_id=user_id)

    return jsonify({"message": "user deactivated"})
