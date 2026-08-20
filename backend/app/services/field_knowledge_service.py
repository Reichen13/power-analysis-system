"""Validated field-knowledge workflow for lines, equipment and supply switching."""

from datetime import date, datetime

from app import db
from app.models import (
    AnomalyEvent,
    Community,
    EquipmentChange,
    LineEquipment,
    LogicalLine,
    Meter,
    SupplyGroup,
    SupplyGroupMeter,
    SupplySwitchEvent,
)
from app.services.access_control_service import AccessControlService


class FieldKnowledgeService:
    EQUIPMENT_STATUSES = {"active", "standby", "maintenance", "retired"}
    SUPPLY_ROLES = {"primary", "backup"}

    @staticmethod
    def _required_text(payload, field, label):
        value = str(payload.get(field) or "").strip()
        if not value:
            raise ValueError(f"{label}不能为空")
        return value

    @staticmethod
    def _date(value, label="日期"):
        if isinstance(value, date):
            return value
        try:
            return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
        except (TypeError, ValueError) as error:
            raise ValueError(f"{label}格式应为 YYYY-MM-DD") from error

    @staticmethod
    def _datetime(value):
        if isinstance(value, datetime):
            return value.replace(tzinfo=None)
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(
                tzinfo=None
            )
        except (TypeError, ValueError) as error:
            raise ValueError("切换时间格式无效") from error

    @classmethod
    def resolve_community_id(cls, value=None):
        if value not in (None, ""):
            try:
                community_id = int(value)
            except (TypeError, ValueError) as error:
                raise ValueError("小区ID无效") from error
            if not AccessControlService.can_access_community(community_id):
                raise PermissionError("无权访问该小区")
            if not db.session.get(Community, community_id):
                raise ValueError("小区不存在")
            return community_id

        allowed = AccessControlService.accessible_community_ids()
        if allowed is not None and len(allowed) == 1:
            return next(iter(allowed))
        query = AccessControlService.apply_community_scope(Community.query, Community.id)
        communities = query.order_by(Community.id).limit(2).all()
        if len(communities) == 1:
            return communities[0].id
        raise ValueError("请选择试点小区")

    @staticmethod
    def _line(line_id):
        line = db.session.get(LogicalLine, int(line_id))
        if not line:
            raise ValueError("逻辑线路不存在")
        if not AccessControlService.can_access_community(line.community_id):
            raise PermissionError("无权访问该线路")
        return line

    @staticmethod
    def _group(group_id):
        group = db.session.get(SupplyGroup, int(group_id))
        if not group:
            raise ValueError("供电组合不存在")
        if not AccessControlService.can_access_community(group.community_id):
            raise PermissionError("无权访问该供电组合")
        return group

    @staticmethod
    def _equipment(equipment_id):
        equipment = db.session.get(LineEquipment, int(equipment_id))
        if not equipment:
            raise ValueError("设备不存在")
        if not AccessControlService.can_access_community(
            equipment.line.community_id
        ):
            raise PermissionError("无权访问该设备")
        return equipment

    @staticmethod
    def _meter(meter_id, community_id):
        meter = db.session.get(Meter, int(meter_id))
        if not meter:
            raise ValueError("电表不存在")
        if meter.community_id != community_id:
            raise ValueError("电表必须属于线路所在小区")
        return meter

    @classmethod
    def _validate_standalone_meter(cls, meter_id, community_id, line_id=None):
        if meter_id in (None, ""):
            return None
        meter = cls._meter(meter_id, community_id)
        if SupplyGroupMeter.query.filter_by(meter_id=meter.id).first():
            raise ValueError("该电表已属于主备供电组合，不能再作为独立线路电表")
        existing = LogicalLine.query.filter_by(standalone_meter_id=meter.id).first()
        if existing and existing.id != line_id:
            raise ValueError("该电表已绑定其他逻辑线路")
        return meter

    @classmethod
    def overview(cls, community_id=None):
        community_id = cls.resolve_community_id(community_id)
        lines = LogicalLine.query.filter_by(community_id=community_id).order_by(
            LogicalLine.code, LogicalLine.id
        ).all()
        unassigned = Meter.query.filter_by(
            community_id=community_id, is_active=True
        ).order_by(Meter.meter_no).all()
        return {
            "community_id": community_id,
            "lines": [line.to_dict(include_details=True) for line in lines],
            "available_meters": [
                {
                    "id": meter.id,
                    "meter_no": meter.meter_no,
                    "meter_type": meter.meter_type,
                    "location": meter.location,
                    "assigned_source": (
                        "supply_group"
                        if SupplyGroupMeter.query.filter_by(meter_id=meter.id).first()
                        else "standalone_line"
                        if LogicalLine.query.filter_by(
                            standalone_meter_id=meter.id
                        ).first()
                        else "unassigned"
                    ),
                }
                for meter in unassigned
            ],
            "definitions": {
                "line_source": "一条逻辑线路由一个供电组合或一块独立电表供电",
                "supply_group": "主供与备供服务同一批设备、瞬时互斥；保留物理表明细但按组合合计分析",
                "monthly_dual_positive": "月内主备表都有电量可能是中途切换，不能据此判断同时运行",
                "knowledge_loop": "每次现场排查应同步补全设备、运行方式、季节性和变更记录",
            },
        }

    @classmethod
    def create_line(cls, payload):
        community_id = cls.resolve_community_id(payload.get("community_id"))
        code = cls._required_text(payload, "code", "线路编码")
        name = cls._required_text(payload, "name", "线路名称")
        if LogicalLine.query.filter_by(community_id=community_id, code=code).first():
            raise ValueError("该小区已存在相同线路编码")
        meter = cls._validate_standalone_meter(
            payload.get("standalone_meter_id"), community_id
        )
        line = LogicalLine(
            community_id=community_id,
            code=code,
            name=name,
            standalone_meter_id=meter.id if meter else None,
            description=str(payload.get("description") or "").strip() or None,
            is_active=bool(payload.get("is_active", True)),
        )
        db.session.add(line)
        db.session.commit()
        return line

    @classmethod
    def update_line(cls, line_id, payload):
        line = cls._line(line_id)
        if "code" in payload:
            code = cls._required_text(payload, "code", "线路编码")
            duplicate = LogicalLine.query.filter(
                LogicalLine.community_id == line.community_id,
                LogicalLine.code == code,
                LogicalLine.id != line.id,
            ).first()
            if duplicate:
                raise ValueError("该小区已存在相同线路编码")
            line.code = code
        if "name" in payload:
            line.name = cls._required_text(payload, "name", "线路名称")
        if "standalone_meter_id" in payload:
            if line.supply_group and payload.get("standalone_meter_id") not in (None, ""):
                raise ValueError("已有供电组合的线路不能再绑定独立电表")
            meter = cls._validate_standalone_meter(
                payload.get("standalone_meter_id"), line.community_id, line.id
            )
            line.standalone_meter_id = meter.id if meter else None
        for field in ("description", "is_active"):
            if field in payload:
                setattr(
                    line,
                    field,
                    bool(payload[field])
                    if field == "is_active"
                    else str(payload.get(field) or "").strip() or None,
                )
        db.session.commit()
        return line

    @classmethod
    def _group_meters(cls, payload, community_id, group_id=None):
        raw = {
            "primary": payload.get("primary_meter_id"),
            "backup": payload.get("backup_meter_id"),
        }
        if any(value in (None, "") for value in raw.values()):
            raise ValueError("供电组合必须同时指定主供表和备供表")
        if int(raw["primary"]) == int(raw["backup"]):
            raise ValueError("主供表和备供表不能是同一块电表")
        meters = {}
        for role, meter_id in raw.items():
            meter = cls._meter(meter_id, community_id)
            membership = SupplyGroupMeter.query.filter_by(meter_id=meter.id).first()
            if membership and membership.supply_group_id != group_id:
                raise ValueError(f"{role} 电表已属于其他供电组合")
            standalone = LogicalLine.query.filter_by(
                standalone_meter_id=meter.id
            ).first()
            if standalone:
                raise ValueError(f"{role} 电表已作为独立线路电表")
            meters[role] = meter
        return meters

    @classmethod
    def create_supply_group(cls, payload):
        line = cls._line(payload.get("logical_line_id"))
        if line.supply_group:
            raise ValueError("该线路已经绑定供电组合")
        if line.standalone_meter_id:
            raise ValueError("请先解除线路的独立电表，再建立供电组合")
        if payload.get("mutual_exclusion", True) is not True:
            raise ValueError("当前试点只支持瞬时互斥的主备供电组合")
        meters = cls._group_meters(payload, line.community_id)
        code = str(payload.get("code") or f"SG-{line.code}").strip()
        if SupplyGroup.query.filter_by(community_id=line.community_id, code=code).first():
            raise ValueError("该小区已存在相同供电组合编码")
        group = SupplyGroup(
            community_id=line.community_id,
            logical_line_id=line.id,
            code=code,
            name=cls._required_text(payload, "name", "供电组合名称"),
            mutual_exclusion=True,
            description=str(payload.get("description") or "").strip() or None,
            is_active=bool(payload.get("is_active", True)),
        )
        db.session.add(group)
        db.session.flush()
        group.members.extend(
            SupplyGroupMeter(
                meter_id=meter.id,
                supply_role=role,
                notes=str(payload.get(f"{role}_notes") or "").strip() or None,
            )
            for role, meter in meters.items()
        )
        db.session.commit()
        return group

    @classmethod
    def update_supply_group(cls, group_id, payload):
        group = cls._group(group_id)
        if payload.get("mutual_exclusion") is False:
            raise ValueError("当前试点只支持瞬时互斥的主备供电组合")
        if "code" in payload:
            code = cls._required_text(payload, "code", "供电组合编码")
            duplicate = SupplyGroup.query.filter(
                SupplyGroup.community_id == group.community_id,
                SupplyGroup.code == code,
                SupplyGroup.id != group.id,
            ).first()
            if duplicate:
                raise ValueError("该小区已存在相同供电组合编码")
            group.code = code
        if "name" in payload:
            group.name = cls._required_text(payload, "name", "供电组合名称")
        if "description" in payload:
            group.description = str(payload.get("description") or "").strip() or None
        if "is_active" in payload:
            group.is_active = bool(payload.get("is_active"))
        if "primary_meter_id" in payload or "backup_meter_id" in payload:
            existing = {item.supply_role: item.meter_id for item in group.members}
            merged = {
                **payload,
                "primary_meter_id": payload.get(
                    "primary_meter_id", existing.get("primary")
                ),
                "backup_meter_id": payload.get(
                    "backup_meter_id", existing.get("backup")
                ),
            }
            meters = cls._group_meters(merged, group.community_id, group.id)
            group.members[:] = []
            db.session.flush()
            group.members.extend(
                SupplyGroupMeter(
                    meter_id=meter.id,
                    supply_role=role,
                    notes=str(payload.get(f"{role}_notes") or "").strip() or None,
                )
                for role, meter in meters.items()
            )
        db.session.commit()
        return group

    @classmethod
    def create_equipment(cls, payload):
        line = cls._line(payload.get("logical_line_id"))
        try:
            quantity = float(payload.get("quantity", 1))
        except (TypeError, ValueError) as error:
            raise ValueError("设备数量必须是数字") from error
        if quantity <= 0:
            raise ValueError("设备数量必须大于0")
        status = str(payload.get("status") or "active").strip()
        if status not in cls.EQUIPMENT_STATUSES:
            raise ValueError("设备状态无效")
        actor = AccessControlService.actor_name(payload)
        equipment = LineEquipment(
            logical_line_id=line.id,
            name=cls._required_text(payload, "name", "设备名称"),
            equipment_type=cls._required_text(payload, "equipment_type", "设备类型"),
            quantity=quantity,
            unit=str(payload.get("unit") or "台").strip() or "台",
            seasonal_pattern=str(payload.get("seasonal_pattern") or "").strip() or None,
            operating_mode=str(payload.get("operating_mode") or "").strip() or None,
            status=status,
            notes=str(payload.get("notes") or "").strip() or None,
        )
        db.session.add(equipment)
        db.session.flush()
        db.session.add(EquipmentChange(
            equipment_id=equipment.id,
            effective_date=cls._date(payload.get("effective_date") or date.today()),
            change_type="建档",
            details=str(payload.get("change_details") or "现场知识首次建档").strip(),
            actor=actor,
        ))
        db.session.commit()
        return equipment

    @classmethod
    def update_equipment(cls, equipment_id, payload):
        equipment = cls._equipment(equipment_id)
        changed = []
        for field, label in (
            ("name", "设备名称"),
            ("equipment_type", "设备类型"),
            ("unit", "单位"),
            ("seasonal_pattern", "季节性"),
            ("operating_mode", "运行方式"),
            ("notes", "备注"),
        ):
            if field in payload:
                value = str(payload.get(field) or "").strip() or None
                if field in {"name", "equipment_type", "unit"} and not value:
                    raise ValueError(f"{label}不能为空")
                if getattr(equipment, field) != value:
                    setattr(equipment, field, value)
                    changed.append(label)
        if "quantity" in payload:
            try:
                quantity = float(payload["quantity"])
            except (TypeError, ValueError) as error:
                raise ValueError("设备数量必须是数字") from error
            if quantity <= 0:
                raise ValueError("设备数量必须大于0")
            if equipment.quantity != quantity:
                equipment.quantity = quantity
                changed.append("数量")
        if "status" in payload:
            status = str(payload.get("status") or "").strip()
            if status not in cls.EQUIPMENT_STATUSES:
                raise ValueError("设备状态无效")
            if equipment.status != status:
                equipment.status = status
                changed.append("状态")
        if not changed:
            return equipment
        details = str(payload.get("change_details") or "").strip()
        if not details:
            raise ValueError("修改设备信息时必须填写变更说明")
        db.session.add(EquipmentChange(
            equipment_id=equipment.id,
            effective_date=cls._date(payload.get("effective_date") or date.today()),
            change_type=str(payload.get("change_type") or "现场信息更新").strip(),
            details=f"{details}（字段：{'、'.join(changed)}）",
            actor=AccessControlService.actor_name(payload),
            anomaly_event_id=cls._validate_anomaly(
                payload.get("anomaly_event_id"), equipment.line.community_id
            ),
        ))
        db.session.commit()
        return equipment

    @staticmethod
    def _validate_anomaly(anomaly_event_id, community_id):
        if anomaly_event_id in (None, ""):
            return None
        event = db.session.get(AnomalyEvent, int(anomaly_event_id))
        if not event:
            raise ValueError("关联异常事件不存在")
        if event.meter.community_id != community_id:
            raise ValueError("异常事件必须属于设备所在小区")
        return event.id

    @classmethod
    def add_equipment_change(cls, equipment_id, payload):
        equipment = cls._equipment(equipment_id)
        change = EquipmentChange(
            equipment_id=equipment.id,
            effective_date=cls._date(payload.get("effective_date") or date.today()),
            change_type=cls._required_text(payload, "change_type", "变更类型"),
            details=cls._required_text(payload, "details", "变更说明"),
            actor=AccessControlService.actor_name(payload),
            anomaly_event_id=cls._validate_anomaly(
                payload.get("anomaly_event_id"), equipment.line.community_id
            ),
        )
        db.session.add(change)
        db.session.commit()
        return change

    @classmethod
    def record_switch(cls, payload):
        group = cls._group(payload.get("supply_group_id"))
        member_ids = {item.meter_id for item in group.members}
        try:
            from_meter_id = int(payload.get("from_meter_id"))
            to_meter_id = int(payload.get("to_meter_id"))
        except (TypeError, ValueError) as error:
            raise ValueError("必须选择切换前和切换后的电表") from error
        if from_meter_id == to_meter_id:
            raise ValueError("切换前后电表不能相同")
        if {from_meter_id, to_meter_id} - member_ids:
            raise ValueError("切换前后电表必须属于同一供电组合")
        event = SupplySwitchEvent(
            supply_group_id=group.id,
            switched_at=cls._datetime(payload.get("switched_at")),
            from_meter_id=from_meter_id,
            to_meter_id=to_meter_id,
            reason=cls._required_text(payload, "reason", "切换原因"),
            evidence_reference=str(
                payload.get("evidence_reference") or ""
            ).strip() or None,
            actor=AccessControlService.actor_name(payload),
        )
        db.session.add(event)
        db.session.commit()
        return event
