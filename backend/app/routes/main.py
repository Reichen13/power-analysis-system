from flask import Blueprint, current_app
from sqlalchemy import text

from app import db

bp = Blueprint('main', __name__)

@bp.route('/')
def index():
    return {'message': '电耗分析系统 API', 'version': '1.0.0'}

@bp.route('/health')
def health():
    try:
        db.session.execute(text('SELECT 1'))
        database_status = 'ok'
    except Exception:
        db.session.rollback()
        database_status = 'unavailable'
    status = 'ok' if database_status == 'ok' else 'degraded'
    return {
        'status': status,
        'database': database_status,
        'auth_required': bool(current_app.config.get('AUTH_REQUIRED')),
        'public_demo_read_only': bool(current_app.config.get('PUBLIC_DEMO_MODE')),
        'environment': current_app.config.get('APP_ENV', 'development'),
    }, 200 if status == 'ok' else 503
