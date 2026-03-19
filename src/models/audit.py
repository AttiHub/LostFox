from datetime import datetime
from config.database import db


class AuditLog(db.Model):
    __tablename__ = "audit_log"

    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(50), nullable=False)
    resource_type = db.Column(db.String(50))
    resource_id = db.Column(db.String(50))
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(512))
    details = db.Column(db.JSON)
    status = db.Column(db.String(20), default="success")

    user = db.relationship("User", backref="audit_entries")

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "user_id": self.user_id,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "ip_address": self.ip_address,
            "details": self.details,
            "status": self.status,
        }

    @classmethod
    def log(cls, action, user_id=None, resource_type=None, resource_id=None,
            ip_address=None, user_agent=None, details=None, status="success"):
        from flask import request
        entry = cls(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id else None,
            ip_address=ip_address or request.remote_addr,
            user_agent=user_agent or request.headers.get("User-Agent", ""),
            details=details,
            status=status,
        )
        db.session.add(entry)
        db.session.commit()
        return entry
