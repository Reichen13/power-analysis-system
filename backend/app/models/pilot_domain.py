"""Single-community pilot domain for field knowledge and recovery ledgers."""

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from app import db


def _money_cents(value):
    """Convert legacy numeric values to integer cents with financial rounding."""
    if value is None:
        return 0
    return int(
        (Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100)
        .to_integral_value(rounding=ROUND_HALF_UP)
    )


class LogicalLine(db.Model):
    __tablename__ = "logical_lines"

    id = db.Column(db.Integer, primary_key=True)
    community_id = db.Column(
        db.Integer, db.ForeignKey("communities.id"), nullable=False, index=True
    )
    code = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    standalone_meter_id = db.Column(
        db.Integer, db.ForeignKey("meters.id"), unique=True, index=True
    )
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    community = db.relationship("Community", backref="logical_lines")
    standalone_meter = db.relationship("Meter", foreign_keys=[standalone_meter_id])
    equipment = db.relationship(
        "LineEquipment", back_populates="line", cascade="all, delete-orphan"
    )
    supply_group = db.relationship(
        "SupplyGroup", back_populates="line", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        db.UniqueConstraint("community_id", "code", name="uix_line_community_code"),
        db.Index("idx_line_community_active", "community_id", "is_active"),
    )

    @property
    def source_type(self):
        if self.supply_group:
            return "supply_group"
        if self.standalone_meter_id:
            return "standalone_meter"
        return "unassigned"

    def to_dict(self, include_details=True):
        data = {
            "id": self.id,
            "community_id": self.community_id,
            "community_name": self.community.name if self.community else None,
            "code": self.code,
            "name": self.name,
            "source_type": self.source_type,
            "standalone_meter_id": self.standalone_meter_id,
            "standalone_meter_no": (
                self.standalone_meter.meter_no if self.standalone_meter else None
            ),
            "description": self.description,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_details:
            data["supply_group"] = (
                self.supply_group.to_dict(include_line=False)
                if self.supply_group
                else None
            )
            data["equipment"] = [
                item.to_dict(include_changes=True) for item in self.equipment
            ]
        return data


class SupplyGroup(db.Model):
    __tablename__ = "supply_groups"

    id = db.Column(db.Integer, primary_key=True)
    community_id = db.Column(
        db.Integer, db.ForeignKey("communities.id"), nullable=False, index=True
    )
    logical_line_id = db.Column(
        db.Integer, db.ForeignKey("logical_lines.id"), nullable=False, unique=True
    )
    code = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    mutual_exclusion = db.Column(db.Boolean, nullable=False, default=True)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    community = db.relationship("Community", backref="supply_groups")
    line = db.relationship("LogicalLine", back_populates="supply_group")
    members = db.relationship(
        "SupplyGroupMeter",
        back_populates="supply_group",
        cascade="all, delete-orphan",
        order_by="SupplyGroupMeter.supply_role",
    )
    switch_events = db.relationship(
        "SupplySwitchEvent",
        back_populates="supply_group",
        cascade="all, delete-orphan",
        order_by="SupplySwitchEvent.switched_at",
    )

    __table_args__ = (
        db.UniqueConstraint("community_id", "code", name="uix_supply_group_code"),
    )

    def to_dict(self, include_line=True):
        data = {
            "id": self.id,
            "community_id": self.community_id,
            "logical_line_id": self.logical_line_id,
            "code": self.code,
            "name": self.name,
            "mutual_exclusion": self.mutual_exclusion,
            "description": self.description,
            "is_active": self.is_active,
            "members": [item.to_dict() for item in self.members],
            "switch_events": [item.to_dict() for item in self.switch_events],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_line:
            data["line"] = self.line.to_dict(include_details=False) if self.line else None
        return data


class SupplyGroupMeter(db.Model):
    __tablename__ = "supply_group_meters"

    id = db.Column(db.Integer, primary_key=True)
    supply_group_id = db.Column(
        db.Integer,
        db.ForeignKey("supply_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    meter_id = db.Column(
        db.Integer, db.ForeignKey("meters.id"), nullable=False, unique=True, index=True
    )
    supply_role = db.Column(db.String(20), nullable=False, index=True)
    notes = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    supply_group = db.relationship("SupplyGroup", back_populates="members")
    meter = db.relationship("Meter", backref=db.backref("supply_group_membership", uselist=False))

    __table_args__ = (
        db.UniqueConstraint(
            "supply_group_id", "supply_role", name="uix_supply_group_role"
        ),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "supply_group_id": self.supply_group_id,
            "meter_id": self.meter_id,
            "meter_no": self.meter.meter_no if self.meter else None,
            "meter_type": self.meter.meter_type if self.meter else None,
            "supply_role": self.supply_role,
            "notes": self.notes,
        }


class LineEquipment(db.Model):
    __tablename__ = "line_equipment"

    id = db.Column(db.Integer, primary_key=True)
    logical_line_id = db.Column(
        db.Integer,
        db.ForeignKey("logical_lines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = db.Column(db.String(120), nullable=False)
    equipment_type = db.Column(db.String(80), nullable=False, index=True)
    quantity = db.Column(db.Float, nullable=False, default=1)
    unit = db.Column(db.String(20), nullable=False, default="台")
    seasonal_pattern = db.Column(db.String(200))
    operating_mode = db.Column(db.String(200))
    status = db.Column(db.String(30), nullable=False, default="active", index=True)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    line = db.relationship("LogicalLine", back_populates="equipment")
    changes = db.relationship(
        "EquipmentChange",
        back_populates="equipment",
        cascade="all, delete-orphan",
        order_by="EquipmentChange.effective_date",
    )

    def to_dict(self, include_changes=False):
        data = {
            "id": self.id,
            "logical_line_id": self.logical_line_id,
            "name": self.name,
            "equipment_type": self.equipment_type,
            "quantity": self.quantity,
            "unit": self.unit,
            "seasonal_pattern": self.seasonal_pattern,
            "operating_mode": self.operating_mode,
            "status": self.status,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_changes:
            data["changes"] = [item.to_dict() for item in self.changes]
        return data


class EquipmentChange(db.Model):
    __tablename__ = "equipment_changes"

    id = db.Column(db.Integer, primary_key=True)
    equipment_id = db.Column(
        db.Integer,
        db.ForeignKey("line_equipment.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    effective_date = db.Column(db.Date, nullable=False, index=True)
    change_type = db.Column(db.String(50), nullable=False, index=True)
    details = db.Column(db.Text, nullable=False)
    actor = db.Column(db.String(100), nullable=False)
    anomaly_event_id = db.Column(db.Integer, db.ForeignKey("anomaly_events.id"), index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    equipment = db.relationship("LineEquipment", back_populates="changes")

    def to_dict(self):
        return {
            "id": self.id,
            "equipment_id": self.equipment_id,
            "effective_date": self.effective_date.isoformat(),
            "change_type": self.change_type,
            "details": self.details,
            "actor": self.actor,
            "anomaly_event_id": self.anomaly_event_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SupplySwitchEvent(db.Model):
    __tablename__ = "supply_switch_events"

    id = db.Column(db.Integer, primary_key=True)
    supply_group_id = db.Column(
        db.Integer,
        db.ForeignKey("supply_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    switched_at = db.Column(db.DateTime, nullable=False, index=True)
    from_meter_id = db.Column(db.Integer, db.ForeignKey("meters.id"), index=True)
    to_meter_id = db.Column(db.Integer, db.ForeignKey("meters.id"), index=True)
    reason = db.Column(db.String(300), nullable=False)
    evidence_reference = db.Column(db.String(500))
    actor = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    supply_group = db.relationship("SupplyGroup", back_populates="switch_events")
    from_meter = db.relationship("Meter", foreign_keys=[from_meter_id])
    to_meter = db.relationship("Meter", foreign_keys=[to_meter_id])

    def to_dict(self):
        return {
            "id": self.id,
            "supply_group_id": self.supply_group_id,
            "switched_at": self.switched_at.isoformat(),
            "from_meter_id": self.from_meter_id,
            "from_meter_no": self.from_meter.meter_no if self.from_meter else None,
            "to_meter_id": self.to_meter_id,
            "to_meter_no": self.to_meter.meter_no if self.to_meter else None,
            "reason": self.reason,
            "evidence_reference": self.evidence_reference,
            "actor": self.actor,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RecoveryCustomer(db.Model):
    __tablename__ = "recovery_customers"

    id = db.Column(db.Integer, primary_key=True)
    community_id = db.Column(
        db.Integer, db.ForeignKey("communities.id"), nullable=False, index=True
    )
    settlement_meter_id = db.Column(
        db.Integer, db.ForeignKey("meters.id"), nullable=False, index=True
    )
    customer_code = db.Column(db.String(50), nullable=False)
    customer_name = db.Column(db.String(120), nullable=False)
    customer_type = db.Column(db.String(50), nullable=False, default="其他", index=True)
    billing_notes = db.Column(db.Text)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    source_batch_id = db.Column(db.String(36), index=True)
    source_row_id = db.Column(db.Integer, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    community = db.relationship("Community", backref="recovery_customers")
    settlement_meter = db.relationship("Meter", foreign_keys=[settlement_meter_id])
    internal_meters = db.relationship(
        "CustomerMeter", back_populates="customer", cascade="all, delete-orphan"
    )
    receivables = db.relationship(
        "CustomerReceivable", back_populates="customer", cascade="all, delete-orphan"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "community_id", "customer_code", name="uix_recovery_customer_code"
        ),
    )

    def to_dict(self, include_details=False):
        data = {
            "id": self.id,
            "community_id": self.community_id,
            "community_name": self.community.name if self.community else None,
            "settlement_meter_id": self.settlement_meter_id,
            "settlement_meter_no": (
                self.settlement_meter.meter_no if self.settlement_meter else None
            ),
            "customer_code": self.customer_code,
            "customer_name": self.customer_name,
            "customer_type": self.customer_type,
            "billing_notes": self.billing_notes,
            "is_active": self.is_active,
            "source_batch_id": self.source_batch_id,
            "source_row_id": self.source_row_id,
        }
        if include_details:
            data["internal_meters"] = [item.to_dict() for item in self.internal_meters]
        return data


class CustomerMeter(db.Model):
    __tablename__ = "customer_meters"

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("recovery_customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    meter_no = db.Column(db.String(50), nullable=False, index=True)
    location = db.Column(db.String(200))
    multiplier = db.Column(db.Float, nullable=False, default=1)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    source_batch_id = db.Column(db.String(36), index=True)
    source_row_id = db.Column(db.Integer, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    customer = db.relationship("RecoveryCustomer", back_populates="internal_meters")
    readings = db.relationship(
        "CustomerMeterReading", back_populates="meter", cascade="all, delete-orphan"
    )

    __table_args__ = (
        db.UniqueConstraint("customer_id", "meter_no", name="uix_customer_meter_no"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "meter_no": self.meter_no,
            "location": self.location,
            "multiplier": self.multiplier,
            "is_active": self.is_active,
            "source_batch_id": self.source_batch_id,
            "source_row_id": self.source_row_id,
        }


class CustomerMeterReading(db.Model):
    __tablename__ = "customer_meter_readings"

    id = db.Column(db.Integer, primary_key=True)
    customer_meter_id = db.Column(
        db.Integer,
        db.ForeignKey("customer_meters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    record_month = db.Column(db.Date, nullable=False, index=True)
    reading_date = db.Column(db.Date)
    previous_reading = db.Column(db.Float)
    current_reading = db.Column(db.Float)
    multiplier = db.Column(db.Float, nullable=False, default=1)
    consumption = db.Column(db.Float, nullable=False)
    quality_status = db.Column(db.String(30), nullable=False, default="valid", index=True)
    notes = db.Column(db.Text)
    actor = db.Column(db.String(100), nullable=False)
    source_batch_id = db.Column(db.String(36), index=True)
    source_row_id = db.Column(db.Integer, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    meter = db.relationship("CustomerMeter", back_populates="readings")

    __table_args__ = (
        db.UniqueConstraint(
            "customer_meter_id", "record_month", name="uix_customer_meter_month"
        ),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "customer_meter_id": self.customer_meter_id,
            "meter_no": self.meter.meter_no if self.meter else None,
            "customer_id": self.meter.customer_id if self.meter else None,
            "record_month": self.record_month.isoformat(),
            "reading_date": self.reading_date.isoformat() if self.reading_date else None,
            "previous_reading": self.previous_reading,
            "current_reading": self.current_reading,
            "multiplier": self.multiplier,
            "consumption": self.consumption,
            "quality_status": self.quality_status,
            "notes": self.notes,
            "actor": self.actor,
            "source_batch_id": self.source_batch_id,
            "source_row_id": self.source_row_id,
        }


class CustomerReceivable(db.Model):
    __tablename__ = "customer_receivables"

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("recovery_customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    record_month = db.Column(db.Date, nullable=False, index=True)
    consumption = db.Column(db.Float)
    unit_price = db.Column(db.Float)
    amount = db.Column(db.Float, nullable=False)
    amount_cents = db.Column(db.BigInteger, index=True)
    due_date = db.Column(db.Date)
    reference = db.Column(db.String(100), index=True)
    notes = db.Column(db.Text)
    created_by = db.Column(db.String(100), nullable=False)
    source_batch_id = db.Column(db.String(36), index=True)
    source_row_id = db.Column(db.Integer, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    customer = db.relationship("RecoveryCustomer", back_populates="receivables")
    payments = db.relationship(
        "ReceivablePayment",
        back_populates="receivable",
        cascade="all, delete-orphan",
        order_by="ReceivablePayment.payment_date",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "customer_id", "record_month", name="uix_customer_receivable_month"
        ),
    )

    @property
    def receivable_amount_cents(self):
        return (
            int(self.amount_cents)
            if self.amount_cents is not None
            else _money_cents(self.amount)
        )

    @property
    def receivable_amount(self):
        return self.receivable_amount_cents / 100

    @property
    def received_amount_cents(self):
        return sum(
            item.payment_amount_cents
            for item in self.payments
            if not item.is_reversed
        )

    @property
    def received_amount(self):
        return self.received_amount_cents / 100

    @property
    def outstanding_amount(self):
        return max(self.receivable_amount_cents - self.received_amount_cents, 0) / 100

    @property
    def recovery_status(self):
        if self.received_amount <= 0:
            return "未收"
        if self.received_amount_cents < self.receivable_amount_cents:
            return "部分回款"
        return "已收"

    def to_dict(self, include_payments=True):
        data = {
            "id": self.id,
            "customer_id": self.customer_id,
            "customer_code": self.customer.customer_code if self.customer else None,
            "customer_name": self.customer.customer_name if self.customer else None,
            "record_month": self.record_month.isoformat(),
            "consumption": self.consumption,
            "unit_price": self.unit_price,
            "receivable_amount": self.receivable_amount,
            "receivable_amount_cents": self.receivable_amount_cents,
            "received_amount": round(self.received_amount, 2),
            "received_amount_cents": self.received_amount_cents,
            "outstanding_amount": round(self.outstanding_amount, 2),
            "recovery_status": self.recovery_status,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "reference": self.reference,
            "notes": self.notes,
            "created_by": self.created_by,
            "source_batch_id": self.source_batch_id,
            "source_row_id": self.source_row_id,
        }
        if include_payments:
            data["payments"] = [item.to_dict() for item in self.payments]
        return data


class ReceivablePayment(db.Model):
    __tablename__ = "receivable_payments"

    id = db.Column(db.Integer, primary_key=True)
    receivable_id = db.Column(
        db.Integer,
        db.ForeignKey("customer_receivables.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    payment_date = db.Column(db.Date, nullable=False, index=True)
    amount = db.Column(db.Float, nullable=False)
    amount_cents = db.Column(db.BigInteger, index=True)
    reference = db.Column(db.String(100), index=True)
    payment_method = db.Column(db.String(50))
    notes = db.Column(db.Text)
    recorded_by = db.Column(db.String(100), nullable=False)
    reversed_at = db.Column(db.DateTime, index=True)
    reversed_by = db.Column(db.String(100))
    reversal_reason = db.Column(db.Text)
    reversal_reference = db.Column(db.String(100))
    source_batch_id = db.Column(db.String(36), index=True)
    source_row_id = db.Column(db.Integer, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    receivable = db.relationship("CustomerReceivable", back_populates="payments")

    @property
    def payment_amount_cents(self):
        return (
            int(self.amount_cents)
            if self.amount_cents is not None
            else _money_cents(self.amount)
        )

    @property
    def payment_amount(self):
        return self.payment_amount_cents / 100

    @property
    def is_reversed(self):
        return self.reversed_at is not None

    def to_dict(self):
        return {
            "id": self.id,
            "receivable_id": self.receivable_id,
            "payment_date": self.payment_date.isoformat(),
            "amount": self.payment_amount,
            "amount_cents": self.payment_amount_cents,
            "reference": self.reference,
            "payment_method": self.payment_method,
            "notes": self.notes,
            "recorded_by": self.recorded_by,
            "status": "reversed" if self.is_reversed else "active",
            "reversed_at": self.reversed_at.isoformat() if self.reversed_at else None,
            "reversed_by": self.reversed_by,
            "reversal_reason": self.reversal_reason,
            "reversal_reference": self.reversal_reference,
            "source_batch_id": self.source_batch_id,
            "source_row_id": self.source_row_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
