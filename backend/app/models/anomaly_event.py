"""Versioned anomaly candidates and their field-work audit trail."""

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


class AnomalyEvent(db.Model):
    __tablename__ = "anomaly_events"

    id = db.Column(db.Integer, primary_key=True)
    event_key = db.Column(db.String(64), nullable=False, unique=True, index=True)
    meter_id = db.Column(db.Integer, db.ForeignKey("meters.id"), nullable=False, index=True)
    power_record_id = db.Column(
        db.Integer, db.ForeignKey("power_records.id"), nullable=False, index=True
    )
    record_month = db.Column(db.Date, nullable=False, index=True)
    anomaly_type = db.Column(db.String(50), nullable=False, index=True)
    severity = db.Column(db.String(20), nullable=False, default="normal", index=True)
    status = db.Column(db.String(30), nullable=False, default="candidate", index=True)

    eligibility_status = db.Column(db.String(30), nullable=False, default="eligible", index=True)
    eligibility_reasons_json = db.Column(db.Text)
    rule_version = db.Column(db.String(50), nullable=False, index=True)
    evidence_json = db.Column(db.Text, nullable=False)
    baseline_json = db.Column(db.Text)
    hypotheses_json = db.Column(db.Text)
    suggested_checks_json = db.Column(db.Text)

    assigned_to = db.Column(db.String(100), index=True)
    due_date = db.Column(db.Date, index=True)
    inspection_notes = db.Column(db.Text)
    action_taken = db.Column(db.Text)
    evidence_reference = db.Column(db.Text)
    verification_result = db.Column(db.Text)
    verified_month = db.Column(db.Date)
    verification_method = db.Column(db.String(200))
    verified_reduction_kwh = db.Column(db.Float)
    verified_reduction_amount = db.Column(db.Float)

    confirmed_cause_category = db.Column(db.String(50))
    confirmed_cause_detail = db.Column(db.String(100))
    confirmed_by = db.Column(db.String(100))
    confirmed_at = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )
    closed_at = db.Column(db.DateTime)

    meter = db.relationship("Meter")
    power_record = db.relationship("PowerRecord")
    history = db.relationship(
        "AnomalyEventHistory",
        backref="event",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        db.Index("idx_anomaly_event_month_status", "record_month", "status"),
        db.Index("idx_anomaly_event_meter_month", "meter_id", "record_month"),
    )

    def to_dict(self, include_history=False):
        evidence = _loads(self.evidence_json, {})
        source_type = evidence.get("source_type") or "physical_meter"
        logical_line = evidence.get("logical_line")
        source_display_name = (
            evidence.get("supply_group_name")
            if source_type == "supply_group"
            else (self.meter.meter_no if self.meter else None)
        )
        data = {
            "id": self.id,
            "event_key": self.event_key,
            "meter_id": self.meter_id,
            "meter_no": self.meter.meter_no if self.meter else None,
            "meter_type": self.meter.meter_type if self.meter else None,
            "location": self.meter.location if self.meter else None,
            "meter_role": self.meter.meter_role if self.meter else None,
            "parent_meter_id": self.meter.parent_meter_id if self.meter else None,
            "parent_meter_no": self.meter.parent_meter.meter_no if self.meter and self.meter.parent_meter else None,
            "circuit_name": self.meter.circuit_name if self.meter else None,
            "equipment_name": self.meter.equipment_name if self.meter else None,
            "community_id": self.meter.community_id if self.meter else None,
            "community_name": self.meter.community.name if self.meter else None,
            "source_type": source_type,
            "source_display_name": source_display_name,
            "supply_group_id": evidence.get("supply_group_id"),
            "supply_group_code": evidence.get("supply_group_code"),
            "supply_group_name": evidence.get("supply_group_name"),
            "logical_line": logical_line,
            "power_record_id": self.power_record_id,
            "record_month": self.record_month.isoformat(),
            "anomaly_type": self.anomaly_type,
            "severity": self.severity,
            "status": self.status,
            "eligibility_status": self.eligibility_status,
            "eligibility_reasons": _loads(self.eligibility_reasons_json, []),
            "rule_version": self.rule_version,
            "evidence": evidence,
            "baseline": _loads(self.baseline_json, {}),
            "hypotheses": _loads(self.hypotheses_json, []),
            "suggested_checks": _loads(self.suggested_checks_json, []),
            "fact": {
                "consumption": self.power_record.consumption,
                "amount": self.power_record.amount,
                "quality_status": self.power_record.quality_status,
                "quality_notes": self.power_record.quality_notes,
                "previous_reading": self.power_record.previous_reading,
                "current_reading": self.power_record.current_reading,
                "meter_multiplier": self.power_record.meter_multiplier,
                "billing_period_start": (
                    self.power_record.billing_period_start.isoformat()
                    if self.power_record.billing_period_start else None
                ),
                "billing_period_end": (
                    self.power_record.billing_period_end.isoformat()
                    if self.power_record.billing_period_end else None
                ),
                "source_batch_id": self.power_record.import_batch,
                "source_row_id": self.power_record.source_row_id,
                "revision_no": self.power_record.revision_no or 0,
            } if self.power_record else None,
            "assigned_to": self.assigned_to,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "inspection_notes": self.inspection_notes,
            "action_taken": self.action_taken,
            "evidence_reference": self.evidence_reference,
            "verification_result": self.verification_result,
            "verified_month": self.verified_month.isoformat() if self.verified_month else None,
            "verification_method": self.verification_method,
            "verified_reduction_kwh": self.verified_reduction_kwh,
            "verified_reduction_amount": self.verified_reduction_amount,
            "confirmed_cause_category": self.confirmed_cause_category,
            "confirmed_cause_detail": self.confirmed_cause_detail,
            "confirmed_by": self.confirmed_by,
            "confirmed_at": self.confirmed_at.isoformat() if self.confirmed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
        }
        if include_history:
            data["history"] = [
                item.to_dict()
                for item in self.history.order_by(AnomalyEventHistory.created_at).all()
            ]
        return data


class AnomalyEventHistory(db.Model):
    __tablename__ = "anomaly_event_history"

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(
        db.Integer,
        db.ForeignKey("anomaly_events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status = db.Column(db.String(30))
    to_status = db.Column(db.String(30), nullable=False)
    actor = db.Column(db.String(100), nullable=False, default="system")
    note = db.Column(db.Text)
    payload_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "event_id": self.event_id,
            "from_status": self.from_status,
            "to_status": self.to_status,
            "actor": self.actor,
            "note": self.note,
            "payload": _loads(self.payload_json, {}),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
