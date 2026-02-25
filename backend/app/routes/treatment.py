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

    # 超期筛选
    if request.args.get('overdue_filter'):
        filters['overdue_filter'] = request.args.get('overdue_filter')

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


@bp.route('/<int:treatment_id>/verify-effect', methods=['POST'])
def verify_treatment_effect(treatment_id):
    """
    效果量化验证

    请求体：
    {
        "post_treatment_consumption": 320,  # 整改后用电量
        "post_treatment_period": "2024-04至2024-06平均",  # 验证期间
        "unit_price": 0.8,  # 电价（可选，默认0.8）
        "verification_result": "整改效果良好",  # 验证结果描述
        "effectiveness_score": 4  # 效果评分1-5
    }
    """
    from app import db
    from app.models import AnomalyTreatment

    treatment = AnomalyTreatment.query.get(treatment_id)
    if not treatment:
        return jsonify({'success': False, 'message': '处理记录不存在'}), 404

    data = request.get_json()

    # 必填字段
    post_consumption = data.get('post_treatment_consumption')
    if post_consumption is None:
        return jsonify({'success': False, 'message': '缺少整改后用电量'}), 400

    # 计算效果指标
    unit_price = data.get('unit_price', 0.8)
    treatment.calculate_effect_metrics(post_consumption, unit_price)

    # 更新其他字段
    treatment.post_treatment_period = data.get('post_treatment_period')
    treatment.verification_result = data.get('verification_result')
    treatment.effectiveness_score = data.get('effectiveness_score')

    from datetime import date
    treatment.verification_date = date.today()

    # 如果效果评分>=3，自动更新状态为resolved
    if treatment.effectiveness_score and treatment.effectiveness_score >= 3:
        treatment.status = 'resolved'
        from datetime import datetime
        treatment.resolved_at = datetime.now()

    try:
        db.session.commit()
        return jsonify({
            'success': True,
            'message': '效果验证完成',
            'data': treatment.to_dict(),
            'effect_summary': {
                'consumption_reduction': float(treatment.consumption_reduction) if treatment.consumption_reduction else 0,
                'consumption_reduction_rate': float(treatment.consumption_reduction_rate) if treatment.consumption_reduction_rate else 0,
                'cost_savings_monthly': float(treatment.cost_savings_monthly) if treatment.cost_savings_monthly else 0,
                'cost_savings_annual': float(treatment.cost_savings_annual) if treatment.cost_savings_annual else 0,
                'payback_months': float(treatment.payback_months) if treatment.payback_months else None,
                'roi': float(treatment.roi) if treatment.roi else None
            }
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'保存失败: {str(e)}'}), 500


@bp.route('/overdue', methods=['GET'])
def get_overdue_treatments():
    """获取超期处理记录"""
    from app.models import AnomalyTreatment
    from datetime import date

    # 查询所有待处理和处理中的记录
    treatments = AnomalyTreatment.query.filter(
        AnomalyTreatment.status.in_(['pending', 'processing']),
        AnomalyTreatment.due_date.isnot(None),
        AnomalyTreatment.due_date < date.today()
    ).all()

    # 更新超期状态
    for t in treatments:
        t.calculate_overdue()

    return jsonify({
        'success': True,
        'count': len(treatments),
        'data': [t.to_dict() for t in treatments]
    })


@bp.route('/effect-summary', methods=['GET'])
def get_effect_summary():
    """获取整改效果汇总统计"""
    from app.models import AnomalyTreatment
    from sqlalchemy import func

    # 查询已验证效果的记录
    query = AnomalyTreatment.query.filter(
        AnomalyTreatment.consumption_reduction.isnot(None)
    )

    # 时间范围筛选
    if request.args.get('start_date'):
        query = query.filter(AnomalyTreatment.verification_date >= request.args.get('start_date'))
    if request.args.get('end_date'):
        query = query.filter(AnomalyTreatment.verification_date <= request.args.get('end_date'))

    treatments = query.all()

    if not treatments:
        return jsonify({
            'success': True,
            'message': '暂无已验证效果的记录',
            'summary': {
                'total_count': 0,
                'total_consumption_reduction': 0,
                'total_cost_savings_monthly': 0,
                'total_cost_savings_annual': 0,
                'total_treatment_cost': 0,
                'avg_effectiveness_score': 0,
                'avg_roi': 0
            }
        })

    # 汇总统计
    total_reduction = sum(float(t.consumption_reduction or 0) for t in treatments)
    total_monthly_savings = sum(float(t.cost_savings_monthly or 0) for t in treatments)
    total_annual_savings = sum(float(t.cost_savings_annual or 0) for t in treatments)
    total_cost = sum(float(t.treatment_cost or 0) for t in treatments)
    avg_score = sum(t.effectiveness_score or 0 for t in treatments) / len(treatments)
    avg_roi = sum(float(t.roi or 0) for t in treatments) / len([t for t in treatments if t.roi])

    return jsonify({
        'success': True,
        'summary': {
            'total_count': len(treatments),
            'total_consumption_reduction': round(total_reduction, 2),
            'total_cost_savings_monthly': round(total_monthly_savings, 2),
            'total_cost_savings_annual': round(total_annual_savings, 2),
            'total_treatment_cost': round(total_cost, 2),
            'avg_effectiveness_score': round(avg_score, 1),
            'avg_roi': round(avg_roi, 1),
            'net_annual_benefit': round(total_annual_savings - total_cost, 2)
        },
        'details': [t.to_dict() for t in treatments]
    })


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
