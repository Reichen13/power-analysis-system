"""Normalized recovery ledger APIs (users, readings, receivables and payments)."""

import json

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy.exc import IntegrityError

from app import db
from app.services.recovery_ledger_import_workflow import RecoveryLedgerImportWorkflow
from app.services.recovery_ledger_service import RecoveryLedgerService
from app.utils.downloads import send_xlsx


bp = Blueprint("recovery_ledger", __name__, url_prefix="/api/recovery-ledger")


def _project_manager_forbidden():
    user = getattr(g, "current_user", None)
    if user and user.role == "project_manager":
        return jsonify({
            "success": False,
            "message": "项目经理入口不开放用户抄表、应收或回款导入",
        }), 403
    return None


def _run(action, created=False):
    try:
        data = action()
        return jsonify({"success": True, "data": data}), 201 if created else 200
    except PermissionError as error:
        db.session.rollback()
        return jsonify({"success": False, "message": str(error)}), 403
    except (TypeError, ValueError) as error:
        db.session.rollback()
        return jsonify({"success": False, "message": str(error)}), 400
    except IntegrityError:
        db.session.rollback()
        return jsonify({"success": False, "message": "数据冲突或重复登记"}), 409


@bp.route("/overview", methods=["GET"])
def overview():
    def build():
        data = RecoveryLedgerService.overview(
            community_id=request.args.get("community_id", type=int),
            record_month=request.args.get("record_month"),
        )
        if getattr(g, "current_user", None) and g.current_user.role == "project_manager":
            for item in data.get("settlement_meters", []):
                item["customers"] = []
            data["access_scope"] = "项目经理仅查看小区汇总，不返回用户、应收或回款明细"
        return data
    return _run(build)


@bp.route("/customers", methods=["GET"])
def list_customers():
    denied = _project_manager_forbidden()
    if denied:
        return denied
    return _run(lambda: RecoveryLedgerService.list_customers(
        request.args.get("community_id", type=int)
    ))


@bp.route("/customers", methods=["POST"])
def create_customer():
    return _run(
        lambda: RecoveryLedgerService.create_customer(
            request.get_json(silent=True) or {}
        ).to_dict(include_details=True),
        created=True,
    )


@bp.route("/customers/<int:customer_id>/meters", methods=["POST"])
def add_customer_meter(customer_id):
    return _run(
        lambda: RecoveryLedgerService.add_customer_meter(
            customer_id, request.get_json(silent=True) or {}
        ).to_dict(),
        created=True,
    )


@bp.route("/readings", methods=["POST"])
def add_reading():
    return _run(
        lambda: RecoveryLedgerService.add_reading(
            request.get_json(silent=True) or {}
        ).to_dict(),
        created=True,
    )


@bp.route("/receivables", methods=["POST"])
def add_receivable():
    return _run(
        lambda: RecoveryLedgerService.add_receivable(
            request.get_json(silent=True) or {}
        ).to_dict(True),
        created=True,
    )


@bp.route("/receivables/<int:receivable_id>/payments", methods=["POST"])
def add_payment(receivable_id):
    return _run(
        lambda: RecoveryLedgerService.add_payment(
            receivable_id, request.get_json(silent=True) or {}
        ).to_dict(),
        created=True,
    )


@bp.route("/payments/<int:payment_id>/reverse", methods=["POST"])
def reverse_payment(payment_id):
    return _run(
        lambda: RecoveryLedgerService.reverse_payment(
            payment_id, request.get_json(silent=True) or {}
        ).to_dict(),
    )


@bp.route("/import/template", methods=["GET"])
def download_import_template():
    denied = _project_manager_forbidden()
    if denied:
        return denied
    return send_xlsx(
        RecoveryLedgerImportWorkflow.export_template_to_bytes(),
        ascii_name="customer-meter-reading-payment-template.xlsx",
        display_name="用户月度抄表与回款导入模板.xlsx",
    )


@bp.route("/import/preview", methods=["POST"])
def preview_import():
    file = request.files.get("file")
    if file is None or not file.filename:
        return jsonify({"success": False, "message": "请选择要预览的表格文件"}), 400
    try:
        mapping = json.loads(request.form.get("mapping", "{}"))
        if not isinstance(mapping, dict):
            raise ValueError
    except (TypeError, ValueError, json.JSONDecodeError):
        return jsonify({"success": False, "message": "字段映射格式无效"}), 400
    payload, status_code = RecoveryLedgerImportWorkflow.preview(
        file,
        request.form.get("community_name"),
        current_app.config["UPLOAD_FOLDER"],
        mapping=mapping or None,
        sheet_name=request.form.get("sheet_name") or None,
    )
    return jsonify(payload), status_code


@bp.route("/import/confirm", methods=["POST"])
def confirm_import():
    payload, status_code = RecoveryLedgerImportWorkflow.confirm(
        (request.get_json(silent=True) or {}).get("batch_id")
    )
    return jsonify(payload), status_code


@bp.route("/import/batches/<batch_id>", methods=["GET"])
def import_batch_status(batch_id):
    denied = _project_manager_forbidden()
    if denied:
        return denied
    payload, status_code = RecoveryLedgerImportWorkflow.batch_status(batch_id)
    return jsonify(payload), status_code
