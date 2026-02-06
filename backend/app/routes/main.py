from flask import Blueprint

bp = Blueprint('main', __name__)

@bp.route('/')
def index():
    return {'message': '电耗分析系统 API', 'version': '1.0.0'}

@bp.route('/health')
def health():
    return {'status': 'ok'}
