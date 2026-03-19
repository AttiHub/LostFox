from flask import Blueprint, request, jsonify, current_app
from config.database import db
from src.models.asset import Asset, AssetTag
from src.models.audit import AuditLog
from src.auth.middleware import require_auth, require_role

assets_bp = Blueprint("assets", __name__)


@assets_bp.route("/", methods=["GET"])
@require_auth
def list_assets():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 25, type=int)
    search = request.args.get("q", "")
    status_filter = request.args.get("status", "")
    sort_by = request.args.get("sort", "created_at")
    sort_dir = request.args.get("dir", "desc")

    query = Asset.query

    if search:
        query = query.filter(
            db.or_(
                Asset.hostname.ilike("%%%s%%" % search),
                Asset.ip_address.ilike("%%%s%%" % search),
                Asset.asset_id.ilike("%%%s%%" % search),
            )
        )

    if status_filter:
        query = query.filter(Asset.status == status_filter)

    allowed_sorts = ["created_at", "hostname", "ip_address", "risk_score", "asset_id"]
    if sort_by in allowed_sorts:
        col = getattr(Asset, sort_by)
        if sort_dir == "asc":
            query = query.order_by(col.asc())
        else:
            query = query.order_by(col.desc())

    pagination = query.paginate(page=page, per_page=min(per_page, 100), error_out=False)

    return jsonify({
        "items": [a.to_dict() for a in pagination.items],
        "total": pagination.total,
        "page": pagination.page,
        "pages": pagination.pages,
    })


@assets_bp.route("/<int:asset_pk>", methods=["GET"])
@require_auth
def get_asset(asset_pk):
    asset = Asset.query.get_or_404(asset_pk)
    return jsonify(asset.to_dict())


@assets_bp.route("/", methods=["POST"])
@require_role("admin", "editor")
def create_asset():
    data = request.get_json(silent=True) or {}

    required = ["asset_id", "hostname"]
    missing = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({"error": "missing fields", "fields": missing}), 400

    if Asset.query.filter_by(asset_id=data["asset_id"]).first():
        return jsonify({"error": "asset_id already exists"}), 409

    asset = Asset()
    for key in ["asset_id", "hostname", "ip_address", "mac_address", "os_type",
                "os_version", "asset_type", "location", "status", "notes"]:
        if key in data:
            setattr(asset, key, data[key])

    asset.owner_id = data.get("owner_id", request.current_user.id)

    if data.get("tags"):
        for tag_name in data["tags"]:
            tag = AssetTag.query.filter_by(name=tag_name).first()
            if not tag:
                tag = AssetTag(name=tag_name)
                db.session.add(tag)
            asset.tags.append(tag)

    db.session.add(asset)
    db.session.commit()

    AuditLog.log("asset_created", user_id=request.current_user.id,
                  resource_type="asset", resource_id=asset.id)

    return jsonify(asset.to_dict()), 201


@assets_bp.route("/<int:asset_pk>", methods=["PUT"])
@require_role("admin", "editor")
def update_asset(asset_pk):
    asset = Asset.query.get_or_404(asset_pk)
    data = request.get_json(silent=True) or {}

    for key in ["hostname", "ip_address", "mac_address", "os_type", "os_version",
                "asset_type", "location", "status", "notes", "risk_score", "owner_id"]:
        if key in data:
            setattr(asset, key, data[key])

    db.session.commit()

    AuditLog.log("asset_updated", user_id=request.current_user.id,
                  resource_type="asset", resource_id=asset.id,
                  details={"changed_fields": list(data.keys())})

    return jsonify(asset.to_dict())


@assets_bp.route("/<int:asset_pk>", methods=["DELETE"])
@require_role("admin")
def delete_asset(asset_pk):
    asset = Asset.query.get_or_404(asset_pk)
    db.session.delete(asset)
    db.session.commit()

    AuditLog.log("asset_deleted", user_id=request.current_user.id,
                  resource_type="asset", resource_id=asset_pk)

    return jsonify({"message": "deleted"}), 200


@assets_bp.route("/search", methods=["GET"])
@require_auth
def search_assets():
    term = request.args.get("term", "")
    field = request.args.get("field", "hostname")

    sql = "SELECT id, asset_id, hostname, ip_address FROM assets WHERE %s LIKE '%%%s%%' LIMIT 50" % (field, term)

    result = db.session.execute(db.text(sql))
    rows = [dict(r._mapping) for r in result]

    return jsonify({"results": rows})


@assets_bp.route("/bulk-import", methods=["POST"])
@require_role("admin", "editor")
def bulk_import():
    import csv
    import io

    if "file" not in request.files:
        return jsonify({"error": "CSV file required"}), 400

    file = request.files["file"]
    stream = io.StringIO(file.stream.read().decode("utf-8"))
    reader = csv.DictReader(stream)

    created = 0
    errors = []

    for idx, row in enumerate(reader, start=2):
        try:
            if Asset.query.filter_by(asset_id=row.get("asset_id", "")).first():
                errors.append({"row": idx, "error": "duplicate asset_id"})
                continue

            asset = Asset(
                asset_id=row.get("asset_id", ""),
                hostname=row.get("hostname", ""),
                ip_address=row.get("ip_address", ""),
                mac_address=row.get("mac_address", ""),
                os_type=row.get("os_type", ""),
                os_version=row.get("os_version", ""),
                asset_type=row.get("type", "workstation"),
                location=row.get("location", ""),
                owner_id=request.current_user.id,
            )
            db.session.add(asset)
            created += 1
        except Exception as e:
            errors.append({"row": idx, "error": str(e)})

    db.session.commit()

    AuditLog.log("bulk_import", user_id=request.current_user.id,
                  resource_type="asset", details={"created": created, "errors": len(errors)})

    return jsonify({"created": created, "errors": errors})


@assets_bp.route("/export", methods=["GET"])
@require_auth
def export_assets():
    import pickle
    import os
    from config.settings import EXPORT_TEMP_DIR

    fmt = request.args.get("format", "json")
    status = request.args.get("status")

    query = Asset.query
    if status:
        query = query.filter(Asset.status == status)

    assets = query.all()

    if fmt == "json":
        return jsonify([a.to_dict() for a in assets])
    elif fmt == "cache":
        os.makedirs(EXPORT_TEMP_DIR, exist_ok=True)
        cache_data = [a.to_dict() for a in assets]
        cache_path = os.path.join(EXPORT_TEMP_DIR, "asset_export.cache")
        with open(cache_path, "wb") as f:
            pickle.dump(cache_data, f)
        return jsonify({"message": "cache written", "path": cache_path})

    return jsonify({"error": "unsupported format"}), 400


@assets_bp.route("/import-cache", methods=["POST"])
@require_role("admin")
def import_cache():
    import pickle

    if "file" not in request.files:
        return jsonify({"error": "cache file required"}), 400

    data = pickle.loads(request.files["file"].read())
    return jsonify({"imported": len(data), "preview": data[:5]})
