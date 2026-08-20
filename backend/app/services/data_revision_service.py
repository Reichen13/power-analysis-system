"""Controlled corrections that retain immutable before/after evidence."""

import json
from datetime import datetime

from app import db
from app.models import DataRevision, IncomeRecord, Meter, PowerRecord


class DataRevisionService:
    POWER_FIELDS = {
        "consumption", "amount", "peak_consumption", "valley_consumption",
        "previous_reading", "current_reading", "meter_multiplier",
        "billing_period_start", "billing_period_end",
        "quality_status", "quality_notes",
    }
    POWER_NUMERIC_FIELDS = {
        "consumption", "amount", "peak_consumption", "valley_consumption",
        "previous_reading", "current_reading", "meter_multiplier",
    }
    INCOME_FIELDS = {
        "record_date", "income_type", "meter_id",
        "receivable_amount", "received_amount", "recovery_status", "received_date",
        "consumption", "unit_price", "customer_name", "external_reference", "description",
    }
    INCOME_NUMERIC_FIELDS = {
        "receivable_amount", "received_amount", "consumption", "unit_price",
    }
    QUALITY_STATUSES = {"valid", "manual_review", "invalid", "legacy_unverified"}
    RECOVERY_STATUSES = {"未收", "部分回款", "已收", "无需收款"}

    @staticmethod
    def _date(value, field_name):
        if value in (None, ""):
            return None
        try:
            return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{field_name} 应为 YYYY-MM-DD") from exc

    @staticmethod
    def _number(value, field_name):
        if value in (None, ""):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{field_name} 必须为数字") from exc
        if number < 0:
            raise ValueError(f"{field_name} 不能为负数")
        return number

    @staticmethod
    def _actor_and_reason(actor, reason):
        actor = str(actor or "").strip()
        reason = str(reason or "").strip()
        if len(actor) < 2:
            raise ValueError("更正人不能为空")
        if len(reason) < 4:
            raise ValueError("更正原因至少填写4个字符")
        return actor[:100], reason[:500]

    @staticmethod
    def _snapshot(record, fields):
        result = {
            "id": record.id,
            "revision_no": record.revision_no or 0,
        }
        for field in sorted(fields):
            value = getattr(record, field)
            if hasattr(value, "isoformat"):
                value = value.isoformat()
            result[field] = value
        return result

    @classmethod
    def _save_revision(
        cls,
        resource_type,
        record,
        fields,
        before,
        actor,
        reason,
        evidence_reference=None,
    ):
        next_revision = (record.revision_no or 0) + 1
        record.revision_no = next_revision
        after = cls._snapshot(record, fields)
        after["revision_no"] = next_revision
        if evidence_reference:
            after["_revision_meta"] = {
                "evidence_reference": evidence_reference,
            }
        revision = DataRevision(
            resource_type=resource_type,
            resource_id=record.id,
            revision_no=next_revision,
            reason=reason,
            actor=actor,
            before_json=json.dumps(before, ensure_ascii=False, sort_keys=True),
            after_json=json.dumps(after, ensure_ascii=False, sort_keys=True),
        )
        db.session.add(revision)
        db.session.commit()
        return revision

    @classmethod
    def correct_power_record(
        cls, record_id, changes, actor, reason, evidence_reference=None
    ):
        record = db.session.get(PowerRecord, record_id)
        if not record:
            return {"success": False, "message": "月度用电记录不存在"}, 404
        if not isinstance(changes, dict) or not changes:
            return {"success": False, "message": "未提供需要更正的字段"}, 400
        unknown = set(changes) - cls.POWER_FIELDS
        if unknown:
            return {
                "success": False,
                "message": "包含不可更正字段: " + ", ".join(sorted(unknown)),
            }, 400

        try:
            actor, reason = cls._actor_and_reason(actor, reason)
            evidence_reference = str(evidence_reference or "").strip()
            if len(evidence_reference) < 4:
                raise ValueError("供电事实更正必须填写至少4个字符的账单或现场证据编号")
            evidence_reference = evidence_reference[:500]
            before = cls._snapshot(record, cls.POWER_FIELDS)
            for field, value in changes.items():
                if field in cls.POWER_NUMERIC_FIELDS:
                    value = cls._number(value, field)
                elif field in {"billing_period_start", "billing_period_end"}:
                    value = cls._date(value, field)
                elif field == "quality_status":
                    value = str(value or "").strip()
                    if value not in cls.QUALITY_STATUSES:
                        raise ValueError("quality_status 取值无效")
                elif field == "quality_notes":
                    value = str(value or "").strip() or None
                setattr(record, field, value)

            if record.consumption is None or record.amount is None:
                raise ValueError("用电量和电费金额不能为空")
            if record.meter_multiplier is not None and record.meter_multiplier <= 0:
                raise ValueError("计量倍率必须大于0")
            if bool(record.billing_period_start) != bool(record.billing_period_end):
                raise ValueError("计费开始和结束日期必须同时填写或同时留空")
            if (
                record.billing_period_start
                and record.billing_period_end
                and record.billing_period_end < record.billing_period_start
            ):
                raise ValueError("计费结束日期不能早于开始日期")
            if (
                record.previous_reading is not None
                and record.current_reading is not None
                and record.current_reading < record.previous_reading
            ):
                raise ValueError("本期示数不能小于上期示数；换表请先保留分段证据")
            if (
                record.quality_status == "valid"
                and record.consumption > 0
                and record.amount == 0
            ):
                raise ValueError("有电量但电费为0时不能标记为有效，请核对账单金额")
            after_without_version = cls._snapshot(record, cls.POWER_FIELDS)
            if all(before.get(key) == after_without_version.get(key) for key in cls.POWER_FIELDS):
                raise ValueError("更正值与原记录一致")
            revision = cls._save_revision(
                "power_record",
                record,
                cls.POWER_FIELDS,
                before,
                actor,
                reason,
                evidence_reference=evidence_reference,
            )
            return {
                "success": True,
                "message": "用电记录已更正并保留前后值",
                "data": record.to_dict(),
                "revision": revision.to_dict(),
            }, 200
        except (TypeError, ValueError) as exc:
            db.session.rollback()
            return {"success": False, "message": str(exc)}, 400
        except Exception:
            db.session.rollback()
            raise

    @classmethod
    def correct_income_record(cls, record_id, changes, actor, reason):
        record = db.session.get(IncomeRecord, record_id)
        if not record:
            return {"success": False, "message": "代收代付记录不存在"}, 404
        if not isinstance(changes, dict) or not changes:
            return {"success": False, "message": "未提供需要更正的字段"}, 400
        unknown = set(changes) - cls.INCOME_FIELDS
        if unknown:
            return {
                "success": False,
                "message": "包含不可更正字段: " + ", ".join(sorted(unknown)),
            }, 400

        try:
            actor, reason = cls._actor_and_reason(actor, reason)
            before = cls._snapshot(record, cls.INCOME_FIELDS)
            for field, value in changes.items():
                if field in cls.INCOME_NUMERIC_FIELDS:
                    value = cls._number(value, field)
                elif field == "record_date":
                    value = cls._date(value, field)
                    value = value.replace(day=1) if value else None
                elif field == "received_date":
                    value = cls._date(value, field)
                elif field == "meter_id":
                    if value in (None, ""):
                        value = None
                    else:
                        try:
                            value = int(value)
                        except (TypeError, ValueError) as exc:
                            raise ValueError("meter_id 无效") from exc
                        meter = db.session.get(Meter, value)
                        if not meter or meter.community_id != record.community_id:
                            raise ValueError("关联电表不存在或不属于该小区")
                elif field == "recovery_status":
                    value = str(value or "").strip()
                    if value not in cls.RECOVERY_STATUSES:
                        raise ValueError("回款状态取值无效")
                else:
                    value = str(value or "").strip() or None
                setattr(record, field, value)

            receivable = record.receivable_amount if record.receivable_amount is not None else record.amount
            received = record.received_amount if record.received_amount is not None else record.amount
            if receivable is None or received is None:
                raise ValueError("应收和实收不能为空")
            if not record.record_date or not record.income_type:
                raise ValueError("记录月份和代收类型不能为空")
            record.amount = received
            if receivable == 0 and received == 0:
                record.recovery_status = "无需收款"
            elif received <= 0:
                record.recovery_status = "未收"
            elif received < receivable:
                record.recovery_status = "部分回款"
            else:
                record.recovery_status = "已收"
            after_without_version = cls._snapshot(record, cls.INCOME_FIELDS)
            if all(before.get(key) == after_without_version.get(key) for key in cls.INCOME_FIELDS):
                raise ValueError("更正值与原记录一致")
            revision = cls._save_revision(
                "income_record", record, cls.INCOME_FIELDS, before, actor, reason
            )
            return {
                "success": True,
                "message": "代收代付记录已更正并保留前后值",
                "data": record.to_dict(),
                "revision": revision.to_dict(),
            }, 200
        except (TypeError, ValueError) as exc:
            db.session.rollback()
            return {"success": False, "message": str(exc)}, 400
        except Exception:
            db.session.rollback()
            raise

    @staticmethod
    def list_revisions(resource_type, resource_id):
        if resource_type not in {"power_record", "income_record"}:
            return {"success": False, "message": "不支持的资源类型"}, 400
        revisions = DataRevision.query.filter_by(
            resource_type=resource_type,
            resource_id=resource_id,
        ).order_by(DataRevision.revision_no.desc()).all()
        return {
            "success": True,
            "data": [item.to_dict() for item in revisions],
        }, 200
