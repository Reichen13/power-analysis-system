"""Local session authentication, users and redacted audit metadata."""

import secrets
from datetime import datetime

from flask import Blueprint, current_app, g, jsonify, request, session

from app import db
from app.models import AuditLog, Community, User, UserCommunityAccess


bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _require_admin():
    user = getattr(g, "current_user", None)
    if not user or user.role != "admin":
        return jsonify({"success": False, "message": "该操作仅管理员可执行"}), 403
    return None


def _validate_community_ids(raw_ids, role):
    if raw_ids is None:
        raw_ids = []
    if not isinstance(raw_ids, list):
        raise ValueError("community_ids 必须是小区ID数组")
    try:
        community_ids = sorted({int(item) for item in raw_ids})
    except (TypeError, ValueError) as error:
        raise ValueError("小区ID无效") from error
    if role == "project_manager" and len(community_ids) != 1:
        raise ValueError("单小区试点中，项目经理必须且只能分配一个小区")
    found = {
        item.id for item in Community.query.filter(Community.id.in_(community_ids)).all()
    } if community_ids else set()
    if found != set(community_ids):
        raise ValueError("包含不存在的小区")
    return community_ids


def _replace_community_assignments(user, community_ids):
    user.community_assignments[:] = [
        UserCommunityAccess(community_id=community_id)
        for community_id in community_ids
    ]


@bp.route("/login", methods=["POST"])
def login():
    payload = request.get_json(silent=True) or {}
    username = str(payload.get("username") or "").strip()
    password = payload.get("password") or ""
    user = User.query.filter_by(username=username).first()
    if not user or not user.is_active or not user.check_password(password):
        return jsonify({"success": False, "message": "用户名或密码错误"}), 401

    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    session["csrf_token"] = secrets.token_urlsafe(32)
    if not current_app.config.get("PUBLIC_DEMO_MODE"):
        user.last_login_at = datetime.now()
        db.session.commit()
    g.current_user = user
    return jsonify({
        "success": True,
        "message": "登录成功",
        "data": {
            "user": user.to_dict(),
            "csrf_token": session["csrf_token"],
            "auth_required": current_app.config.get("AUTH_REQUIRED", False),
        },
    })


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"success": True, "message": "已退出登录"})


@bp.route("/me", methods=["GET"])
def current_user():
    if not current_app.config.get("AUTH_REQUIRED"):
        return jsonify({
            "success": True,
            "data": {"authenticated": False, "auth_required": False, "user": None},
        })
    user = getattr(g, "current_user", None)
    return jsonify({
        "success": True,
        "data": {
            "authenticated": bool(user),
            "auth_required": True,
            "user": user.to_dict() if user else None,
        },
    })


@bp.route("/users", methods=["GET"])
def list_users():
    denied = _require_admin()
    if denied:
        return denied
    return jsonify({
        "success": True,
        "data": [user.to_dict() for user in User.query.order_by(User.username).all()],
    })


@bp.route("/users", methods=["POST"])
def create_user():
    denied = _require_admin()
    if denied:
        return denied
    payload = request.get_json(silent=True) or {}
    username = str(payload.get("username") or "").strip()
    display_name = str(payload.get("display_name") or username).strip()
    role = str(payload.get("role") or "viewer").strip()
    if not username:
        return jsonify({"success": False, "message": "用户名不能为空"}), 400
    if role not in User.VALID_ROLES:
        return jsonify({"success": False, "message": "角色无效"}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({"success": False, "message": "用户名已存在"}), 409
    try:
        community_ids = _validate_community_ids(payload.get("community_ids"), role)
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 400
    user = User(username=username, display_name=display_name, role=role, is_active=True)
    try:
        user.set_password(payload.get("password"))
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 400
    db.session.add(user)
    _replace_community_assignments(user, community_ids)
    db.session.commit()
    return jsonify({"success": True, "message": "用户已创建", "data": user.to_dict()}), 201


@bp.route("/users/<int:user_id>", methods=["PATCH"])
def update_user(user_id):
    denied = _require_admin()
    if denied:
        return denied
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"success": False, "message": "用户不存在"}), 404
    payload = request.get_json(silent=True) or {}
    if "display_name" in payload:
        user.display_name = str(payload.get("display_name") or "").strip() or user.username
    requested_role = user.role
    if "role" in payload:
        if payload["role"] not in User.VALID_ROLES:
            return jsonify({"success": False, "message": "角色无效"}), 400
        requested_role = payload["role"]
    current_community_ids = [item.community_id for item in user.community_assignments]
    try:
        community_ids = _validate_community_ids(
            payload.get("community_ids", current_community_ids), requested_role
        )
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 400
    user.role = requested_role
    _replace_community_assignments(user, community_ids)
    if "is_active" in payload:
        if user.id == g.current_user.id and not payload["is_active"]:
            return jsonify({"success": False, "message": "不能停用当前登录账号"}), 400
        user.is_active = bool(payload["is_active"])
    if payload.get("password"):
        try:
            user.set_password(payload["password"])
        except ValueError as error:
            return jsonify({"success": False, "message": str(error)}), 400
    db.session.commit()
    return jsonify({"success": True, "message": "用户已更新", "data": user.to_dict()})


@bp.route("/audit-logs", methods=["GET"])
def list_audit_logs():
    denied = _require_admin()
    if denied:
        return denied
    page = request.args.get("page", 1, type=int)
    page_size = min(max(request.args.get("page_size", 50, type=int), 1), 200)
    query = AuditLog.query
    if request.args.get("username"):
        query = query.filter_by(username=request.args["username"])
    if request.args.get("method"):
        query = query.filter_by(method=request.args["method"].upper())
    result = query.order_by(AuditLog.created_at.desc()).paginate(
        page=page, per_page=page_size, error_out=False
    )
    return jsonify({
        "success": True,
        "data": [item.to_dict() for item in result.items],
        "pagination": {
            "page": result.page,
            "page_size": result.per_page,
            "total": result.total,
            "total_pages": result.pages,
        },
        "privacy_boundary": "审计日志仅保存操作者、接口、资源ID和结果，不保存上传行或业务明细",
    })
