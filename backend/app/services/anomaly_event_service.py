"""Explainable, fail-closed monthly anomaly candidates and field workflow."""

import hashlib
import json
from datetime import date, datetime
from statistics import median

from dateutil.relativedelta import relativedelta
from sqlalchemy import func

from app import db
from app.models import (
    AnomalyEvent,
    AnomalyEventHistory,
    Meter,
    PowerRecord,
    SupplyGroup,
    SupplyGroupMeter,
)


class AnomalyEventService:
    RULE_VERSION = "monthly-candidate-2026.08-v4"
    MIN_HISTORY_MONTHS = 6
    TRANSITIONS = {
        "candidate": {"assigned", "investigating", "dismissed"},
        "assigned": {"investigating", "dismissed"},
        "investigating": {"remediated", "dismissed"},
        "remediated": {"verified", "investigating"},
        "verified": {"closed", "investigating"},
        "dismissed": {"closed", "investigating"},
        "closed": set(),
    }

    TYPE_LABELS = {
        "data_quality": "数据质量待核实",
        "sudden_increase": "环比突增候选",
        "persistent_high": "持续高耗候选",
        "seasonal_deviation": "同季节偏离候选",
        "peer_deviation": "同类电表偏离候选",
        "billing_rate_change": "结算单价变化候选",
        "energy_balance_gap": "上下级电表电量差候选",
        "supply_switch_context": "主备切换记录待补充",
    }

    @staticmethod
    def _dumps(value):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)

    @staticmethod
    def _month(value):
        if isinstance(value, date):
            return value.replace(day=1)
        parsed = datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
        return parsed.replace(day=1)

    @staticmethod
    def _month_key(value):
        return value.year, value.month

    @staticmethod
    def _season(month):
        if month in {12, 1, 2}:
            return "winter"
        if month in {3, 4, 5}:
            return "spring"
        if month in {6, 7, 8}:
            return "summer"
        return "autumn"

    @staticmethod
    def _severity(ratio, absolute_delta):
        if ratio >= 2.0 and absolute_delta >= 500:
            return "urgent"
        if ratio >= 1.5 or absolute_delta >= 1000:
            return "high"
        return "normal"

    @classmethod
    def _event_key(cls, meter_id, record_id, record_month, anomaly_type, revision_no=0):
        raw = (
            f"{meter_id}|{record_id}|{record_month.isoformat()}|{anomaly_type}|"
            f"revision:{revision_no}|{cls.RULE_VERSION}"
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @classmethod
    def _group_event_key(cls, group_id, record_month, anomaly_type, member_records):
        revision_signature = ",".join(
            f"{item['record_id']}:{item['revision_no']}"
            for item in sorted(member_records, key=lambda row: row["meter_id"])
        )
        raw = (
            f"supply_group:{group_id}|{record_month.isoformat()}|{anomaly_type}|"
            f"records:{revision_signature}|{cls.RULE_VERSION}"
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @classmethod
    def _hypotheses(cls, anomaly_type, meter_type):
        if anomaly_type == "supply_switch_context":
            return [
                {"label": "月内发生过主备切换但切换记录尚未补录", "status": "待运行/检修记录核实"},
                {"label": "两块物理表的抄表日或计费边界不同", "status": "待供电账单核实"},
                {"label": "供电组合或物理表绑定关系需要修正", "status": "待线路台账核实"},
            ]
        hypotheses = [
            {"label": "抄表、倍率或账单口径变化", "status": "待现场/账单核实"},
            {"label": "设备运行时长或使用强度变化", "status": "待运行记录核实"},
            {"label": "设备效率下降、故障或控制策略失效", "status": "待设备检查核实"},
            {"label": "新增或临时支路未登记", "status": "待配电线路核实"},
        ]
        if anomaly_type == "seasonal_deviation":
            hypotheses.insert(0, {"label": "季节或天气导致的正常负荷变化", "status": "待天气和同季历史核实"})
        if anomaly_type == "energy_balance_gap":
            hypotheses = [
                {"label": "上下级电表的倍率、抄表日或计费边界不一致", "status": "待账单和表计核实"},
                {"label": "存在未登记、临时或绕过下级计量的支路", "status": "待配电线路核实"},
                {"label": "线路损耗、表计故障或数据缺口", "status": "待测量和数据核实"},
                {"label": "设备运行变化导致边界内未分项电量增加", "status": "待运行台账核实"},
            ]
        if meter_type == "充电桩":
            hypotheses.append({"label": "充电订单量或运营时段变化", "status": "待运营台账核实"})
        return hypotheses

    @staticmethod
    def _suggested_checks(meter_type, anomaly_type=None):
        checks = [
            "核对供电账单、抄表日期、示数和倍率",
            "比对当月设备运行时段、维保和临时施工记录",
            "现场核对配电箱回路标识与登记台账是否一致",
            "在具备资质和停送电安全措施下测量分支负荷",
            "记录照片、仪表读数、检查人和检查时间作为证据",
        ]
        if meter_type == "公共照明":
            checks.insert(1, "核对时控、光控和亮灯时长是否与季节设置一致")
        elif meter_type == "电梯":
            checks.insert(1, "核对电梯运行次数、待机功耗和维保异常记录")
        elif meter_type == "水泵":
            checks.insert(1, "核对液位控制、漏水、频繁启停和泵效率")
        elif meter_type == "空调":
            checks.insert(1, "核对天气、设定温度、运行时长和滤网/冷媒状态")
        if anomaly_type == "energy_balance_gap":
            checks.insert(0, "逐项核对上级表与全部下级表的计量范围、倍率和抄表期间")
            checks.insert(1, "按单线图巡查未登记支路、临时接电和旁路；发现情况先留证，不直接定性")
        if anomaly_type == "supply_switch_context" or meter_type == "供电组合":
            checks.insert(0, "核对主备切换记录、检修工单和两块物理表的计费期间")
            checks.insert(1, "月内两表都有电量时先确认是否中途切换，不能据此推断两路同时运行")
        return checks

    @classmethod
    def _candidate(
        cls,
        record,
        meter,
        anomaly_type,
        severity,
        evidence,
        baseline,
        eligibility_status="eligible",
        eligibility_reasons=None,
    ):
        return {
            "event_key": cls._event_key(
                meter.id,
                record.id,
                record.record_date.replace(day=1),
                anomaly_type,
                record.revision_no or 0,
            ),
            "meter_id": meter.id,
            "power_record_id": record.id,
            "record_month": record.record_date.replace(day=1),
            "anomaly_type": anomaly_type,
            "severity": severity,
            "eligibility_status": eligibility_status,
            "eligibility_reasons": eligibility_reasons or [],
            "evidence": evidence,
            "baseline": baseline,
            "hypotheses": cls._hypotheses(anomaly_type, meter.meter_type),
            "suggested_checks": cls._suggested_checks(meter.meter_type, anomaly_type),
        }

    @classmethod
    def _record_quality_reasons(cls, record, grouped_member=False):
        quality_status = record.quality_status or "legacy_unverified"
        reasons = []
        if quality_status != "valid":
            reasons.append(f"quality_status={quality_status}")

        consumption = float(record.consumption or 0)
        amount = float(record.amount or 0)
        if consumption == 0 and not grouped_member:
            reasons.append("zero_consumption_requires_confirmation")
        if consumption > 0 and amount == 0:
            reasons.append("zero_amount_with_consumption")
        if consumption == 0 and amount > 0:
            reasons.append("amount_without_consumption")

        start = record.billing_period_start
        end = record.billing_period_end
        if bool(start) != bool(end):
            reasons.append("billing_period_incomplete")
        elif start and end and end < start:
            reasons.append("billing_period_end_before_start")

        if (
            record.previous_reading is not None
            and record.current_reading is not None
            and record.meter_multiplier is not None
        ):
            if record.current_reading < record.previous_reading:
                reasons.append("meter_reading_decreased")
            else:
                expected = (
                    float(record.current_reading) - float(record.previous_reading)
                ) * float(record.meter_multiplier)
                tolerance = max(1.0, abs(expected) * 0.02)
                if abs(expected - consumption) > tolerance:
                    reasons.append("reading_multiplier_consumption_mismatch")
        return list(dict.fromkeys(reasons))

    @classmethod
    def _group_candidate(
        cls,
        group,
        snapshot,
        anomaly_type,
        severity,
        evidence,
        baseline,
        eligibility_status="eligible",
        eligibility_reasons=None,
    ):
        anchor = snapshot["anchor_record"]
        hypotheses = cls._hypotheses(anomaly_type, "供电组合")
        if anomaly_type != "supply_switch_context":
            hypotheses.insert(0, {
                "label": "主备切换、计费边界或两表电量分布变化",
                "status": "待切换记录和账单核实",
            })
        return {
            "event_key": cls._group_event_key(
                group.id,
                snapshot["record_month"],
                anomaly_type,
                snapshot["member_records"],
            ),
            "meter_id": anchor.meter_id,
            "power_record_id": anchor.id,
            "record_month": snapshot["record_month"],
            "anomaly_type": anomaly_type,
            "severity": severity,
            "eligibility_status": eligibility_status,
            "eligibility_reasons": eligibility_reasons or [],
            "evidence": evidence,
            "baseline": baseline,
            "hypotheses": hypotheses,
            "suggested_checks": cls._suggested_checks("供电组合", anomaly_type),
        }

    @classmethod
    def _group_snapshot(cls, group, record_month, record_lookup):
        member_records = []
        missing_members = []
        quality_reasons = []
        anchor_record = None
        for membership in group.members:
            record = record_lookup.get((membership.meter_id, cls._month_key(record_month)))
            if not record:
                missing_members.append({
                    "meter_id": membership.meter_id,
                    "meter_no": membership.meter.meter_no if membership.meter else None,
                    "supply_role": membership.supply_role,
                })
                continue
            if anchor_record is None or membership.supply_role == "primary":
                anchor_record = record
            member_reasons = cls._record_quality_reasons(record, grouped_member=True)
            quality_reasons.extend(
                f"{membership.supply_role}:{reason}" for reason in member_reasons
            )
            member_records.append({
                "meter_id": membership.meter_id,
                "meter_no": membership.meter.meter_no if membership.meter else None,
                "supply_role": membership.supply_role,
                "record_id": record.id,
                "consumption_kwh": float(record.consumption or 0),
                "electricity_cost": float(record.amount or 0),
                "quality_status": record.quality_status or "legacy_unverified",
                "quality_notes": record.quality_notes,
                "billing_period_start": (
                    record.billing_period_start.isoformat()
                    if record.billing_period_start else None
                ),
                "billing_period_end": (
                    record.billing_period_end.isoformat()
                    if record.billing_period_end else None
                ),
                "source_batch_id": record.import_batch,
                "source_row_id": record.source_row_id,
                "revision_no": record.revision_no or 0,
            })

        if missing_members:
            quality_reasons.extend(
                f"missing_member_record:{item['meter_no'] or item['meter_id']}"
                for item in missing_members
            )
        total_consumption = sum(item["consumption_kwh"] for item in member_records)
        total_cost = sum(item["electricity_cost"] for item in member_records)
        if member_records and total_consumption == 0:
            quality_reasons.append("supply_group_total_zero")

        positive_members = [
            item for item in member_records if item["consumption_kwh"] > 0
        ]
        switch_events = [
            item.to_dict() for item in group.switch_events
            if cls._month_key(item.switched_at.date()) == cls._month_key(record_month)
        ]
        dual_positive = len(positive_members) > 1
        if dual_positive and switch_events:
            switch_status = "recorded_switch_context"
        elif dual_positive:
            switch_status = "dual_positive_without_recorded_switch"
        else:
            switch_status = "single_member_active"
        interpretation = (
            "月内两块物理表都有电量，可能源于中途切换；"
            "不能据此推断同时运行，也不能直接定性为浪费、漏电或偷接。"
            if dual_positive else
            "本月只有一块成员表有电量，符合瞬时互斥假设；仍应以现场记录为准。"
        )
        equipment = [
            {
                "id": item.id,
                "name": item.name,
                "equipment_type": item.equipment_type,
                "quantity": item.quantity,
                "unit": item.unit,
                "seasonal_pattern": item.seasonal_pattern,
                "operating_mode": item.operating_mode,
                "status": item.status,
            }
            for item in (group.line.equipment if group.line else [])
        ]
        return {
            "record_month": record_month,
            "anchor_record": anchor_record,
            "member_records": member_records,
            "missing_members": missing_members,
            "quality_reasons": list(dict.fromkeys(quality_reasons)),
            "consumption_kwh": total_consumption,
            "electricity_cost": total_cost,
            "effective_rate": (
                total_cost / total_consumption if total_consumption > 0 else None
            ),
            "logical_line": {
                "id": group.line.id,
                "code": group.line.code,
                "name": group.line.name,
            } if group.line else None,
            "equipment": equipment,
            "switch_events": switch_events,
            "switch_context": {
                "mutual_exclusion_assumption": bool(group.mutual_exclusion),
                "positive_member_count": len(positive_members),
                "dual_positive": dual_positive,
                "recorded_switch_count": len(switch_events),
                "status": switch_status,
                "interpretation": interpretation,
            },
        }

    @classmethod
    def _detect_for_group(cls, group, snapshots, scan_month):
        target = next(
            (item for item in snapshots if cls._month_key(item["record_month"]) == cls._month_key(scan_month)),
            None,
        )
        if not target or not target["anchor_record"]:
            return [], "missing_target_facts"

        base_evidence = {
            "source_type": "supply_group",
            "supply_group_id": group.id,
            "supply_group_code": group.code,
            "supply_group_name": group.name,
            "current_consumption_kwh": round(target["consumption_kwh"], 2),
            "current_cost": round(target["electricity_cost"], 2),
            "current_effective_rate": (
                round(target["effective_rate"], 4)
                if target["effective_rate"] is not None else None
            ),
            "logical_line": target["logical_line"],
            "equipment": target["equipment"],
            "member_records": target["member_records"],
            "missing_members": target["missing_members"],
            "switch_events": target["switch_events"],
            "switch_context": target["switch_context"],
            "rule_version": cls.RULE_VERSION,
        }
        if target["quality_reasons"]:
            return [cls._group_candidate(
                group,
                target,
                "data_quality",
                "high",
                base_evidence,
                {},
                eligibility_status="ineligible",
                eligibility_reasons=target["quality_reasons"],
            )], "data_quality"

        candidates = []
        if target["switch_context"]["status"] == "dual_positive_without_recorded_switch":
            candidates.append(cls._group_candidate(
                group,
                target,
                "supply_switch_context",
                "normal",
                base_evidence,
                {},
                eligibility_status="context_review",
                eligibility_reasons=["dual_positive_without_recorded_switch"],
            ))

        valid_prior = [
            item for item in snapshots
            if item["record_month"] < scan_month and not item["quality_reasons"]
        ]
        if len(valid_prior) < cls.MIN_HISTORY_MONTHS:
            return candidates, "insufficient_history"

        baseline_snapshots = valid_prior[-6:]
        baseline_values = [item["consumption_kwh"] for item in baseline_snapshots]
        baseline_median = median(baseline_values)
        previous_month = scan_month - relativedelta(months=1)
        previous = next(
            (
                item for item in reversed(valid_prior)
                if cls._month_key(item["record_month"]) == cls._month_key(previous_month)
            ),
            None,
        )
        common_baseline = {
            "method": "supply_group_previous_6_valid_months_median",
            "months": [item["record_month"].strftime("%Y-%m") for item in baseline_snapshots],
            "median_kwh": round(float(baseline_median), 2),
            "history_count": len(valid_prior),
        }
        if previous and previous["consumption_kwh"] > 0:
            ratio = target["consumption_kwh"] / previous["consumption_kwh"]
            change_pct = (ratio - 1) * 100
            delta = target["consumption_kwh"] - previous["consumption_kwh"]
            if change_pct > 30 and delta > max(50, baseline_median * 0.1):
                candidates.append(cls._group_candidate(
                    group,
                    target,
                    "sudden_increase",
                    cls._severity(ratio, delta),
                    {
                        **base_evidence,
                        "previous_month": previous["record_month"].strftime("%Y-%m"),
                        "previous_consumption_kwh": round(previous["consumption_kwh"], 2),
                        "month_over_month_change_pct": round(change_pct, 2),
                        "absolute_change_kwh": round(delta, 2),
                    },
                    common_baseline,
                ))

        if len(valid_prior) >= 5:
            recent_three = valid_prior[-2:] + [target]
            reference = valid_prior[:-2][-6:]
            if len(reference) >= 3:
                reference_median = median(item["consumption_kwh"] for item in reference)
                if reference_median > 0 and all(
                    item["consumption_kwh"] > reference_median * 1.2
                    for item in recent_three
                ):
                    ratio = target["consumption_kwh"] / reference_median
                    candidates.append(cls._group_candidate(
                        group,
                        target,
                        "persistent_high",
                        cls._severity(ratio, target["consumption_kwh"] - reference_median),
                        {
                            **base_evidence,
                            "recent_months": [item["record_month"].strftime("%Y-%m") for item in recent_three],
                            "recent_consumption_kwh": [round(item["consumption_kwh"], 2) for item in recent_three],
                        },
                        {
                            "method": "supply_group_median_before_recent_3_months",
                            "median_kwh": round(float(reference_median), 2),
                            "comparison_months": [item["record_month"].strftime("%Y-%m") for item in reference],
                        },
                    ))

        season = cls._season(scan_month.month)
        seasonal = [
            item for item in valid_prior
            if cls._season(item["record_month"].month) == season
        ]
        if len(seasonal) >= 3:
            seasonal_median = median(item["consumption_kwh"] for item in seasonal)
            if seasonal_median > 0 and target["consumption_kwh"] > seasonal_median * 1.35:
                ratio = target["consumption_kwh"] / seasonal_median
                candidates.append(cls._group_candidate(
                    group,
                    target,
                    "seasonal_deviation",
                    cls._severity(ratio, target["consumption_kwh"] - seasonal_median),
                    {**base_evidence, "season": season, "deviation_pct": round((ratio - 1) * 100, 2)},
                    {
                        "method": "supply_group_same_season_prior_valid_median",
                        "median_kwh": round(float(seasonal_median), 2),
                        "sample_count": len(seasonal),
                        "months": [item["record_month"].strftime("%Y-%m") for item in seasonal],
                    },
                ))

        historical_rates = [
            item["effective_rate"] for item in baseline_snapshots
            if item["effective_rate"] is not None
        ]
        if target["effective_rate"] is not None and historical_rates:
            baseline_rate = median(historical_rates)
            current_rate = target["effective_rate"]
            if baseline_rate > 0 and abs(current_rate / baseline_rate - 1) > 0.3:
                candidates.append(cls._group_candidate(
                    group,
                    target,
                    "billing_rate_change",
                    "normal",
                    {
                        **base_evidence,
                        "baseline_effective_rate": round(baseline_rate, 4),
                        "rate_change_pct": round((current_rate / baseline_rate - 1) * 100, 2),
                    },
                    {"method": "supply_group_previous_6_valid_months_effective_rate_median"},
                ))

        analytical_candidates = [
            item for item in candidates
            if item["anomaly_type"] != "supply_switch_context"
        ]
        return candidates, "evaluated_candidate" if analytical_candidates else "evaluated_normal"

    @classmethod
    def _detect_energy_balance(cls, meter, record, target_by_meter):
        """Compare a supply-boundary meter with all active direct child meters."""
        child_meters = meter.child_meters.filter_by(is_active=True).all()
        if not child_meters and (meter.meter_role or 'standalone') != 'boundary':
            return [], "not_applicable"
        if not child_meters:
            return [], "no_active_children"
        if (record.quality_status or "legacy_unverified") != "valid":
            return [], "parent_quality"

        child_records = [target_by_meter.get(child.id) for child in child_meters]
        if any(item is None for item in child_records):
            return [], "missing_child_records"
        if any((item.quality_status or "legacy_unverified") != "valid" for item in child_records):
            return [], "child_quality"

        parent_kwh = float(record.consumption or 0)
        child_total = sum(float(item.consumption or 0) for item in child_records)
        gap = parent_kwh - child_total
        threshold = max(100.0, abs(parent_kwh) * 0.10)
        if abs(gap) <= threshold:
            return [], "evaluated_normal"

        denominator = max(abs(parent_kwh), abs(child_total), 1.0)
        gap_pct = abs(gap) / denominator * 100
        severity = "urgent" if gap_pct >= 30 and abs(gap) >= 1000 else (
            "high" if gap_pct >= 20 or abs(gap) >= 500 else "normal"
        )
        direction = "parent_exceeds_children" if gap > 0 else "children_exceed_parent"
        candidate = cls._candidate(
            record,
            meter,
            "energy_balance_gap",
            severity,
            {
                "parent_meter_no": meter.meter_no,
                "parent_consumption_kwh": round(parent_kwh, 2),
                "child_total_consumption_kwh": round(child_total, 2),
                "unexplained_gap_kwh": round(gap, 2),
                "absolute_gap_pct": round(gap_pct, 2),
                "direction": direction,
                "circuit_name": meter.circuit_name,
                "children": [
                    {
                        "meter_id": child.id,
                        "meter_no": child.meter_no,
                        "circuit_name": child.circuit_name,
                        "equipment_name": child.equipment_name,
                        "consumption_kwh": float(child_record.consumption or 0),
                    }
                    for child, child_record in zip(child_meters, child_records)
                ],
                "source_batch_id": record.import_batch,
                "source_row_id": record.source_row_id,
                "fact_revision_no": record.revision_no or 0,
                "rule_version": cls.RULE_VERSION,
            },
            {
                "method": "same_month_parent_minus_all_active_direct_children",
                "registered_active_children": len(child_meters),
                "covered_children": len(child_records),
                "absolute_threshold_kwh": round(threshold, 2),
            },
        )
        return [candidate], "evaluated_candidate"

    @classmethod
    def _detect_for_record(
        cls, meter, record, all_records, peer_records, grouped_meter=False
    ):
        record_month = record.record_date.replace(day=1)
        prior = [item for item in all_records if item.record_date < record_month]
        valid_prior = [
            item for item in prior
            if (item.quality_status or "legacy_unverified") == "valid"
        ]
        candidates = []

        quality_status = record.quality_status or "legacy_unverified"
        # A zero primary/backup physical meter can be the expected result of
        # instantaneous mutual exclusion; group members are assessed together.
        quality_reasons = cls._record_quality_reasons(
            record, grouped_member=grouped_meter
        )
        if quality_reasons:
            zero_consumption = "zero_consumption_requires_confirmation" in quality_reasons
            candidates.append(cls._candidate(
                record,
                meter,
                "data_quality",
                "high",
                {
                    "current_consumption_kwh": record.consumption,
                    "current_cost": record.amount,
                    "quality_status": quality_status,
                    "quality_notes": record.quality_notes,
                    "zero_consumption": zero_consumption,
                    "billing_period_start": (
                        record.billing_period_start.isoformat()
                        if record.billing_period_start else None
                    ),
                    "billing_period_end": (
                        record.billing_period_end.isoformat()
                        if record.billing_period_end else None
                    ),
                    "previous_reading": record.previous_reading,
                    "current_reading": record.current_reading,
                    "meter_multiplier": record.meter_multiplier,
                    "source_batch_id": record.import_batch,
                    "source_row_id": record.source_row_id,
                    "fact_revision_no": record.revision_no or 0,
                    "rule_version": cls.RULE_VERSION,
                },
                {},
                eligibility_status="ineligible",
                eligibility_reasons=quality_reasons,
            ))
            return candidates, "data_quality"

        if grouped_meter:
            # Primary/backup physical meters are not independent loads. Their
            # consumption and cost must be evaluated after group aggregation.
            return candidates, "supply_group_aggregate_required"

        if len(valid_prior) < cls.MIN_HISTORY_MONTHS:
            return candidates, "insufficient_history"

        baseline_records = valid_prior[-6:]
        baseline_values = [item.consumption for item in baseline_records]
        baseline_median = median(baseline_values)
        previous_month = record_month - relativedelta(months=1)
        previous = next(
            (
                item for item in reversed(valid_prior)
                if cls._month_key(item.record_date) == cls._month_key(previous_month)
            ),
            None,
        )
        common_baseline = {
            "method": "previous_6_valid_months_median",
            "months": [item.record_date.strftime("%Y-%m") for item in baseline_records],
            "median_kwh": round(float(baseline_median), 2),
            "history_count": len(valid_prior),
        }
        source_evidence = {
            "current_consumption_kwh": record.consumption,
            "current_cost": record.amount,
            "source_batch_id": record.import_batch,
            "source_row_id": record.source_row_id,
            "rule_version": cls.RULE_VERSION,
            "fact_revision_no": record.revision_no or 0,
        }

        if previous and previous.consumption > 0:
            mom_ratio = record.consumption / previous.consumption
            mom_change = (mom_ratio - 1) * 100
            delta = record.consumption - previous.consumption
            if mom_change > 30 and delta > max(50, baseline_median * 0.1):
                candidates.append(cls._candidate(
                    record,
                    meter,
                    "sudden_increase",
                    cls._severity(mom_ratio, delta),
                    {
                        **source_evidence,
                        "previous_month": previous.record_date.strftime("%Y-%m"),
                        "previous_consumption_kwh": previous.consumption,
                        "month_over_month_change_pct": round(mom_change, 2),
                        "absolute_change_kwh": round(delta, 2),
                    },
                    common_baseline,
                ))

        if len(valid_prior) >= 5:
            recent_three = valid_prior[-2:] + [record]
            reference = valid_prior[:-2][-6:]
            if len(reference) >= 3:
                reference_median = median([item.consumption for item in reference])
                if reference_median > 0 and all(
                    item.consumption > reference_median * 1.2 for item in recent_three
                ):
                    ratio = record.consumption / reference_median
                    candidates.append(cls._candidate(
                        record,
                        meter,
                        "persistent_high",
                        cls._severity(ratio, record.consumption - reference_median),
                        {
                            **source_evidence,
                            "recent_months": [item.record_date.strftime("%Y-%m") for item in recent_three],
                            "recent_consumption_kwh": [item.consumption for item in recent_three],
                        },
                        {
                            "method": "median_before_recent_3_months",
                            "median_kwh": round(float(reference_median), 2),
                            "comparison_months": [item.record_date.strftime("%Y-%m") for item in reference],
                        },
                    ))

        season = cls._season(record_month.month)
        seasonal_records = [
            item for item in valid_prior if cls._season(item.record_date.month) == season
        ]
        if len(seasonal_records) >= 3:
            seasonal_median = median([item.consumption for item in seasonal_records])
            if seasonal_median > 0 and record.consumption > seasonal_median * 1.35:
                ratio = record.consumption / seasonal_median
                candidates.append(cls._candidate(
                    record,
                    meter,
                    "seasonal_deviation",
                    cls._severity(ratio, record.consumption - seasonal_median),
                    {
                        **source_evidence,
                        "season": season,
                        "deviation_pct": round((ratio - 1) * 100, 2),
                    },
                    {
                        "method": "same_season_prior_valid_median",
                        "median_kwh": round(float(seasonal_median), 2),
                        "sample_count": len(seasonal_records),
                        "months": [item.record_date.strftime("%Y-%m") for item in seasonal_records],
                    },
                ))

        peers = [item for item in peer_records if item.meter_id != meter.id]
        if len(peers) >= 3:
            peer_median = median([item.consumption for item in peers])
            if peer_median > 0 and record.consumption > peer_median * 1.5:
                ratio = record.consumption / peer_median
                candidates.append(cls._candidate(
                    record,
                    meter,
                    "peer_deviation",
                    cls._severity(ratio, record.consumption - peer_median),
                    {
                        **source_evidence,
                        "peer_count": len(peers),
                        "peer_median_kwh": round(float(peer_median), 2),
                        "peer_ratio": round(ratio, 2),
                    },
                    {
                        "method": "same_community_meter_type_month_median",
                        "meter_type": meter.meter_type,
                    },
                ))

        historical_rates = [
            item.amount / item.consumption
            for item in baseline_records
            if item.consumption and item.amount is not None
        ]
        if record.consumption and historical_rates:
            current_rate = record.amount / record.consumption
            baseline_rate = median(historical_rates)
            if baseline_rate > 0 and abs(current_rate / baseline_rate - 1) > 0.3:
                ratio = max(current_rate / baseline_rate, baseline_rate / current_rate) if current_rate else 99
                candidates.append(cls._candidate(
                    record,
                    meter,
                    "billing_rate_change",
                    "normal",
                    {
                        **source_evidence,
                        "current_effective_rate": round(current_rate, 4),
                        "baseline_effective_rate": round(baseline_rate, 4),
                        "rate_change_pct": round((current_rate / baseline_rate - 1) * 100, 2),
                    },
                    {"method": "previous_6_valid_months_effective_rate_median"},
                ))

        return candidates, None

    @classmethod
    def _persist_candidate(cls, candidate):
        existing = AnomalyEvent.query.filter_by(
            event_key=candidate["event_key"]
        ).first()
        if existing:
            return existing, False
        event = AnomalyEvent(
            event_key=candidate["event_key"],
            meter_id=candidate["meter_id"],
            power_record_id=candidate["power_record_id"],
            record_month=candidate["record_month"],
            anomaly_type=candidate["anomaly_type"],
            severity=candidate["severity"],
            status="candidate",
            eligibility_status=candidate["eligibility_status"],
            eligibility_reasons_json=cls._dumps(candidate["eligibility_reasons"]),
            rule_version=cls.RULE_VERSION,
            evidence_json=cls._dumps(candidate["evidence"]),
            baseline_json=cls._dumps(candidate["baseline"]),
            hypotheses_json=cls._dumps(candidate["hypotheses"]),
            suggested_checks_json=cls._dumps(candidate["suggested_checks"]),
        )
        db.session.add(event)
        db.session.flush()
        db.session.add(AnomalyEventHistory(
            event_id=event.id,
            from_status=None,
            to_status="candidate",
            actor="system",
            note=f"规则 {cls.RULE_VERSION} 生成异常候选；未经现场核实不作责任定性",
        ))
        return event, True

    @classmethod
    def scan(cls, community_id=None, record_month=None):
        query = PowerRecord.query.join(Meter)
        if community_id:
            query = query.filter(Meter.community_id == community_id)
        records = query.order_by(PowerRecord.record_date).all()
        if not records:
            return {"success": False, "message": "暂无可扫描的月度用电数据"}

        scan_month = cls._month(record_month) if record_month else max(
            record.record_date.replace(day=1) for record in records
        )
        target_records = [
            record for record in records
            if cls._month_key(record.record_date) == cls._month_key(scan_month)
        ]
        target_by_meter = {record.meter_id: record for record in target_records}
        grouped_meter_ids = {
            item.meter_id for item in SupplyGroupMeter.query.all()
        }
        meter_records = {}
        for record in records:
            meter_records.setdefault(record.meter_id, []).append(record)
        record_lookup = {
            (record.meter_id, cls._month_key(record.record_date)): record
            for record in records
        }
        group_query = SupplyGroup.query.filter_by(is_active=True)
        if community_id:
            group_query = group_query.filter(SupplyGroup.community_id == community_id)
        supply_groups = group_query.order_by(SupplyGroup.id).all()
        peer_groups = {}
        for record in target_records:
            meter = record.meter
            if record.meter_id in grouped_meter_ids:
                continue
            key = (meter.community_id, meter.meter_type)
            if (record.quality_status or "legacy_unverified") == "valid":
                peer_groups.setdefault(key, []).append(record)

        created = []
        existing_count = 0
        ineligible_counts = {
            "data_quality": 0,
            "insufficient_history": 0,
            "supply_group_aggregate_required": 0,
        }
        topology_counts = {
            "evaluated_normal": 0,
            "evaluated_candidate": 0,
            "no_active_children": 0,
            "missing_child_records": 0,
            "parent_quality": 0,
            "child_quality": 0,
            "grouped_meter_aggregated": 0,
        }
        group_scan_counts = {
            "configured_groups": len(supply_groups),
            "target_groups": 0,
            "evaluated_normal": 0,
            "evaluated_candidate": 0,
            "data_quality": 0,
            "insufficient_history": 0,
            "missing_target_facts": 0,
            "context_review_candidates": 0,
            "deferred_member_records": 0,
        }
        for record in target_records:
            meter = record.meter
            grouped_meter = record.meter_id in grouped_meter_ids
            if grouped_meter:
                candidates, ineligible_reason = [], None
                group_scan_counts["deferred_member_records"] += 1
            else:
                candidates, ineligible_reason = cls._detect_for_record(
                    meter,
                    record,
                    meter_records.get(meter.id, []),
                    peer_groups.get((meter.community_id, meter.meter_type), []),
                    grouped_meter=False,
                )
            if ineligible_reason:
                ineligible_counts[ineligible_reason] += 1
            if grouped_meter:
                balance_candidates, topology_state = [], "grouped_meter_aggregated"
            else:
                balance_candidates, topology_state = cls._detect_energy_balance(
                    meter, record, target_by_meter
                )
            candidates.extend(balance_candidates)
            if topology_state in topology_counts:
                topology_counts[topology_state] += 1
            for candidate in candidates:
                event, is_new = cls._persist_candidate(candidate)
                if not is_new:
                    existing_count += 1
                    continue
                created.append(event)

        for group in supply_groups:
            member_ids = {item.meter_id for item in group.members}
            current_member_records = [
                item for item in target_records if item.meter_id in member_ids
            ]
            if current_member_records:
                group_scan_counts["target_groups"] += 1
            group_months = sorted({
                item.record_date.replace(day=1)
                for item in records if item.meter_id in member_ids
            })
            snapshots = [
                cls._group_snapshot(group, month, record_lookup)
                for month in group_months
            ]
            group_candidates, group_state = cls._detect_for_group(
                group, snapshots, scan_month
            )
            if group_state in group_scan_counts:
                group_scan_counts[group_state] += 1
            group_scan_counts["context_review_candidates"] += sum(
                1 for item in group_candidates
                if item["anomaly_type"] == "supply_switch_context"
            )
            for candidate in group_candidates:
                event, is_new = cls._persist_candidate(candidate)
                if is_new:
                    created.append(event)
                else:
                    existing_count += 1
        db.session.commit()
        return {
            "success": True,
            "message": f"{scan_month.strftime('%Y-%m')} 扫描完成",
            "data": {
                "record_month": scan_month.isoformat(),
                "target_records": len(target_records),
                "created_events": len(created),
                "existing_events": existing_count,
                "ineligible": ineligible_counts,
                "topology_balance": topology_counts,
                "supply_group_scan": group_scan_counts,
                "rule_version": cls.RULE_VERSION,
                "boundary": (
                    "输出仅为排查候选；偷接、浪费、漏电等必须以现场证据确认。"
                    "主备表按供电组合合计分析，月内两表都有电量不能证明同时运行。"
                ),
                "events": [event.to_dict() for event in created],
            },
        }

    @classmethod
    def transition(cls, event_id, payload):
        event = db.session.get(AnomalyEvent, event_id)
        if not event:
            return {"success": False, "message": "异常事件不存在"}, 404
        target_status = str(payload.get("status") or "").strip()
        if target_status not in cls.TRANSITIONS.get(event.status, set()):
            return {
                "success": False,
                "message": f"不能从 {event.status} 变更为 {target_status}",
            }, 409
        actor = str(payload.get("actor") or "").strip()
        note = str(payload.get("note") or "").strip()
        if not actor:
            return {"success": False, "message": "缺少操作人"}, 400
        if target_status in {"dismissed", "remediated", "verified", "closed"} and not note:
            return {"success": False, "message": "该状态变更必须填写证据或说明"}, 400
        if target_status == "assigned" and not payload.get("assigned_to"):
            return {"success": False, "message": "指派时必须填写责任人"}, 400
        if target_status == "remediated" and not payload.get("action_taken"):
            return {"success": False, "message": "整改完成前必须填写采取的措施"}, 400
        if target_status == "verified":
            if not payload.get("verification_result"):
                return {"success": False, "message": "复核时必须填写验证结果"}, 400
            if not payload.get("verified_month"):
                return {"success": False, "message": "复核时必须填写复核月份"}, 400
            if not str(payload.get("verification_method") or "").strip():
                return {"success": False, "message": "复核时必须填写验证方法"}, 400
            if not str(payload.get("evidence_reference") or "").strip():
                return {"success": False, "message": "复核时必须登记现场证据位置或编号"}, 400

        verified_reductions = {}
        for field_name, label in (
            ("verified_reduction_kwh", "经复核减少电量"),
            ("verified_reduction_amount", "经复核减少电费"),
        ):
            value = payload.get(field_name)
            if value in (None, ""):
                continue
            try:
                numeric_value = float(value)
            except (TypeError, ValueError):
                return {"success": False, "message": f"{label}必须是数字"}, 400
            if numeric_value < 0:
                return {"success": False, "message": f"{label}不能为负数"}, 400
            verified_reductions[field_name] = numeric_value

        previous_status = event.status
        if payload.get("assigned_to") is not None:
            event.assigned_to = str(payload.get("assigned_to") or "").strip() or None
        if payload.get("due_date"):
            event.due_date = datetime.strptime(payload["due_date"], "%Y-%m-%d").date()
        if payload.get("inspection_notes") is not None:
            event.inspection_notes = str(payload.get("inspection_notes") or "").strip() or None
        if payload.get("action_taken") is not None:
            event.action_taken = str(payload.get("action_taken") or "").strip() or None
        if payload.get("evidence_reference") is not None:
            event.evidence_reference = str(payload.get("evidence_reference") or "").strip() or None
        if payload.get("verification_result") is not None:
            event.verification_result = str(payload.get("verification_result") or "").strip() or None
        if payload.get("verified_month"):
            event.verified_month = cls._month(payload["verified_month"])
        if payload.get("verification_method") is not None:
            event.verification_method = str(payload.get("verification_method") or "").strip() or None
        for field_name, numeric_value in verified_reductions.items():
            setattr(event, field_name, numeric_value)
        if payload.get("confirmed_cause_category"):
            event.confirmed_cause_category = payload["confirmed_cause_category"]
            event.confirmed_cause_detail = payload.get("confirmed_cause_detail")
            event.confirmed_by = actor
            event.confirmed_at = datetime.now()
        event.status = target_status
        if target_status == "closed":
            event.closed_at = datetime.now()
        db.session.add(AnomalyEventHistory(
            event_id=event.id,
            from_status=previous_status,
            to_status=target_status,
            actor=actor,
            note=note,
            payload_json=cls._dumps({
                key: value for key, value in payload.items()
                if key not in {"status", "actor", "note"}
            }),
        ))
        db.session.commit()
        return {"success": True, "message": "异常事件状态已更新", "data": event.to_dict(True)}, 200

    @staticmethod
    def list_events(filters, page=1, page_size=50):
        query = AnomalyEvent.query.join(Meter)
        if filters.get("community_ids") is not None:
            query = query.filter(Meter.community_id.in_(filters["community_ids"]))
        if filters.get("community_id"):
            query = query.filter(Meter.community_id == filters["community_id"])
        status = filters.get("status")
        if status == "open":
            query = query.filter(~AnomalyEvent.status.in_(("dismissed", "closed")))
        elif status:
            query = query.filter(AnomalyEvent.status == status)
        for field_name in ("severity", "anomaly_type", "eligibility_status"):
            if filters.get(field_name):
                query = query.filter(getattr(AnomalyEvent, field_name) == filters[field_name])
        if filters.get("record_month"):
            query = query.filter(AnomalyEvent.record_month == AnomalyEventService._month(filters["record_month"]))
        pagination = query.order_by(
            AnomalyEvent.record_month.desc(), AnomalyEvent.id.desc()
        ).paginate(page=page, per_page=min(max(page_size, 1), 200), error_out=False)
        return {
            "success": True,
            "data": [event.to_dict() for event in pagination.items],
            "pagination": {
                "page": pagination.page,
                "page_size": pagination.per_page,
                "total": pagination.total,
                "total_pages": pagination.pages,
            },
            "type_labels": AnomalyEventService.TYPE_LABELS,
        }

    @staticmethod
    def summary(community_id=None, record_month=None, community_ids=None):
        query = db.session.query(
            AnomalyEvent.status,
            AnomalyEvent.severity,
            AnomalyEvent.eligibility_status,
            func.count(AnomalyEvent.id),
        ).join(Meter)
        if community_ids is not None:
            query = query.filter(Meter.community_id.in_(community_ids))
        if community_id:
            query = query.filter(Meter.community_id == community_id)
        if record_month:
            query = query.filter(AnomalyEvent.record_month == AnomalyEventService._month(record_month))
        rows = query.group_by(
            AnomalyEvent.status, AnomalyEvent.severity, AnomalyEvent.eligibility_status
        ).all()
        return {
            "success": True,
            "data": {
                "total": sum(row[3] for row in rows),
                "by_status": {
                    status: sum(row[3] for row in rows if row.status == status)
                    for status in {row.status for row in rows}
                },
                "by_severity": {
                    severity: sum(row[3] for row in rows if row.severity == severity)
                    for severity in {row.severity for row in rows}
                },
                "ineligible": sum(row[3] for row in rows if row.eligibility_status == "ineligible"),
                "context_review": sum(row[3] for row in rows if row.eligibility_status == "context_review"),
                "boundary": "异常事件为排查候选，不等同于已确认浪费、漏电或偷接",
            },
        }
