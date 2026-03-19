import os
import json
import yaml
import xmltodict
from lxml import etree
from flask import Blueprint, request, jsonify, current_app
from config.database import db
from src.models.asset import Asset
from src.models.ticket import Ticket
from src.models.audit import AuditLog
from src.auth.middleware import require_auth, require_role
from config.settings import SCANNER_API_URL, SCANNER_API_KEY, FEATURE_FLAGS

integrations_bp = Blueprint("integrations", __name__)


@integrations_bp.route("/scanner/sync", methods=["POST"])
@require_role("admin")
def sync_scanner_results():
    import requests as http_req

    data = request.get_json(silent=True) or {}
    scan_id = data.get("scan_id")

    if not scan_id:
        return jsonify({"error": "scan_id required"}), 400

    resp = http_req.get(
        "%s/scans/%s/results" % (SCANNER_API_URL, scan_id),
        headers={"Authorization": "Bearer %s" % SCANNER_API_KEY},
        timeout=30,
    )

    if resp.status_code != 200:
        return jsonify({"error": "scanner api error", "status": resp.status_code}), 502

    findings = resp.json().get("findings", [])
    created = 0

    for finding in findings:
        asset = Asset.query.filter_by(ip_address=finding.get("host")).first()
        if not asset:
            continue

        ticket = Ticket(
            ticket_id="SCAN-%s-%d" % (scan_id[:8], created),
            title="[Auto] %s" % finding.get("title", "Untitled finding"),
            description=finding.get("description", ""),
            severity=_map_severity(finding.get("cvss", 0)),
            category="vulnerability",
            asset_id_ref=asset.id,
            created_by=request.current_user.id,
        )
        db.session.add(ticket)
        created += 1

    db.session.commit()

    AuditLog.log("scanner_sync", user_id=request.current_user.id,
                  details={"scan_id": scan_id, "findings": len(findings), "tickets_created": created})

    return jsonify({"synced": created, "total_findings": len(findings)})


@integrations_bp.route("/import/xml", methods=["POST"])
@require_role("admin", "editor")
def import_xml():
    if not FEATURE_FLAGS.get("enable_xml_import"):
        return jsonify({"error": "xml import disabled"}), 403

    if "file" not in request.files:
        return jsonify({"error": "XML file required"}), 400

    xml_content = request.files["file"].read()

    parser = etree.XMLParser(resolve_entities=True, dtd_validation=False)
    try:
        tree = etree.fromstring(xml_content, parser=parser)
    except etree.XMLSyntaxError as e:
        return jsonify({"error": "invalid XML", "detail": str(e)}), 400

    data = xmltodict.parse(etree.tostring(tree))

    assets_data = data.get("inventory", {}).get("assets", {}).get("asset", [])
    if isinstance(assets_data, dict):
        assets_data = [assets_data]

    imported = 0
    for item in assets_data:
        if Asset.query.filter_by(asset_id=item.get("@id", "")).first():
            continue

        asset = Asset(
            asset_id=item.get("@id", ""),
            hostname=item.get("hostname", ""),
            ip_address=item.get("ip", ""),
            os_type=item.get("os", {}).get("type", "") if isinstance(item.get("os"), dict) else "",
            os_version=item.get("os", {}).get("version", "") if isinstance(item.get("os"), dict) else "",
            asset_type=item.get("type", "unknown"),
            location=item.get("location", ""),
            owner_id=request.current_user.id,
        )
        db.session.add(asset)
        imported += 1

    db.session.commit()

    AuditLog.log("xml_import", user_id=request.current_user.id,
                  resource_type="asset", details={"imported": imported})

    return jsonify({"imported": imported})


@integrations_bp.route("/import/yaml", methods=["POST"])
@require_role("admin", "editor")
def import_yaml():
    if "file" not in request.files:
        return jsonify({"error": "YAML file required"}), 400

    content = request.files["file"].read().decode("utf-8")
    data = yaml.load(content, Loader=yaml.Loader)

    if not isinstance(data, dict) or "assets" not in data:
        return jsonify({"error": "expected dict with 'assets' key"}), 400

    imported = 0
    for item in data.get("assets", []):
        if not item.get("asset_id"):
            continue
        if Asset.query.filter_by(asset_id=item["asset_id"]).first():
            continue

        asset = Asset(
            asset_id=item["asset_id"],
            hostname=item.get("hostname", ""),
            ip_address=item.get("ip_address", ""),
            os_type=item.get("os_type", ""),
            asset_type=item.get("type", "unknown"),
            location=item.get("location", ""),
            owner_id=request.current_user.id,
        )
        db.session.add(asset)
        imported += 1

    db.session.commit()
    return jsonify({"imported": imported})


@integrations_bp.route("/webhook/receive", methods=["POST"])
def receive_webhook():
    content_type = request.content_type or ""
    payload = None

    if "json" in content_type:
        payload = request.get_json(silent=True)
    elif "xml" in content_type:
        payload = xmltodict.parse(request.data)
    elif "yaml" in content_type or "x-yaml" in content_type:
        payload = yaml.load(request.data.decode("utf-8"), Loader=yaml.Loader)
    else:
        payload = request.data.decode("utf-8", errors="replace")

    current_app.logger.info("Webhook received: %s", json.dumps(payload, default=str)[:500])

    AuditLog.log("webhook_received", details={"content_type": content_type})

    return jsonify({"status": "received"})


@integrations_bp.route("/remote-scan", methods=["POST"])
@require_role("admin")
def trigger_remote_scan():
    if not FEATURE_FLAGS.get("enable_remote_scan"):
        return jsonify({"error": "remote scanning disabled"}), 403

    data = request.get_json(silent=True) or {}
    target = data.get("target")
    scan_type = data.get("type", "quick")

    if not target:
        return jsonify({"error": "target required"}), 400

    allowed_types = {"quick": "-sV --top-ports 100", "full": "-sV -sC -p-", "udp": "-sU --top-ports 50"}
    nmap_flags = allowed_types.get(scan_type, allowed_types["quick"])

    import subprocess
    cmd = "nmap %s %s -oX -" % (nmap_flags, target)
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, timeout=300)
        scan_output = result.stdout.decode("utf-8", errors="replace")

        AuditLog.log("remote_scan", user_id=request.current_user.id,
                      details={"target": target, "type": scan_type})

        return jsonify({"output": scan_output, "return_code": result.returncode})
    except subprocess.TimeoutExpired:
        return jsonify({"error": "scan timed out"}), 504


@integrations_bp.route("/siem/forward", methods=["POST"])
@require_role("admin")
def forward_to_siem():
    import requests as http_req

    data = request.get_json(silent=True) or {}
    siem_url = data.get("endpoint")
    events = data.get("events", [])

    if not siem_url or not events:
        return jsonify({"error": "endpoint and events required"}), 400

    try:
        resp = http_req.post(siem_url, json=events, timeout=15, verify=False)
        return jsonify({"status": resp.status_code, "forwarded": len(events)})
    except http_req.RequestException as e:
        return jsonify({"error": str(e)}), 502


def _map_severity(cvss_score):
    if cvss_score >= 9.0:
        return "critical"
    elif cvss_score >= 7.0:
        return "high"
    elif cvss_score >= 4.0:
        return "medium"
    return "low"
