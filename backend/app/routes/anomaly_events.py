"""API for explainable anomaly candidates and offline investigation workflow."""

from flask import Blueprint, g, jsonify, request

from app import db
from app.models import AnomalyEvent
from app.services.anomaly_event_service import AnomalyEventService
from app.services.access_control_service import AccessControlService
from app.services.data_revision_service import DataRevisionService


bp = Blueprint("anomaly_events", __name__, url_prefix="/api/anomaly-events")


@bp.route("/scan", methods=["POST"])
def scan_month():
    payload = request.get_json(silent=True) or {}
    if payload.get("community_id") and not AccessControlService.can_access_community(
        payload.get("community_id")
    ):
        return jsonify({"success": False, "message": "无权访问该小区"}), 403
    try:
        result = AnomalyEventService.scan(
            community_id=payload.get("community_id"),
            record_month=payload.get("record_month"),
        )
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "扫描月份格式应为 YYYY-MM-DD"}), 400
    if not result.get("success"):
        return jsonify(result), 400
    return jsonify(result)


@bp.route("", methods=["GET"])
def list_events():
    filters = {
        "community_id": request.args.get("community_id", type=int),
        "record_month": request.args.get("record_month"),
        "status": request.args.get("status"),
        "severity": request.args.get("severity"),
        "anomaly_type": request.args.get("anomaly_type"),
        "eligibility_status": request.args.get("eligibility_status"),
    }
    if filters["community_id"] and not AccessControlService.can_access_community(
        filters["community_id"]
    ):
        return jsonify({"success": False, "message": "无权访问该小区"}), 403
    filters["community_ids"] = AccessControlService.accessible_community_ids()
    try:
        result = AnomalyEventService.list_events(
            filters,
            page=request.args.get("page", 1, type=int),
            page_size=request.args.get("page_size", 50, type=int),
        )
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "筛选月份格式应为 YYYY-MM-DD"}), 400
    return jsonify(result)


@bp.route("/summary", methods=["GET"])
def event_summary():
    community_id = request.args.get("community_id", type=int)
    if community_id and not AccessControlService.can_access_community(community_id):
        return jsonify({"success": False, "message": "无权访问该小区"}), 403
    try:
        return jsonify(AnomalyEventService.summary(
            community_id=community_id,
            record_month=request.args.get("record_month"),
            community_ids=AccessControlService.accessible_community_ids(),
        ))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "筛选月份格式应为 YYYY-MM-DD"}), 400


@bp.route("/<int:event_id>", methods=["GET"])
def get_event(event_id):
    event = db.session.get(AnomalyEvent, event_id)
    if not event:
        return jsonify({"success": False, "message": "异常事件不存在"}), 404
    if not AccessControlService.can_access_community(event.meter.community_id):
        return jsonify({"success": False, "message": "无权访问该异常事件"}), 403
    data = event.to_dict(include_history=True)
    revisions, _ = DataRevisionService.list_revisions(
        "power_record", event.power_record_id
    )
    data["fact_revisions"] = revisions.get("data", [])
    return jsonify({"success": True, "data": data})


@bp.route("/<int:event_id>/transition", methods=["POST"])
def transition_event(event_id):
    payload = dict(request.get_json(silent=True) or {})
    current_user = getattr(g, "current_user", None)
    event = db.session.get(AnomalyEvent, event_id)
    if not event:
        return jsonify({"success": False, "message": "异常事件不存在"}), 404
    if not AccessControlService.can_access_community(event.meter.community_id):
        return jsonify({"success": False, "message": "无权访问该异常事件"}), 403
    if current_user and current_user.role == "project_manager" and payload.get("status") in {
        "dismissed", "closed"
    }:
        return jsonify({
            "success": False,
            "message": "项目经理可记录排查和复核过程，但无权驳回或最终关闭异常",
        }), 403
    if current_user:
        payload["actor"] = current_user.username
    try:
        result, status_code = AnomalyEventService.transition(event_id, payload)
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "日期或字段格式无效"}), 400
    return jsonify(result), status_code
