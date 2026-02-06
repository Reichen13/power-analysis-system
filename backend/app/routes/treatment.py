"""
异常处理工作流API路由
"""

from flask import Blueprint, request, jsonify
from app.services.treatment_service import AnomalyTreatmentService, TreatmentTemplateService

bp = Blueprint('treatment', __name__, url_prefix='/api/anomaly-treatments')


@bp.route('', methods=['POST'])
def create_treatment():
    """创建异常处理记录"""
    data = request.get_json()

    result = AnomalyTreatmentService.create_treatment(data)

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@bp.route('/<int:treatment_id>', methods=['PUT'])
def update_treatment(treatment_id):
    """更新异常处理记录"""
    data = request.get_json()

    result = AnomalyTreatmentService.update_treatment(treatment_id, data)

    if not result['success']:
        return jsonify(result), 404 if '不存在' in result['message'] else 400

    return jsonify(result)


@bp.route('/<int:treatment_id>', methods=['GET'])
def get_treatment(treatment_id):
    """获取异常处理记录详情"""
    result = AnomalyTreatmentService.get_treatment(treatment_id)

    if not result['success']:
        return jsonify(result), 404

    return jsonify(result)


@bp.route('', methods=['GET'])
def list_treatments():
    """查询异常处理记录列表"""
    # 获取筛选条件
    filters = {}

    if request.args.get('status'):
        filters['status'] = request.args.get('status')

    if request.args.get('priority'):
        filters['priority'] = request.args.get('priority')

    if request.args.get('assigned_to'):
        filters['assigned_to'] = request.args.get('assigned_to')

    if request.args.get('meter_id'):
        filters['meter_id'] = int(request.args.get('meter_id'))

    if request.args.get('anomaly_type'):
        filters['anomaly_type'] = request.args.get('anomaly_type')

    if request.args.get('start_date'):
        filters['start_date'] = request.args.get('start_date')

    if request.args.get('end_date'):
        filters['end_date'] = request.args.get('end_date')

    # 获取分页参数
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 50, type=int)

    result = AnomalyTreatmentService.list_treatments(filters, page, page_size)

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@bp.route('/statistics', methods=['GET'])
def get_statistics():
    """获取异常处理统计数据"""
    filters = {}

    if request.args.get('start_date'):
        filters['start_date'] = request.args.get('start_date')

    if request.args.get('end_date'):
        filters['end_date'] = request.args.get('end_date')

    result = AnomalyTreatmentService.get_statistics(filters)

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@bp.route('/<int:treatment_id>/verify', methods=['POST'])
def verify_treatment(treatment_id):
    """验证整改效果"""
    data = request.get_json()

    result = AnomalyTreatmentService.verify_treatment(treatment_id, data)

    if not result['success']:
        return jsonify(result), 404 if '不存在' in result['message'] else 400

    return jsonify(result)


@bp.route('/<int:treatment_id>', methods=['DELETE'])
def delete_treatment(treatment_id):
    """删除异常处理记录"""
    from app import db
    from app.models import AnomalyTreatment

    treatment = AnomalyTreatment.query.get(treatment_id)
    if not treatment:
        return jsonify({'success': False, 'message': '处理记录不存在'}), 404

    try:
        db.session.delete(treatment)
        db.session.commit()
        return jsonify({'success': True, 'message': '删除成功'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'删除失败: {str(e)}'}), 500


# 整改措施模板API
templates_bp = Blueprint('treatment_templates', __name__, url_prefix='/api/treatment-templates')


@templates_bp.route('', methods=['GET'])
def list_templates():
    """查询整改措施模板列表"""
    filters = {}

    if request.args.get('category'):
        filters['category'] = request.args.get('category')

    if request.args.get('anomaly_type'):
        filters['anomaly_type'] = request.args.get('anomaly_type')

    result = TreatmentTemplateService.list_templates(filters)

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@templates_bp.route('', methods=['POST'])
def create_template():
    """创建整改措施模板"""
    data = request.get_json()

    result = TreatmentTemplateService.create_template(data)

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)
