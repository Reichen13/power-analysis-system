"""Field knowledge APIs for the scoped project-manager workflow."""

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from app import db
from app.services.field_knowledge_service import FieldKnowledgeService


bp = Blueprint("field_knowledge", __name__, url_prefix="/api/field-knowledge")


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
        return jsonify({"success": False, "message": "数据冲突，请检查编码或绑定关系"}), 409


@bp.route("/overview", methods=["GET"])
def overview():
    return _run(
        lambda: FieldKnowledgeService.overview(
            request.args.get("community_id", type=int)
        )
    )

@bp.route("/lines", methods=["POST"])
def create_line():
    return _run(
        lambda: FieldKnowledgeService.create_line(
            request.get_json(silent=True) or {}
        ).to_dict(True),
        created=True,
    )


@bp.route("/lines/<int:line_id>", methods=["PATCH"])
def update_line(line_id):
    return _run(
        lambda: FieldKnowledgeService.update_line(
            line_id, request.get_json(silent=True) or {}
        ).to_dict(True)
    )


@bp.route("/supply-groups", methods=["POST"])
def create_supply_group():
    return _run(
        lambda: FieldKnowledgeService.create_supply_group(
            request.get_json(silent=True) or {}
        ).to_dict(),
        created=True,
    )


@bp.route("/supply-groups/<int:group_id>", methods=["PATCH"])
def update_supply_group(group_id):
    return _run(
        lambda: FieldKnowledgeService.update_supply_group(
            group_id, request.get_json(silent=True) or {}
        ).to_dict()
    )


@bp.route("/equipment", methods=["POST"])
def create_equipment():
    return _run(
        lambda: FieldKnowledgeService.create_equipment(
            request.get_json(silent=True) or {}
        ).to_dict(include_changes=True),
        created=True,
    )


@bp.route("/equipment/<int:equipment_id>", methods=["PATCH"])
def update_equipment(equipment_id):
    return _run(
        lambda: FieldKnowledgeService.update_equipment(
            equipment_id, request.get_json(silent=True) or {}
        ).to_dict(include_changes=True)
    )


@bp.route("/equipment/<int:equipment_id>/changes", methods=["POST"])
def add_equipment_change(equipment_id):
    return _run(
        lambda: FieldKnowledgeService.add_equipment_change(
            equipment_id, request.get_json(silent=True) or {}
        ).to_dict(),
        created=True,
    )


@bp.route("/switch-events", methods=["POST"])
def record_switch():
    return _run(
        lambda: FieldKnowledgeService.record_switch(
            request.get_json(silent=True) or {}
        ).to_dict(),
        created=True,
    )
