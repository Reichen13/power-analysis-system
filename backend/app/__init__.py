from flask import Flask, jsonify, g, request, session
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from config import Config
import ipaddress
import traceback
import secrets
import uuid

db = SQLAlchemy()

def create_app(config_class=Config):
    """应用工厂函数"""
    app = Flask(__name__)
    app.config.from_object(config_class)

    configured_host = str(app.config.get('APP_HOST') or '127.0.0.1').strip().lower()
    normalized_host = configured_host.strip('[]')
    try:
        is_loopback_host = ipaddress.ip_address(normalized_host).is_loopback
    except ValueError:
        is_loopback_host = normalized_host == 'localhost'
    if not is_loopback_host and not app.config.get('AUTH_REQUIRED'):
        raise RuntimeError(
            '非本机监听必须启用 AUTH_REQUIRED；未认证服务只能绑定 127.0.0.1、::1 或 localhost'
        )

    if app.config.get('APP_ENV') == 'production':
        production_errors = []
        if not app.config.get('AUTH_REQUIRED'):
            production_errors.append('AUTH_REQUIRED 必须为 true')
        if app.config.get('SECRET_KEY') == 'dev-secret-key-change-in-production' or len(app.config.get('SECRET_KEY', '')) < 32:
            production_errors.append('SECRET_KEY 必须使用至少32字符的独立随机值')
        if app.config.get('RETURN_ERROR_DETAILS'):
            production_errors.append('RETURN_ERROR_DETAILS 必须为 false')
        if not app.config.get('SESSION_COOKIE_SECURE'):
            production_errors.append('SESSION_COOKIE_SECURE 必须为 true（HTTPS）')
        if app.config.get('AUTO_CREATE_SCHEMA'):
            production_errors.append('AUTO_CREATE_SCHEMA 必须为 false，生产库只能运行显式迁移')
        if app.config.get('ALLOW_DESTRUCTIVE_OPERATIONS'):
            production_errors.append('ALLOW_DESTRUCTIVE_OPERATIONS 必须为 false，删除只能由管理员权限控制')
        if production_errors:
            raise RuntimeError('生产配置不安全: ' + '；'.join(production_errors))

    # 初始化扩展
    db.init_app(app)
    CORS(
        app,
        origins=app.config.get('CORS_ORIGINS', []),
        supports_credentials=True,
    )

    # 注册蓝图
    from app.routes import main, meter, community, analysis, income, treatment, cost_analysis, report, data_management, anomaly_events, auth, operations_dashboard, data_revisions, field_knowledge, pilot_analysis, recovery_ledger
    app.register_blueprint(main.bp)
    app.register_blueprint(meter.bp, url_prefix='/api/meter')
    app.register_blueprint(community.bp, url_prefix='/api/community')
    app.register_blueprint(analysis.bp, url_prefix='/api/analysis')
    app.register_blueprint(income.bp, url_prefix='/api/income')
    app.register_blueprint(treatment.bp)
    app.register_blueprint(treatment.templates_bp)
    app.register_blueprint(cost_analysis.bp)
    app.register_blueprint(report.bp)
    app.register_blueprint(data_management.bp)
    app.register_blueprint(anomaly_events.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(operations_dashboard.bp)
    app.register_blueprint(data_revisions.bp)
    app.register_blueprint(field_knowledge.bp)
    app.register_blueprint(pilot_analysis.bp)
    app.register_blueprint(recovery_ledger.bp)

    @app.before_request
    def enforce_local_access_control():
        """Require local sessions in secured deployments and enforce broad RBAC."""
        g.request_id = str(uuid.uuid4())
        if not app.config.get('AUTH_REQUIRED'):
            destructive = (
                request.method == 'DELETE'
                or request.path.startswith('/api/data-management')
            )
            if destructive and not app.config.get('ALLOW_DESTRUCTIVE_OPERATIONS'):
                return jsonify({
                    'success': False,
                    'message': '未启用登录时默认禁止删除；请启用账号权限，或在受控本机临时明确开启删除开关',
                }), 403
            return None
        if request.path in {'/', '/health', '/api/auth/login'}:
            return None

        from app.models import User

        user_id = session.get('user_id')
        user = db.session.get(User, user_id) if user_id else None
        if not user or not user.is_active:
            session.clear()
            return jsonify({'success': False, 'message': '请先登录'}), 401
        g.current_user = user

        if (
            app.config.get('PUBLIC_DEMO_MODE')
            and request.method in {'POST', 'PUT', 'PATCH', 'DELETE'}
            and request.path != '/api/auth/logout'
        ):
            return jsonify({
                'success': False,
                'message': '公开虚构演示环境为只读模式；不能上传、改账、删数或改变排查状态',
            }), 403

        if request.path.startswith('/api/data-management') and user.role != 'admin':
            return jsonify({
                'success': False,
                'message': '数据管理统计与历史清理入口仅管理员可访问',
            }), 403

        if user.role == 'project_manager' and request.path.startswith('/api/'):
            readable_prefixes = (
                '/api/auth',
                '/api/community',
                '/api/meter',
                '/api/field-knowledge',
                '/api/anomaly-events',
                '/api/pilot-analysis',
                '/api/recovery-ledger',
                '/api/operations-dashboard',
            )
            if request.method in {'GET', 'HEAD', 'OPTIONS'} and not request.path.startswith(readable_prefixes):
                return jsonify({
                    'success': False,
                    'message': '项目经理入口仅开放获授权小区的线路、设备、主备切换、排查和试点分析',
                }), 403

        if request.method in {'POST', 'PUT', 'PATCH', 'DELETE'}:
            csrf_token = request.headers.get('X-CSRF-Token', '')
            expected_token = session.get('csrf_token', '')
            if not expected_token or not secrets.compare_digest(csrf_token, expected_token):
                return jsonify({'success': False, 'message': '安全令牌失效，请重新登录'}), 403
            if user.role == 'viewer' and request.path != '/api/auth/logout':
                return jsonify({'success': False, 'message': '只读角色不能修改数据'}), 403
            if user.role == 'project_manager':
                field_write = request.path.startswith('/api/field-knowledge')
                event_transition = (
                    request.path.startswith('/api/anomaly-events/')
                    and request.path.endswith('/transition')
                )
                session_write = request.path == '/api/auth/logout'
                if request.method == 'DELETE' or not (
                    field_write or event_transition or session_write
                ):
                    return jsonify({
                        'success': False,
                        'message': '项目经理只能维护获授权小区的现场知识、主备切换和排查过程；不能改账、删数或执行管理操作',
                    }), 403
            admin_only_path = request.method == 'DELETE' or request.path.startswith('/api/data-management')
            if admin_only_path and user.role != 'admin':
                return jsonify({'success': False, 'message': '该操作仅管理员可执行'}), 403
        return None

    @app.after_request
    def add_request_id_and_audit(response):
        response.headers['X-Request-ID'] = getattr(g, 'request_id', '')
        if (
            app.config.get('AUTH_REQUIRED')
            and not app.config.get('PUBLIC_DEMO_MODE')
            and request.method in {'POST', 'PUT', 'PATCH', 'DELETE'}
            and hasattr(g, 'current_user')
        ):
            try:
                from app.models import AuditLog

                resource_id = None
                if request.view_args:
                    resource_id = next(
                        (str(value) for key, value in request.view_args.items() if key.endswith('_id')),
                        None,
                    )
                db.session.add(AuditLog(
                    request_id=g.request_id,
                    user_id=g.current_user.id,
                    username=g.current_user.username,
                    role=g.current_user.role,
                    method=request.method,
                    path=request.path[:255],
                    endpoint=request.endpoint,
                    status_code=response.status_code,
                    resource_id=resource_id,
                ))
                db.session.commit()
            except Exception:
                db.session.rollback()
                app.logger.exception('Failed to write audit log')
        # Some legacy routes catch exceptions themselves. Apply one final 5xx
        # boundary so database paths, SQL text and internal exception details
        # cannot leak even when those routes build their own JSON response.
        if (
            response.status_code >= 500
            and response.is_json
            and not app.config.get('RETURN_ERROR_DETAILS')
        ):
            payload = response.get_json(silent=True) or {}
            payload['success'] = False
            payload['message'] = '服务器内部错误，请联系管理员'
            payload.pop('detail', None)
            response.set_data(app.json.dumps(payload))
            response.content_type = 'application/json'
        return response

    # ── 全局错误处理器 ──────────────────────────────────────
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({'success': False, 'message': f'接口不存在: {e}'}), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        return jsonify({'success': False, 'message': f'请求方法不允许: {e}'}), 405

    @app.errorhandler(Exception)
    def handle_exception(e):
        """捕获所有未处理异常，统一返回 JSON，避免前端收到 HTML 错误页"""
        app.logger.error(f'Unhandled Exception: {e}\n{traceback.format_exc()}')
        payload = {
            'success': False,
            'message': '服务器内部错误，请联系管理员'
        }
        if app.config.get('RETURN_ERROR_DETAILS'):
            payload['detail'] = str(e)
        return jsonify(payload), 500
    # ─────────────────────────────────────────────────────────

    # 创建数据库表
    if app.config.get('AUTO_CREATE_SCHEMA'):
        with app.app_context():
            db.create_all()

    return app
