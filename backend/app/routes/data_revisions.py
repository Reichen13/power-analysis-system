"""API for controlled corrections and their immutable audit trail."""

from flask import Blueprint, g, jsonify, request

from app.services.data_revision_service import DataRevisionService


bp = Blueprint("data_revisions", __name__, url_prefix="/api/data-revisions")


def _actor(payload):
    current_user = getattr(g, "current_user", None)
    return current_user.username if current_user else payload.get("actor")


@bp.route("/power-records/<int:record_id>", methods=["POST"])
def correct_power_record(record_id):
    payload = request.get_json(silent=True) or {}
    result, status_code = DataRevisionService.correct_power_record(
        record_id,
        payload.get("changes"),
        _actor(payload),
        payload.get("reason"),
        payload.get("evidence_reference"),
    )
    return jsonify(result), status_code


@bp.route("/income-records/<int:record_id>", methods=["POST"])
def correct_income_record(record_id):
    payload = request.get_json(silent=True) or {}
    result, status_code = DataRevisionService.correct_income_record(
        record_id,
        payload.get("changes"),
        _actor(payload),
        payload.get("reason"),
    )
    return jsonify(result), status_code


@bp.route("/<resource_type>/<int:resource_id>", methods=["GET"])
def list_revisions(resource_type, resource_id):
    result, status_code = DataRevisionService.list_revisions(resource_type, resource_id)
    return jsonify(result), status_code
