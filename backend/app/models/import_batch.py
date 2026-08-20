"""Auditable import batches and immutable source rows."""

import json
from datetime import datetime

from app import db


def _loads(value, fallback):
    if not value:
        return fallback
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


class ImportBatch(db.Model):
    """One uploaded file and its server-reviewed import lifecycle."""

    __tablename__ = "import_batches"

    id = db.Column(db.String(36), primary_key=True)
    import_type = db.Column(db.String(30), nullable=False, default="power", index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    file_sha256 = db.Column(db.String(64), nullable=False, index=True)
    status = db.Column(db.String(30), nullable=False, default="uploaded", index=True)
    requested_community = db.Column(db.String(200))
    mapping_json = db.Column(db.Text)
    error_message = db.Column(db.Text)

    total_rows = db.Column(db.Integer, nullable=False, default=0)
    valid_rows = db.Column(db.Integer, nullable=False, default=0)
    invalid_rows = db.Column(db.Integer, nullable=False, default=0)
    imported_rows = db.Column(db.Integer, nullable=False, default=0)
    conflict_rows = db.Column(db.Integer, nullable=False, default=0)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)
    confirmed_at = db.Column(db.DateTime)
    expires_at = db.Column(db.DateTime, index=True)

    rows = db.relationship(
        "ImportRow",
        backref="batch",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_rows=False):
        data = {
            "id": self.id,
            "import_type": self.import_type,
            "original_filename": self.original_filename,
            "file_sha256": self.file_sha256,
            "status": self.status,
            "requested_community": self.requested_community,
            "mapping": _loads(self.mapping_json, {}),
            "error_message": self.error_message,
            "total_rows": self.total_rows,
            "valid_rows": self.valid_rows,
            "invalid_rows": self.invalid_rows,
            "imported_rows": self.imported_rows,
            "conflict_rows": self.conflict_rows,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "confirmed_at": self.confirmed_at.isoformat() if self.confirmed_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
        }
        if include_rows:
            data["rows"] = [row.to_dict() for row in self.rows.order_by(ImportRow.row_number).all()]
        return data


class ImportRow(db.Model):
    """Immutable uploaded row plus its normalized review result."""

    __tablename__ = "import_rows"

    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(
        db.String(36),
        db.ForeignKey("import_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_number = db.Column(db.Integer, nullable=False)
    sheet_name = db.Column(db.String(120), nullable=False, default="")
    status = db.Column(db.String(30), nullable=False, default="valid", index=True)
    raw_json = db.Column(db.Text, nullable=False)
    normalized_json = db.Column(db.Text, nullable=False)
    errors_json = db.Column(db.Text)
    target_type = db.Column(db.String(30))
    target_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    __table_args__ = (
        db.UniqueConstraint(
            "batch_id", "sheet_name", "row_number", name="uix_import_batch_sheet_row"
        ),
        db.Index("idx_import_row_batch_status", "batch_id", "status"),
    )

    def normalized(self):
        return _loads(self.normalized_json, {})

    def to_dict(self):
        return {
            "id": self.id,
            "batch_id": self.batch_id,
            "row_number": self.row_number,
            "sheet_name": self.sheet_name,
            "status": self.status,
            "raw": _loads(self.raw_json, {}),
            "normalized": self.normalized(),
            "errors": _loads(self.errors_json, []),
            "target_type": self.target_type,
            "target_id": self.target_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
