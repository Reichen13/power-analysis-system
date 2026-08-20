"""Cost-first analysis endpoints for the single-community pilot."""

from flask import Blueprint, jsonify, request

from app.services.pilot_analysis_service import PilotAnalysisService


bp = Blueprint("pilot_analysis", __name__, url_prefix="/api/pilot-analysis")


@bp.route("/cost-variance", methods=["GET"])
def cost_variance():
    try:
        result = PilotAnalysisService.build(
            community_id=request.args.get("community_id", type=int),
            record_month=request.args.get("record_month"),
        )
    except PermissionError as error:
        return jsonify({"success": False, "message": str(error)}), 403
    except (TypeError, ValueError) as error:
        return jsonify({"success": False, "message": str(error)}), 400
    return jsonify(result)
