"""Customer sub-meter, receivable and multi-payment recovery ledger."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import func

from app import db
from app.models import (
    CustomerMeter,
    CustomerMeterReading,
    CustomerReceivable,
    Meter,
    PowerRecord,
    ReceivablePayment,
    RecoveryCustomer,
)
from app.services.access_control_service import AccessControlService
from app.services.field_knowledge_service import FieldKnowledgeService


class RecoveryLedgerService:
    @staticmethod
    def _month(value):
        return FieldKnowledgeService._date(value, "月份").replace(day=1)

    @staticmethod
    def _number(value, label, minimum=None, allow_none=False):
        if value in (None, "") and allow_none:
            return None
        try:
            number = float(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{label}必须是数字") from error
        if minimum is not None and number < minimum:
            raise ValueError(f"{label}不能小于{minimum}")
        return number

    @staticmethod
    def _money_cents(value, label, minimum_cents=None, allow_none=False):
        if value in (None, "") and allow_none:
            return None
        try:
            amount = Decimal(str(value)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if not amount.is_finite():
                raise InvalidOperation
        except (InvalidOperation, TypeError, ValueError) as error:
            raise ValueError(f"{label}必须是有效金额") from error
        cents = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
        if minimum_cents is not None and cents < minimum_cents:
            raise ValueError(f"{label}不能小于{minimum_cents / 100:.2f}")
        return cents

    @staticmethod
    def _customer(customer_id):
        try:
            customer_id = int(customer_id)
        except (TypeError, ValueError) as error:
            raise ValueError("用户ID无效") from error
        customer = db.session.get(RecoveryCustomer, customer_id)
        if not customer:
            raise ValueError("代收代付用户不存在")
        if not AccessControlService.can_access_community(customer.community_id):
            raise PermissionError("无权访问该用户")
        return customer

    @classmethod
    def _customer_meter(cls, meter_id):
        try:
            meter_id = int(meter_id)
        except (TypeError, ValueError) as error:
            raise ValueError("内部电表ID无效") from error
        meter = db.session.get(CustomerMeter, meter_id)
        if not meter:
            raise ValueError("用户内部电表不存在")
        cls._customer(meter.customer_id)
        return meter

    @classmethod
    def _receivable(cls, receivable_id):
        try:
            receivable_id = int(receivable_id)
        except (TypeError, ValueError) as error:
            raise ValueError("应收ID无效") from error
        receivable = db.session.get(CustomerReceivable, receivable_id)
        if not receivable:
            raise ValueError("应收记录不存在")
        cls._customer(receivable.customer_id)
        return receivable

    @classmethod
    def _payment(cls, payment_id):
        try:
            payment_id = int(payment_id)
        except (TypeError, ValueError) as error:
            raise ValueError("回款ID无效") from error
        payment = db.session.get(ReceivablePayment, payment_id)
        if not payment:
            raise ValueError("回款记录不存在")
        cls._receivable(payment.receivable_id)
        return payment

    @classmethod
    def list_customers(cls, community_id=None):
        community_id = FieldKnowledgeService.resolve_community_id(community_id)
        customers = RecoveryCustomer.query.filter_by(
            community_id=community_id
        ).order_by(RecoveryCustomer.customer_code).all()
        return {
            "community_id": community_id,
            "customers": [item.to_dict(include_details=True) for item in customers],
        }

    @classmethod
    def create_customer(cls, payload):
        community_id = FieldKnowledgeService.resolve_community_id(
            payload.get("community_id")
        )
        try:
            settlement_meter_id = int(payload.get("settlement_meter_id"))
        except (TypeError, ValueError) as error:
            raise ValueError("必须选择供电结算表") from error
        meter = db.session.get(Meter, settlement_meter_id)
        if not meter or meter.community_id != community_id:
            raise ValueError("供电结算表不存在或不属于该小区")
        code = str(payload.get("customer_code") or "").strip()
        name = str(payload.get("customer_name") or "").strip()
        if not code or not name:
            raise ValueError("用户编码和用户名称不能为空")
        if RecoveryCustomer.query.filter_by(
            community_id=community_id, customer_code=code
        ).first():
            raise ValueError("该小区已存在相同用户编码")
        customer = RecoveryCustomer(
            community_id=community_id,
            settlement_meter_id=meter.id,
            customer_code=code,
            customer_name=name,
            customer_type=str(payload.get("customer_type") or "其他").strip() or "其他",
            billing_notes=str(payload.get("billing_notes") or "").strip() or None,
            is_active=bool(payload.get("is_active", True)),
            source_batch_id=payload.get("source_batch_id") or None,
            source_row_id=payload.get("source_row_id") or None,
        )
        db.session.add(customer)
        db.session.commit()
        return customer

    @classmethod
    def add_customer_meter(cls, customer_id, payload):
        customer = cls._customer(customer_id)
        meter_no = str(payload.get("meter_no") or "").strip()
        if not meter_no:
            raise ValueError("内部电表编号不能为空")
        duplicate = CustomerMeter.query.join(RecoveryCustomer).filter(
            RecoveryCustomer.community_id == customer.community_id,
            CustomerMeter.meter_no == meter_no,
        ).first()
        if duplicate:
            raise ValueError("该小区已有相同内部电表编号")
        multiplier = cls._number(payload.get("multiplier", 1), "倍率", minimum=0.000001)
        meter = CustomerMeter(
            customer_id=customer.id,
            meter_no=meter_no,
            location=str(payload.get("location") or "").strip() or None,
            multiplier=multiplier,
            is_active=bool(payload.get("is_active", True)),
            source_batch_id=payload.get("source_batch_id") or None,
            source_row_id=payload.get("source_row_id") or None,
        )
        db.session.add(meter)
        db.session.commit()
        return meter

    @classmethod
    def add_reading(cls, payload):
        meter = cls._customer_meter(payload.get("customer_meter_id"))
        month = cls._month(payload.get("record_month"))
        if CustomerMeterReading.query.filter_by(
            customer_meter_id=meter.id, record_month=month
        ).first():
            raise ValueError("该内部电表本月已存在抄表记录")
        multiplier = cls._number(
            payload.get("multiplier", meter.multiplier), "倍率", minimum=0.000001
        )
        previous = cls._number(
            payload.get("previous_reading"), "上期示数", allow_none=True
        )
        current = cls._number(
            payload.get("current_reading"), "本期示数", allow_none=True
        )
        supplied_consumption = cls._number(
            payload.get("consumption"), "用电量", minimum=0, allow_none=True
        )
        quality_status = "valid"
        quality_notes = []
        calculated = None
        if previous is not None and current is not None:
            if current < previous:
                raise ValueError("本期示数不能小于上期示数；如发生换表请先在备注中分段登记")
            calculated = (current - previous) * multiplier
        if supplied_consumption is None and calculated is None:
            raise ValueError("需填写用电量，或同时填写上期/本期示数")
        consumption = calculated if supplied_consumption is None else supplied_consumption
        if calculated is not None and supplied_consumption is not None:
            tolerance = max(0.01, abs(calculated) * 0.005)
            if abs(calculated - supplied_consumption) > tolerance:
                quality_status = "manual_review"
                quality_notes.append(
                    f"示数计算电量 {calculated:.2f} 与填报电量 {supplied_consumption:.2f} 不一致"
                )
        if previous is None or current is None:
            quality_status = "manual_review"
            quality_notes.append("缺少完整起止示数，使用人工填报电量")
        user_notes = str(payload.get("notes") or "").strip()
        if user_notes:
            quality_notes.append(user_notes)
        reading_date = (
            FieldKnowledgeService._date(payload.get("reading_date"), "抄表日期")
            if payload.get("reading_date") else None
        )
        reading = CustomerMeterReading(
            customer_meter_id=meter.id,
            record_month=month,
            reading_date=reading_date,
            previous_reading=previous,
            current_reading=current,
            multiplier=multiplier,
            consumption=consumption,
            quality_status=quality_status,
            notes="；".join(quality_notes) or None,
            actor=AccessControlService.actor_name(payload),
            source_batch_id=payload.get("source_batch_id") or None,
            source_row_id=payload.get("source_row_id") or None,
        )
        db.session.add(reading)
        db.session.commit()
        return reading

    @classmethod
    def add_receivable(cls, payload):
        customer = cls._customer(payload.get("customer_id"))
        month = cls._month(payload.get("record_month"))
        if CustomerReceivable.query.filter_by(
            customer_id=customer.id, record_month=month
        ).first():
            raise ValueError("该用户本月已存在应收记录")
        consumption = cls._number(
            payload.get("consumption"), "计费用电量", minimum=0, allow_none=True
        )
        if consumption is None:
            consumption = float(
                db.session.query(func.coalesce(func.sum(CustomerMeterReading.consumption), 0))
                .join(CustomerMeter)
                .filter(
                    CustomerMeter.customer_id == customer.id,
                    CustomerMeterReading.record_month == month,
                )
                .scalar()
                or 0
            )
        unit_price = cls._number(
            payload.get("unit_price"), "计费单价", minimum=0, allow_none=True
        )
        amount_cents = cls._money_cents(
            payload.get("amount"), "应收金额", minimum_cents=0, allow_none=True
        )
        if amount_cents is None:
            if unit_price is None:
                raise ValueError("未填写应收金额时必须填写计费单价")
            amount_cents = cls._money_cents(
                Decimal(str(consumption)) * Decimal(str(unit_price)),
                "应收金额",
                minimum_cents=0,
            )
        due_date = (
            FieldKnowledgeService._date(payload.get("due_date"), "到期日")
            if payload.get("due_date") else None
        )
        receivable = CustomerReceivable(
            customer_id=customer.id,
            record_month=month,
            consumption=consumption,
            unit_price=unit_price,
            amount=amount_cents / 100,
            amount_cents=amount_cents,
            due_date=due_date,
            reference=str(payload.get("reference") or "").strip() or None,
            notes=str(payload.get("notes") or "").strip() or None,
            created_by=AccessControlService.actor_name(payload),
            source_batch_id=payload.get("source_batch_id") or None,
            source_row_id=payload.get("source_row_id") or None,
        )
        db.session.add(receivable)
        db.session.commit()
        return receivable

    @classmethod
    def add_payment(cls, receivable_id, payload):
        receivable = cls._receivable(receivable_id)
        amount_cents = cls._money_cents(
            payload.get("amount"), "回款金额", minimum_cents=1
        )
        if receivable.received_amount_cents + amount_cents > receivable.receivable_amount_cents:
            raise ValueError("累计回款不能超过该笔应收金额")
        reference = str(payload.get("reference") or "").strip() or None
        if reference:
            duplicate = ReceivablePayment.query.join(CustomerReceivable).join(
                RecoveryCustomer
            ).filter(
                RecoveryCustomer.community_id == receivable.customer.community_id,
                ReceivablePayment.reference == reference,
                ReceivablePayment.reversed_at.is_(None),
            ).first()
            if duplicate:
                raise ValueError("该小区已存在相同的有效回款流水/单据号")
        payment = ReceivablePayment(
            receivable_id=receivable.id,
            payment_date=FieldKnowledgeService._date(
                payload.get("payment_date") or date.today(), "回款日期"
            ),
            amount=amount_cents / 100,
            amount_cents=amount_cents,
            reference=reference,
            payment_method=str(payload.get("payment_method") or "").strip() or None,
            notes=str(payload.get("notes") or "").strip() or None,
            recorded_by=AccessControlService.actor_name(payload),
            source_batch_id=payload.get("source_batch_id") or None,
            source_row_id=payload.get("source_row_id") or None,
        )
        db.session.add(payment)
        db.session.commit()
        return payment

    @classmethod
    def reverse_payment(cls, payment_id, payload):
        payment = cls._payment(payment_id)
        if payment.is_reversed:
            raise ValueError("该回款已经冲销，不能重复操作")
        reason = str(payload.get("reason") or "").strip()
        if not reason:
            raise ValueError("冲销原因不能为空")
        payment.reversed_at = datetime.now()
        payment.reversed_by = AccessControlService.actor_name(payload)
        payment.reversal_reason = reason
        payment.reversal_reference = (
            str(payload.get("reference") or "").strip() or None
        )
        db.session.commit()
        return payment

    @classmethod
    def overview(cls, community_id=None, record_month=None):
        community_id = FieldKnowledgeService.resolve_community_id(community_id)
        customers = RecoveryCustomer.query.filter_by(
            community_id=community_id, is_active=True
        ).order_by(RecoveryCustomer.customer_code).all()
        customer_ids = [item.id for item in customers]
        settlement_meter_ids = sorted({item.settlement_meter_id for item in customers})

        if record_month:
            month = cls._month(record_month)
        else:
            candidates = [
                item.record_date.replace(day=1)
                for item in PowerRecord.query.filter(
                    PowerRecord.meter_id.in_(settlement_meter_ids)
                ).all()
            ] if settlement_meter_ids else []
            candidates.extend(
                item.record_month
                for item in CustomerReceivable.query.filter(
                    CustomerReceivable.customer_id.in_(customer_ids)
                ).all()
            )
            candidates.extend(
                item.record_month
                for item in CustomerMeterReading.query.join(CustomerMeter).filter(
                    CustomerMeter.customer_id.in_(customer_ids)
                ).all()
            )
            month = max(candidates) if candidates else date.today().replace(day=1)

        supply_facts = PowerRecord.query.filter(
            PowerRecord.meter_id.in_(settlement_meter_ids),
            PowerRecord.record_date == month,
        ).all() if settlement_meter_ids else []
        supply_by_meter = {item.meter_id: item for item in supply_facts}
        readings = CustomerMeterReading.query.join(CustomerMeter).filter(
            CustomerMeter.customer_id.in_(customer_ids),
            CustomerMeterReading.record_month == month,
        ).all() if customer_ids else []
        readings_by_customer = {}
        for reading in readings:
            readings_by_customer.setdefault(reading.meter.customer_id, []).append(reading)
        receivables = CustomerReceivable.query.filter(
            CustomerReceivable.customer_id.in_(customer_ids),
            CustomerReceivable.record_month == month,
        ).all() if customer_ids else []
        receivable_by_customer = {item.customer_id: item for item in receivables}

        group_rows = []
        for settlement_meter_id in settlement_meter_ids:
            group_customers = [
                item for item in customers
                if item.settlement_meter_id == settlement_meter_id
            ]
            supply = supply_by_meter.get(settlement_meter_id)
            supply_kwh = float(supply.consumption or 0) if supply else 0
            supply_cost = float(supply.amount or 0) if supply else 0
            customer_rows = []
            internal_total = 0
            receivable_total = 0
            received_total = 0
            for customer in group_customers:
                customer_readings = readings_by_customer.get(customer.id, [])
                internal_kwh = sum(float(item.consumption or 0) for item in customer_readings)
                internal_total += internal_kwh
                receivable = receivable_by_customer.get(customer.id)
                receivable_amount = receivable.receivable_amount if receivable else 0
                received_amount = receivable.received_amount if receivable else 0
                receivable_total += receivable_amount
                received_total += received_amount
                expected_meter_ids = {item.id for item in customer.internal_meters if item.is_active}
                actual_meter_ids = {item.customer_meter_id for item in customer_readings}
                customer_rows.append({
                    **customer.to_dict(include_details=True),
                    "internal_consumption_kwh": round(internal_kwh, 2),
                    "readings": [item.to_dict() for item in customer_readings],
                    "missing_internal_meter_ids": sorted(expected_meter_ids - actual_meter_ids),
                    "receivable": receivable.to_dict(True) if receivable else None,
                })
            gap = supply_kwh - internal_total
            outstanding = max(receivable_total - received_total, 0)
            settlement_meter = db.session.get(Meter, settlement_meter_id)
            group_rows.append({
                "settlement_meter_id": settlement_meter_id,
                "settlement_meter_no": settlement_meter.meter_no if settlement_meter else None,
                "supply_power_record_id": supply.id if supply else None,
                "supply_consumption_kwh": round(supply_kwh, 2),
                "supply_cost": round(supply_cost, 2),
                "supply_quality_status": (
                    supply.quality_status or "legacy_unverified"
                ) if supply else "missing",
                "internal_consumption_kwh": round(internal_total, 2),
                "unexplained_gap_kwh": round(gap, 2),
                "unexplained_gap_pct": round(gap / supply_kwh * 100, 2) if supply_kwh else None,
                "receivable_amount": round(receivable_total, 2),
                "received_amount": round(received_total, 2),
                "outstanding_amount": round(outstanding, 2),
                "property_net_burden": round(supply_cost - received_total, 2),
                "customers": customer_rows,
            })

        calendar_payments = (
            ReceivablePayment.query
            .join(CustomerReceivable)
            .join(RecoveryCustomer)
            .filter(
                RecoveryCustomer.community_id == community_id,
                ReceivablePayment.payment_date >= month,
                ReceivablePayment.payment_date < cls._next_month(month),
                ReceivablePayment.reversed_at.is_(None),
            )
            .all()
        )
        cash_received = sum(item.payment_amount for item in calendar_payments)
        totals = {
            "supply_consumption_kwh": round(sum(item["supply_consumption_kwh"] for item in group_rows), 2),
            "internal_consumption_kwh": round(sum(item["internal_consumption_kwh"] for item in group_rows), 2),
            "unexplained_gap_kwh": round(sum(item["unexplained_gap_kwh"] for item in group_rows), 2),
            "supply_cost": round(sum(item["supply_cost"] for item in group_rows), 2),
            "receivable_amount": round(sum(item["receivable_amount"] for item in group_rows), 2),
            "received_amount": round(sum(item["received_amount"] for item in group_rows), 2),
            "outstanding_amount": round(sum(item["outstanding_amount"] for item in group_rows), 2),
            "property_net_burden": round(sum(item["property_net_burden"] for item in group_rows), 2),
            "cash_received_in_calendar_month": round(cash_received, 2),
        }
        totals["cashflow_net_burden"] = round(totals["supply_cost"] - cash_received, 2)
        return {
            "community_id": community_id,
            "record_month": month.isoformat(),
            "totals": totals,
            "settlement_meters": group_rows,
            "definitions": {
                "unexplained_gap": "供电结算总表电量 - 该表对应全部用户内部表电量；差额仅表示待解释，不直接等同漏电或偷电",
                "received_amount": "累计分配到所选月份应收的实际回款，可由多笔回款组成",
                "outstanding_amount": "所选月份应收 - 已分配实际回款",
                "property_net_burden": "所选月份供电成本 - 已分配到该月应收的实际回款",
                "cashflow_net_burden": "所选月份供电成本 - 日历月内实际到账（可能对应其他账期）",
            },
            "boundary": "电量差额和未回款用于排查与催收，不构成偷接、漏电或浪费的直接结论",
        }

    @staticmethod
    def _next_month(month):
        if month.month == 12:
            return month.replace(year=month.year + 1, month=1)
        return month.replace(month=month.month + 1)
