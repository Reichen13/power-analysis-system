"""Answer-first monthly operations dashboard across communities."""

from datetime import datetime

from dateutil.relativedelta import relativedelta

from app.models import (
    AnomalyEvent,
    Community,
    CustomerReceivable,
    IncomeRecord,
    LogicalLine,
    Meter,
    PowerRecord,
    RecoveryCustomer,
)
from app.services.access_control_service import AccessControlService


class OperationsDashboardService:
    @staticmethod
    def _month(value):
        if value is None:
            return None
        if hasattr(value, "year") and hasattr(value, "month"):
            return value.replace(day=1)
        text = str(value).strip()
        if len(text) == 7:
            text += "-01"
        return datetime.strptime(text[:10], "%Y-%m-%d").date().replace(day=1)

    @classmethod
    def build(cls, record_month=None, community_id=None):
        power_query = PowerRecord.query.join(Meter)
        power_query = AccessControlService.apply_community_scope(
            power_query, Meter.community_id
        )
        recovery_query = AccessControlService.apply_community_scope(
            IncomeRecord.query, IncomeRecord.community_id
        )
        all_power = power_query.all()
        all_recovery = recovery_query.all()
        normalized_query = CustomerReceivable.query.join(RecoveryCustomer)
        normalized_query = AccessControlService.apply_community_scope(
            normalized_query, RecoveryCustomer.community_id
        )
        all_normalized_recovery = normalized_query.all()
        if record_month:
            month = cls._month(record_month)
        else:
            available = [item.record_date.replace(day=1) for item in all_power]
            available.extend(item.record_date.replace(day=1) for item in all_recovery)
            available.extend(item.record_month for item in all_normalized_recovery)
            if not available:
                return {"success": False, "message": "暂无月度用电或代收代付数据"}
            month = max(available)
        previous_month = month - relativedelta(months=1)

        communities_query = AccessControlService.apply_community_scope(
            Community.query, Community.id
        )
        if community_id:
            communities_query = communities_query.filter_by(id=community_id)
        communities = communities_query.order_by(Community.name).all()

        rows = []
        for community in communities:
            meters = Meter.query.filter_by(community_id=community.id, is_active=True).all()
            lines = LogicalLine.query.filter_by(
                community_id=community.id, is_active=True
            ).all()
            line_source_meter_ids = set()
            for line in lines:
                if line.supply_group:
                    line_source_meter_ids.update(
                        item.meter_id for item in line.supply_group.members
                    )
                elif line.standalone_meter_id:
                    line_source_meter_ids.add(line.standalone_meter_id)
            # 小区供电成本按外部供电边界表和独立结算表汇总；明确登记为
            # submeter 的下级表只用于线路分析，不能再叠加进物业实际电费。
            # 主备组成员仍保留各自物理账单并相加，不按线路配置完成度删减。
            meter_ids = {
                meter.id for meter in meters
                if (meter.meter_role or "standalone") != "submeter"
            }
            mapped_supply_meter_ids = line_source_meter_ids.intersection(meter_ids)
            # 线路知识允许逐步补全。开始配置线路后，未归属的供电表继续计入
            # 总成本，但作为口径完整性问题显式暴露，避免净负担被静默低估。
            unmapped_active_meter_count = (
                len(meter_ids - mapped_supply_meter_ids) if lines else 0
            )
            expected_meters = [meter for meter in meters if meter.id in meter_ids]
            facts = [
                item for item in all_power
                if item.meter_id in meter_ids and item.record_date.year == month.year
                and item.record_date.month == month.month
            ]
            previous_facts = [
                item for item in all_power
                if item.meter_id in meter_ids and item.record_date.year == previous_month.year
                and item.record_date.month == previous_month.month
            ]
            recoveries = [
                item for item in all_recovery
                if item.community_id == community.id and item.record_date.year == month.year
                and item.record_date.month == month.month
            ]
            normalized_recoveries = [
                item for item in all_normalized_recovery
                if item.customer.community_id == community.id
                and item.record_month.year == month.year
                and item.record_month.month == month.month
            ]
            mixed_recovery_sources = bool(normalized_recoveries and recoveries)
            cost = sum(item.amount for item in facts)
            consumption = sum(item.consumption for item in facts)
            previous_cost = sum(item.amount for item in previous_facts)
            if normalized_recoveries:
                receivable = sum(item.receivable_amount for item in normalized_recoveries)
                received = sum(item.received_amount for item in normalized_recoveries)
                recovery_source = (
                    "normalized_customer_ledger_legacy_ignored"
                    if mixed_recovery_sources else "normalized_customer_ledger"
                )
            else:
                receivable = sum(
                    item.receivable_amount if item.receivable_amount is not None else item.amount
                    for item in recoveries
                )
                received = sum(
                    item.received_amount if item.received_amount is not None else item.amount
                    for item in recoveries
                )
                recovery_source = "legacy_income_records"
            outstanding = max(receivable - received, 0)
            fact_meter_ids = {item.meter_id for item in facts}
            previous_fact_meter_ids = {item.meter_id for item in previous_facts}
            missing_meter_count = max(len(expected_meters) - len(fact_meter_ids), 0)
            previous_missing_meter_count = max(
                len(expected_meters) - len(previous_fact_meter_ids), 0
            )
            missing_period_meter_count = len(
                (meter_ids - fact_meter_ids) | (meter_ids - previous_fact_meter_ids)
            )
            quality_fact_ids = {
                item.id
                for item in facts
                if (item.quality_status or "legacy_unverified") != "valid"
            }
            events = AnomalyEvent.query.join(Meter).filter(
                Meter.community_id == community.id,
                AnomalyEvent.record_month == month,
            ).all()
            open_events = [
                item for item in events if item.status not in {"closed", "dismissed"}
            ]
            eligible_events = [
                item for item in open_events if item.eligibility_status == "eligible"
            ]
            quality_event_fact_ids = {
                item.power_record_id
                for item in open_events
                if item.eligibility_status != "eligible" and item.power_record_id
            }
            quality_issue_count = (
                missing_period_meter_count
                + len(quality_fact_ids | quality_event_fact_ids)
                + unmapped_active_meter_count
                + int(mixed_recovery_sources)
            )
            coverage_rate = (
                len(fact_meter_ids) / len(expected_meters) * 100
                if expected_meters else 0
            )
            rows.append({
                "community_id": community.id,
                "community_name": community.name,
                "area": community.area,
                "active_meters": len(expected_meters),
                "meters_with_facts": len(fact_meter_ids),
                "coverage_rate": round(coverage_rate, 2),
                "missing_meter_count": missing_meter_count,
                "previous_missing_meter_count": previous_missing_meter_count,
                "consumption_kwh": round(consumption, 2),
                "electricity_cost": round(cost, 2),
                "previous_cost": round(previous_cost, 2),
                "cost_mom_pct": (
                    round((cost / previous_cost - 1) * 100, 2)
                    if previous_cost and not missing_meter_count
                    and not previous_missing_meter_count else None
                ),
                "cost_comparison_status": (
                    "complete"
                    if previous_cost and not missing_meter_count
                    and not previous_missing_meter_count else "insufficient_baseline"
                ),
                "receivable_amount": round(receivable, 2),
                "received_amount": round(received, 2),
                "outstanding_amount": round(outstanding, 2),
                "collection_rate": round(received / receivable * 100, 2) if receivable else 0,
                "net_burden": round(cost - received, 2),
                "recovery_source": recovery_source,
                "recovery_source_conflict": mixed_recovery_sources,
                "open_anomaly_candidates": len(eligible_events),
                "open_todos": len(open_events),
                "quality_issue_count": quality_issue_count,
                "unmapped_active_meter_count": unmapped_active_meter_count,
                "cost_scope": (
                    "supply_boundary_and_standalone"
                ),
                "line_mapping_status": (
                    "not_started" if not lines
                    else "complete" if not unmapped_active_meter_count
                    else "partial"
                ),
            })

        totals = {
            "community_count": len(rows),
            "electricity_cost": round(sum(row["electricity_cost"] for row in rows), 2),
            "receivable_amount": round(sum(row["receivable_amount"] for row in rows), 2),
            "received_amount": round(sum(row["received_amount"] for row in rows), 2),
            "outstanding_amount": round(sum(row["outstanding_amount"] for row in rows), 2),
            "net_burden": round(sum(row["net_burden"] for row in rows), 2),
            "open_anomaly_candidates": sum(row["open_anomaly_candidates"] for row in rows),
            "open_todos": sum(row["open_todos"] for row in rows),
            "quality_issue_count": sum(row["quality_issue_count"] for row in rows),
        }
        totals["collection_rate"] = round(
            totals["received_amount"] / totals["receivable_amount"] * 100, 2
        ) if totals["receivable_amount"] else 0
        return {
            "success": True,
            "data": {
                "record_month": month.isoformat(),
                "totals": totals,
                "communities": sorted(rows, key=lambda row: row["net_burden"], reverse=True),
                "definitions": {
                    "net_burden": "向供电公司支付的电费 - 本月实际收到的代收代付金额",
                    "coverage_rate": "本月有事实记录的供电边界表及独立结算表数 / 应纳入供电成本的电表数",
                    "quality_issues": "本月或对比月缺少记录的供电表 + 非 valid 月度事实 + 未关闭的数据质量候选 + 未映射供电表 + 新旧代收台账冲突",
                    "candidate_boundary": "异常数为排查候选，不是责任认定",
                    "cost_scope": "供电成本只汇总供电边界表和独立结算表；下级分表不重复计费。主备物理表保留明细并按组合相加，线路尚未映射的供电表仍计入总成本并单独告警",
                    "recovery_source": "同月同时存在新旧代收台账时，以用户应收及多笔回款台账为准、旧记录不重复相加，并标记来源冲突；上线前应完成整月迁移核对",
                },
            },
        }
