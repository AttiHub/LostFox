from datetime import datetime
from config.database import db


asset_tags = db.Table(
    "asset_tags_association",
    db.Column("asset_id", db.Integer, db.ForeignKey("assets.id"), primary_key=True),
    db.Column("tag_id", db.Integer, db.ForeignKey("tags.id"), primary_key=True),
)


class AssetTag(db.Model):
    __tablename__ = "tags"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    color = db.Column(db.String(7), default="#6B7280")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "color": self.color}


class Asset(db.Model):
    __tablename__ = "assets"

    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.String(20), unique=True, nullable=False, index=True)
    hostname = db.Column(db.String(255))
    ip_address = db.Column(db.String(45))
    mac_address = db.Column(db.String(17))
    os_type = db.Column(db.String(50))
    os_version = db.Column(db.String(100))
    asset_type = db.Column(db.String(50))
    location = db.Column(db.String(200))
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    status = db.Column(db.String(20), default="active")
    risk_score = db.Column(db.Float, default=0.0)
    last_scan = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    metadata_blob = db.Column(db.LargeBinary)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    owner = db.relationship("User", backref="assets")
    tags = db.relationship("AssetTag", secondary=asset_tags, backref="assets")
    tickets = db.relationship("Ticket", backref="asset", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "asset_id": self.asset_id,
            "hostname": self.hostname,
            "ip_address": self.ip_address,
            "mac_address": self.mac_address,
            "os_type": self.os_type,
            "os_version": self.os_version,
            "asset_type": self.asset_type,
            "location": self.location,
            "owner": self.owner.to_dict() if self.owner else None,
            "status": self.status,
            "risk_score": self.risk_score,
            "last_scan": self.last_scan.isoformat() if self.last_scan else None,
            "tags": [t.to_dict() for t in self.tags],
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
