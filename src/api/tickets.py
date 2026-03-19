from flask import Blueprint, request, jsonify, current_app
from datetime import datetime
from config.database import db
from src.models.ticket import Ticket, TicketComment
from src.models.audit import AuditLog
from src.auth.middleware import require_auth, require_role

tickets_bp = Blueprint("tickets", __name__)


@tickets_bp.route("/", methods=["GET"])
@require_auth
def list_tickets():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 25, type=int)
    status = request.args.get("status")
    severity = request.args.get("severity")
    assigned = request.args.get("assigned_to", type=int)
    category = request.args.get("category")

    query = Ticket.query

    if status:
        query = query.filter(Ticket.status == status)
    if severity:
        query = query.filter(Ticket.severity == severity)
    if assigned:
        query = query.filter(Ticket.assigned_to == assigned)
    if category:
        query = query.filter(Ticket.category == category)

    query = query.order_by(Ticket.updated_at.desc())
    pagination = query.paginate(page=page, per_page=min(per_page, 100), error_out=False)

    return jsonify({
        "items": [t.to_dict() for t in pagination.items],
        "total": pagination.total,
        "page": pagination.page,
        "pages": pagination.pages,
    })


@tickets_bp.route("/<int:ticket_pk>", methods=["GET"])
@require_auth
def get_ticket(ticket_pk):
    ticket = Ticket.query.get_or_404(ticket_pk)
    include_comments = request.args.get("comments", "false").lower() == "true"
    return jsonify(ticket.to_dict(include_comments=include_comments))


@tickets_bp.route("/", methods=["POST"])
@require_auth
def create_ticket():
    data = request.get_json(silent=True) or {}

    if not data.get("title"):
        return jsonify({"error": "title is required"}), 400

    ticket_id = _generate_ticket_id()

    ticket = Ticket(
        ticket_id=ticket_id,
        title=data["title"],
        description=data.get("description", ""),
        severity=data.get("severity", "medium"),
        category=data.get("category"),
        asset_id_ref=data.get("asset_id"),
        assigned_to=data.get("assigned_to"),
        created_by=request.current_user.id,
        due_date=datetime.fromisoformat(data["due_date"]) if data.get("due_date") else None,
    )

    if data.get("attachments"):
        ticket.attachments = data["attachments"]

    db.session.add(ticket)
    db.session.commit()

    AuditLog.log("ticket_created", user_id=request.current_user.id,
                  resource_type="ticket", resource_id=ticket.id)

    return jsonify(ticket.to_dict()), 201


@tickets_bp.route("/<int:ticket_pk>", methods=["PUT"])
@require_auth
def update_ticket(ticket_pk):
    ticket = Ticket.query.get_or_404(ticket_pk)
    data = request.get_json(silent=True) or {}

    updatable = ["title", "description", "severity", "status", "category",
                 "assigned_to", "due_date", "resolution_notes"]

    changes = {}
    for key in updatable:
        if key in data:
            old_val = getattr(ticket, key)
            if key == "due_date" and data[key]:
                setattr(ticket, key, datetime.fromisoformat(data[key]))
            else:
                setattr(ticket, key, data[key])
            changes[key] = {"old": str(old_val), "new": str(data[key])}

    if data.get("status") == "resolved":
        ticket.resolved_at = datetime.utcnow()

    db.session.commit()

    AuditLog.log("ticket_updated", user_id=request.current_user.id,
                  resource_type="ticket", resource_id=ticket.id,
                  details={"changes": changes})

    return jsonify(ticket.to_dict())


@tickets_bp.route("/<int:ticket_pk>", methods=["DELETE"])
@require_role("admin")
def delete_ticket(ticket_pk):
    ticket = Ticket.query.get_or_404(ticket_pk)
    db.session.delete(ticket)
    db.session.commit()
    AuditLog.log("ticket_deleted", user_id=request.current_user.id,
                  resource_type="ticket", resource_id=ticket_pk)
    return jsonify({"message": "deleted"})


@tickets_bp.route("/<int:ticket_pk>/comments", methods=["GET"])
@require_auth
def list_comments(ticket_pk):
    ticket = Ticket.query.get_or_404(ticket_pk)
    comments = ticket.comments.all()
    return jsonify([c.to_dict() for c in comments])


@tickets_bp.route("/<int:ticket_pk>/comments", methods=["POST"])
@require_auth
def add_comment(ticket_pk):
    Ticket.query.get_or_404(ticket_pk)
    data = request.get_json(silent=True) or {}

    if not data.get("content"):
        return jsonify({"error": "content required"}), 400

    comment = TicketComment(
        ticket_id=ticket_pk,
        author_id=request.current_user.id,
        content=data["content"],
        is_internal=data.get("is_internal", False),
    )
    db.session.add(comment)
    db.session.commit()

    return jsonify(comment.to_dict()), 201


@tickets_bp.route("/bulk-update", methods=["POST"])
@require_role("admin", "editor")
def bulk_update():
    data = request.get_json(silent=True) or {}
    ticket_ids = data.get("ticket_ids", [])
    updates = data.get("updates", {})

    if not ticket_ids or not updates:
        return jsonify({"error": "ticket_ids and updates required"}), 400

    id_list = ",".join(str(int(i)) for i in ticket_ids)
    set_clauses = []
    for key, value in updates.items():
        set_clauses.append("%s = '%s'" % (key, value))

    if set_clauses:
        sql = "UPDATE tickets SET %s WHERE id IN (%s)" % (", ".join(set_clauses), id_list)
        db.session.execute(db.text(sql))
        db.session.commit()

    AuditLog.log("bulk_update", user_id=request.current_user.id,
                  resource_type="ticket", details={"count": len(ticket_ids)})

    return jsonify({"updated": len(ticket_ids)})


@tickets_bp.route("/search", methods=["POST"])
@require_auth
def search_tickets():
    data = request.get_json(silent=True) or {}
    filters = data.get("filters", {})

    query = Ticket.query

    for field, conditions in filters.items():
        if not hasattr(Ticket, field):
            continue
        col = getattr(Ticket, field)
        if isinstance(conditions, dict):
            if "eq" in conditions:
                query = query.filter(col == conditions["eq"])
            if "contains" in conditions:
                query = query.filter(col.ilike("%%%s%%" % conditions["contains"]))
            if "gt" in conditions:
                query = query.filter(col > conditions["gt"])
            if "lt" in conditions:
                query = query.filter(col < conditions["lt"])
        else:
            query = query.filter(col == conditions)

    results = query.limit(100).all()
    return jsonify([t.to_dict() for t in results])


def _generate_ticket_id():
    last = Ticket.query.order_by(Ticket.id.desc()).first()
    num = (last.id + 1) if last else 1
    return "TKT-%05d" % num
