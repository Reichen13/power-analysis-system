"""Cost-first pilot analysis over logical lines and primary/backup groups."""

from datetime import timedelta

from dateutil.relativedelta import relativedelta

from app.models import LogicalLine, PowerRecord, SupplySwitchEvent
from app.services.field_knowledge_service import FieldKnowledgeService


class PilotAnalysisService:
    @staticmethod
    def _month_key(value):
        return value.year, value.month

    @staticmethod
    def _round(value, digits=2):
        return round(float(value), digits) if value is not None else None

    @classmethod
    def _meter_sources(cls, line):
        if line.supply_group:
            return [
                {
                    "meter_id": member.meter_id,
                    "meter_no": member.meter.meter_no,
                    "supply_role": member.supply_role,
                }
                for member in line.supply_group.members
            ]
        if line.standalone_meter:
            return [{
                "meter_id": line.standalone_meter.id,
                "meter_no": line.standalone_meter.meter_no,
                "supply_role": "standalone",
            }]
        return []

    @classmethod
    def _billing_days(cls, records):
        relevant = [
            item for item in records
            if float(item.consumption or 0) != 0 or float(item.amount or 0) != 0
        ] or list(records)
        if not relevant:
            return None, None, None
        if any(
            not item.billing_period_start or not item.billing_period_end
            for item in relevant
        ):
            return None, None, None
        covered = set()
        for item in relevant:
            if item.billing_period_end < item.billing_period_start:
                return None, None, None
            cursor = item.billing_period_start
            while cursor <= item.billing_period_end:
                covered.add(cursor)
                cursor += timedelta(days=1)
        return (
            len(covered),
            min(covered).isoformat() if covered else None,
            max(covered).isoformat() if covered else None,
        )

    @classmethod
    def _aggregate_month(cls, sources, records, month):
        meter_ids = {item["meter_id"] for item in sources}
        facts = [
            item for item in records
            if item.meter_id in meter_ids
            and cls._month_key(item.record_date) == cls._month_key(month)
        ]
        fact_by_meter = {item.meter_id: item for item in facts}
        missing = [
            source for source in sources if source["meter_id"] not in fact_by_meter
        ]
        consumption = sum(float(item.consumption or 0) for item in facts)
        cost = sum(float(item.amount or 0) for item in facts)
        rate = cost / consumption if consumption > 0 else None
        billing_days, billing_start, billing_end = cls._billing_days(facts)
        physical = []
        for source in sources:
            fact = fact_by_meter.get(source["meter_id"])
            physical.append({
                **source,
                "has_record": fact is not None,
                "consumption_kwh": cls._round(fact.consumption) if fact else None,
                "electricity_cost": cls._round(fact.amount) if fact else None,
                "effective_rate": cls._round(
                    fact.amount / fact.consumption, 4
                ) if fact and fact.consumption else None,
                "quality_status": (
                    fact.quality_status or "legacy_unverified"
                ) if fact else "missing",
                "billing_period_start": (
                    fact.billing_period_start.isoformat()
                    if fact and fact.billing_period_start else None
                ),
                "billing_period_end": (
                    fact.billing_period_end.isoformat()
                    if fact and fact.billing_period_end else None
                ),
                "power_record_id": fact.id if fact else None,
            })
        quality_reasons = []
        if not sources:
            quality_reasons.append("逻辑线路尚未绑定独立电表或供电组合")
        if missing:
            quality_reasons.append(
                "缺少物理电表月度记录：" + "、".join(item["meter_no"] for item in missing)
            )
        invalid = [
            item for item in facts
            if (item.quality_status or "legacy_unverified") != "valid"
        ]
        if invalid:
            quality_reasons.append("存在非 valid 的月度事实")
        if billing_days is None:
            quality_reasons.append("计费起止日期不完整，无法单列计费期间影响")
        return {
            "record_month": month.isoformat(),
            "consumption_kwh": cls._round(consumption),
            "electricity_cost": cls._round(cost),
            "effective_rate": cls._round(rate, 4),
            "billing_days": billing_days,
            "billing_period_start": billing_start,
            "billing_period_end": billing_end,
            "physical_meters": physical,
            "quality_status": (
                "valid" if sources and not missing and not invalid else "review"
            ),
            "quality_reasons": quality_reasons,
            "positive_meter_ids": [
                item.meter_id for item in facts if float(item.consumption or 0) > 0
            ],
        }

    @classmethod
    def _decompose(cls, previous, current):
        q0 = float(previous["consumption_kwh"] or 0)
        q1 = float(current["consumption_kwh"] or 0)
        c0 = float(previous["electricity_cost"] or 0)
        c1 = float(current["electricity_cost"] or 0)
        delta = c1 - c0
        result = {
            "cost_change": cls._round(delta),
            "consumption_effect": None,
            "effective_rate_effect": None,
            "billing_period_effect": None,
            "switch_effect": None,
            "residual": None,
            "decomposition_status": "insufficient_data",
            "decomposition_notes": [],
            "primary_driver": "insufficient_data",
        }
        if q0 <= 0 or q1 <= 0:
            result["decomposition_notes"].append(
                "上月或本月电量为零，无法可靠计算有效单价贡献"
            )
            return result
        r0 = c0 / q0
        r1 = c1 / q1
        d0 = previous.get("billing_days")
        d1 = current.get("billing_days")
        if d0 and d1:
            day_adjusted_q = q0 * d1 / d0
            billing_effect = (day_adjusted_q - q0) * r0
            consumption_effect = (q1 - day_adjusted_q) * r0
            status = "complete"
        else:
            billing_effect = None
            consumption_effect = (q1 - q0) * r0
            status = "billing_period_unavailable"
            result["decomposition_notes"].append(
                "缺少完整计费起止日期，电量影响中可能混有计费天数变化"
            )
        price_effect = q1 * (r1 - r0)
        explained = consumption_effect + price_effect + (billing_effect or 0)
        residual = delta - explained
        effects = {
            "consumption": consumption_effect,
            "effective_rate": price_effect,
        }
        if billing_effect is not None:
            effects["billing_period"] = billing_effect
        primary = max(effects, key=lambda key: abs(effects[key]))
        result.update({
            "consumption_effect": cls._round(consumption_effect),
            "effective_rate_effect": cls._round(price_effect),
            "billing_period_effect": cls._round(billing_effect),
            "residual": cls._round(residual),
            "decomposition_status": status,
            "primary_driver": primary,
        })
        return result

    @classmethod
    def _switch_context(cls, line, current):
        if not line.supply_group:
            return {
                "applicable": False,
                "recorded_events": [],
                "monthly_interpretation": "独立电表线路，不适用主备切换判断",
                "causal_amount": None,
            }
        month = current["record_month"]
        year, month_number = int(month[:4]), int(month[5:7])
        events = [
            item for item in line.supply_group.switch_events
            if item.switched_at.year == year and item.switched_at.month == month_number
        ]
        positive_ids = current["positive_meter_ids"]
        if len(positive_ids) > 1:
            interpretation = (
                "月内主供、备供表均有电量，可能发生过中途切换；"
                "月度汇总不能证明两路同时运行，需结合切换记录或更细粒度数据核实"
            )
        elif events:
            interpretation = "当月已有现场切换记录；费用仍按供电组合合计分析"
        else:
            interpretation = "当月月度数据未显示多表有量，也没有已登记切换事件"
        return {
            "applicable": True,
            "mutual_exclusion_assumption": line.supply_group.mutual_exclusion,
            "recorded_events": [item.to_dict() for item in events],
            "positive_physical_meter_count": len(positive_ids),
            "monthly_interpretation": interpretation,
            "causal_amount": None,
            "causal_boundary": "缺少切换时点负荷或分时数据时，不把主备切换虚构成金额贡献",
        }

    @classmethod
    def build(cls, community_id=None, record_month=None):
        community_id = FieldKnowledgeService.resolve_community_id(community_id)
        lines = LogicalLine.query.filter_by(
            community_id=community_id, is_active=True
        ).order_by(LogicalLine.code, LogicalLine.id).all()
        sources_by_line = {
            line.id: cls._meter_sources(line) for line in lines
        }
        meter_ids = {
            source["meter_id"]
            for sources in sources_by_line.values()
            for source in sources
        }
        records = PowerRecord.query.filter(PowerRecord.meter_id.in_(meter_ids)).order_by(
            PowerRecord.record_date
        ).all() if meter_ids else []
        if record_month:
            month = FieldKnowledgeService._date(record_month).replace(day=1)
        elif records:
            month = max(item.record_date.replace(day=1) for item in records)
        else:
            return {
                "success": True,
                "data": {
                    "community_id": community_id,
                    "record_month": None,
                    "totals": {},
                    "lines": [],
                    "message": "尚无已绑定线路的月度电量/电费事实",
                    "boundary": "月度异常只生成排查线索，不直接定性为偷电、漏电或浪费",
                },
            }
        previous_month = month - relativedelta(months=1)
        start_history = month - relativedelta(months=11)
        rows = []
        for line in lines:
            sources = sources_by_line[line.id]
            current = cls._aggregate_month(sources, records, month)
            previous = cls._aggregate_month(sources, records, previous_month)
            decomposition = cls._decompose(previous, current)
            if current["quality_status"] != "valid" or previous["quality_status"] != "valid":
                decomposition["decomposition_notes"].append(
                    "存在缺表或待核实数据，拆解结果仅供排查排序"
                )
            history = []
            cursor = start_history
            while cursor <= month:
                item = cls._aggregate_month(sources, records, cursor)
                item.pop("positive_meter_ids", None)
                history.append(item)
                cursor += relativedelta(months=1)
            switch_context = cls._switch_context(line, current)
            current.pop("positive_meter_ids", None)
            previous.pop("positive_meter_ids", None)
            rows.append({
                "logical_line_id": line.id,
                "line_code": line.code,
                "line_name": line.name,
                "source_type": line.source_type,
                "equipment": [item.to_dict(include_changes=True) for item in line.equipment],
                "current": current,
                "previous": previous,
                "variance": decomposition,
                "switch_context": switch_context,
                "history": history,
            })
        current_cost = cls._round(sum(row["current"]["electricity_cost"] for row in rows))
        previous_cost = cls._round(sum(row["previous"]["electricity_cost"] for row in rows))
        cost_change = cls._round(sum(row["variance"]["cost_change"] for row in rows))
        consumption_effect = cls._round(sum(
            row["variance"]["consumption_effect"] or 0 for row in rows
        ))
        effective_rate_effect = cls._round(sum(
            row["variance"]["effective_rate_effect"] or 0 for row in rows
        ))
        billing_period_effect = cls._round(sum(
            row["variance"]["billing_period_effect"] or 0 for row in rows
        ))
        non_decomposable_rows = [
            row for row in rows
            if row["variance"]["decomposition_status"] == "insufficient_data"
        ]
        non_decomposable_lines = []
        for row in non_decomposable_rows:
            reasons = []
            for reason in (
                row["variance"]["decomposition_notes"]
                + row["current"]["quality_reasons"]
                + row["previous"]["quality_reasons"]
            ):
                if reason and reason not in reasons:
                    reasons.append(reason)
            non_decomposable_lines.append({
                "logical_line_id": row["logical_line_id"],
                "line_code": row["line_code"],
                "line_name": row["line_name"],
                "source_type": row["source_type"],
                "cost_change": row["variance"]["cost_change"],
                "current_quality_status": row["current"]["quality_status"],
                "previous_quality_status": row["previous"]["quality_status"],
                "reasons": reasons,
            })
        unexplained_cost_change = cls._round(sum(
            row["variance"]["cost_change"] for row in non_decomposable_rows
        ))
        explained_effect_total = cls._round(
            consumption_effect + effective_rate_effect + billing_period_effect
        )
        rounding_residual = cls._round(
            cost_change - explained_effect_total - unexplained_cost_change
        )
        reconciled_cost_change = cls._round(
            explained_effect_total + unexplained_cost_change + rounding_residual
        )
        totals = {
            "current_cost": current_cost,
            "previous_cost": previous_cost,
            "cost_change": cost_change,
            "consumption_effect": consumption_effect,
            "effective_rate_effect": effective_rate_effect,
            "billing_period_effect": billing_period_effect,
            "explained_effect_total": explained_effect_total,
            "unexplained_cost_change": unexplained_cost_change,
            "non_decomposable_cost_change": unexplained_cost_change,
            "rounding_residual": rounding_residual,
            "reconciled_cost_change": reconciled_cost_change,
            "reconciliation_status": (
                "balanced" if abs(reconciled_cost_change - cost_change) <= 0.01
                else "review"
            ),
            "non_decomposable_line_count": len(non_decomposable_lines),
            "non_decomposable_lines": non_decomposable_lines,
            "lines_requiring_review": sum(
                row["current"]["quality_status"] != "valid"
                or row["previous"]["quality_status"] != "valid"
                for row in rows
            ),
        }
        return {
            "success": True,
            "data": {
                "community_id": community_id,
                "record_month": month.isoformat(),
                "previous_month": previous_month.isoformat(),
                "totals": totals,
                "lines": rows,
                "definitions": {
                    "consumption_effect": "剔除可计算的计费天数变化后，线路用电强度变化带来的电费影响",
                    "effective_rate_effect": "本月有效单价相对上月变化带来的电费影响；有效单价=电费/电量",
                    "billing_period_effect": "计费覆盖天数变化按上月日均电量和上月有效单价估算的影响",
                    "unexplained_cost_change": (
                        "因上月或本月零电量等原因无法可靠拆解的线路电费变化；"
                        "该金额必须保留并进入补数/现场核实，不能归入任一已解释因素"
                    ),
                    "reconciliation": (
                        "电量影响 + 有效单价影响 + 计费期间影响 + 待解释金额 + "
                        "分位舍入尾差 = 实际电费变化"
                    ),
                    "switch_context": "主备切换只作为解释背景；没有分时负荷时不强行折算金额",
                },
                "boundary": (
                    "月度变化仅用于定位需要核实的线路。系统不会仅凭波动直接定性为"
                    "偷电、漏电或浪费，最终结论必须结合账单、切换记录、设备运行和现场证据。"
                ),
            },
        }
