import os
import json
import subprocess
from io import BytesIO
from flask import Blueprint, request, jsonify, send_file, current_app, render_template_string
from config.database import db
from src.models.asset import Asset
from src.models.ticket import Ticket
from src.models.user import User
from src.models.audit import AuditLog
from src.auth.middleware import require_auth, require_role
from config.settings import EXPORT_TEMP_DIR

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/summary", methods=["GET"])
@require_auth
def summary_report():
    total_assets = Asset.query.count()
    active_assets = Asset.query.filter_by(status="active").count()
    total_tickets = Ticket.query.count()
    open_tickets = Ticket.query.filter_by(status="open").count()
    critical_tickets = Ticket.query.filter(
        Ticket.severity == "critical", Ticket.status != "resolved"
    ).count()
    total_users = User.query.filter_by(is_active=True).count()

    return jsonify({
        "assets": {"total": total_assets, "active": active_assets},
        "tickets": {"total": total_tickets, "open": open_tickets, "critical": critical_tickets},
        "users": {"active": total_users},
    })


@reports_bp.route("/tickets/by-severity", methods=["GET"])
@require_auth
def tickets_by_severity():
    results = db.session.query(
        Ticket.severity, db.func.count(Ticket.id)
    ).group_by(Ticket.severity).all()

    return jsonify({sev: count for sev, count in results})


@reports_bp.route("/assets/risk-overview", methods=["GET"])
@require_auth
def risk_overview():
    high_risk = Asset.query.filter(Asset.risk_score >= 7.0).count()
    medium_risk = Asset.query.filter(Asset.risk_score >= 4.0, Asset.risk_score < 7.0).count()
    low_risk = Asset.query.filter(Asset.risk_score < 4.0).count()

    top_risks = Asset.query.filter(
        Asset.risk_score >= 7.0
    ).order_by(Asset.risk_score.desc()).limit(10).all()

    return jsonify({
        "distribution": {"high": high_risk, "medium": medium_risk, "low": low_risk},
        "top_risks": [a.to_dict() for a in top_risks],
    })


@reports_bp.route("/generate", methods=["POST"])
@require_role("admin", "editor")
def generate_report():
    data = request.get_json(silent=True) or {}
    report_type = data.get("type", "summary")
    template = data.get("template", "")
    title = data.get("title", "Security Report")

    if report_type == "custom" and template:
        context = {
            "title": title,
            "generated_by": request.current_user.display_name,
            "total_assets": Asset.query.count(),
            "open_tickets": Ticket.query.filter_by(status="open").count(),
            "critical_count": Ticket.query.filter_by(severity="critical").count(),
        }
        rendered = render_template_string(template, **context)
        return jsonify({"html": rendered})

    if report_type == "summary":
        return summary_report()

    return jsonify({"error": "unknown report type"}), 400


@reports_bp.route("/export/pdf", methods=["POST"])
@require_role("admin", "editor")
def export_pdf():
    data = request.get_json(silent=True) or {}
    html_content = data.get("html", "")
    filename = data.get("filename", "report.pdf")

    os.makedirs(EXPORT_TEMP_DIR, exist_ok=True)

    html_path = os.path.join(EXPORT_TEMP_DIR, "temp_report.html")
    pdf_path = os.path.join(EXPORT_TEMP_DIR, filename)

    with open(html_path, "w") as f:
        f.write(html_content)

    cmd = "wkhtmltopdf %s %s" % (html_path, pdf_path)
    proc = subprocess.run(cmd, shell=True, capture_output=True, timeout=30)

    if proc.returncode != 0:
        return jsonify({"error": "pdf generation failed", "detail": proc.stderr.decode()}), 500

    return send_file(pdf_path, as_attachment=True, download_name=filename)


@reports_bp.route("/fetch-external", methods=["POST"])
@require_role("admin")
def fetch_external_report():
    import requests as http_requests

    data = request.get_json(silent=True) or {}
    url = data.get("url")

    if not url:
        return jsonify({"error": "url required"}), 400

    try:
        resp = http_requests.get(url, timeout=10, verify=False)
        return jsonify({
            "status_code": resp.status_code,
            "content_type": resp.headers.get("Content-Type", ""),
            "body": resp.text[:10000],
        })
    except http_requests.RequestException as e:
        return jsonify({"error": "request failed", "detail": str(e)}), 502


@reports_bp.route("/audit-log", methods=["GET"])
@require_role("admin")
def get_audit_log():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 50, type=int)
    action_filter = request.args.get("action")
    user_filter = request.args.get("user_id", type=int)

    query = AuditLog.query
    if action_filter:
        query = query.filter(AuditLog.action == action_filter)
    if user_filter:
        query = query.filter(AuditLog.user_id == user_filter)

    query = query.order_by(AuditLog.timestamp.desc())
    pagination = query.paginate(page=page, per_page=min(per_page, 200), error_out=False)

    return jsonify({
        "items": [e.to_dict() for e in pagination.items],
        "total": pagination.total,
        "page": pagination.page,
    })
