"""Immutable before/after snapshots for controlled business-data corrections."""

import json
from datetime import datetime

from app import db


def _loads(value):
    if not value:
        return {}
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return {}


class DataRevision(db.Model):
    __tablename__ = "data_revisions"

    id = db.Column(db.Integer, primary_key=True)
    resource_type = db.Column(db.String(40), nullable=False, index=True)
    resource_id = db.Column(db.Integer, nullable=False, index=True)
    revision_no = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    actor = db.Column(db.String(100), nullable=False)
    before_json = db.Column(db.Text, nullable=False)
    after_json = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)

    __table_args__ = (
        db.UniqueConstraint(
            "resource_type", "resource_id", "revision_no",
            name="uix_data_revision_resource_version",
        ),
        db.Index(
            "idx_data_revision_resource",
            "resource_type", "resource_id", "created_at",
        ),
    )

    def to_dict(self):
        after = _loads(self.after_json)
        revision_meta = after.pop("_revision_meta", {}) if isinstance(after, dict) else {}
        return {
            "id": self.id,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "revision_no": self.revision_no,
            "reason": self.reason,
            "actor": self.actor,
            "before": _loads(self.before_json),
            "after": after,
            "evidence_reference": revision_meta.get("evidence_reference"),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
