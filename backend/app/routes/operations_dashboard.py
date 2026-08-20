"""Monthly operating overview endpoint."""

from flask import Blueprint, jsonify, request

from app.services.operations_dashboard_service import OperationsDashboardService
from app.services.access_control_service import AccessControlService


bp = Blueprint("operations_dashboard", __name__, url_prefix="/api/operations-dashboard")


@bp.route("", methods=["GET"])
def dashboard():
    community_id = request.args.get("community_id", type=int)
    if community_id and not AccessControlService.can_access_community(community_id):
        return jsonify({"success": False, "message": "无权访问该小区"}), 403
    try:
        result = OperationsDashboardService.build(
            record_month=request.args.get("record_month"),
            community_id=community_id,
        )
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "月份格式应为 YYYY-MM-DD"}), 400
    if not result.get("success"):
        return jsonify(result), 404
    return jsonify(result)
