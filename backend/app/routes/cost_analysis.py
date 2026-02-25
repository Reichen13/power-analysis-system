"""
成本溯源分析API路由
"""

from flask import Blueprint, request, jsonify
from app.services.cost_analysis_service import CostAnalysisService

bp = Blueprint('cost_analysis', __name__, url_prefix='/api/cost-analysis')


@bp.route('/breakdown', methods=['GET'])
def get_cost_breakdown():
    """获取成本构成分析"""
    community_id = request.args.get('community_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = CostAnalysisService.get_cost_breakdown(
        community_id=community_id,
        start_date=start_date,
        end_date=end_date
    )

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@bp.route('/trend', methods=['GET'])
def get_cost_trend():
    """获取成本趋势分析"""
    community_id = request.args.get('community_id', type=int)
    months = request.args.get('months', 12, type=int)

    result = CostAnalysisService.get_cost_trend(
        community_id=community_id,
        months=months
    )

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@bp.route('/net-burden', methods=['GET'])
def get_net_burden():
    """获取净负担分析"""
    community_id = request.args.get('community_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = CostAnalysisService.get_net_burden_analysis(
        community_id=community_id,
        start_date=start_date,
        end_date=end_date
    )

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@bp.route('/unit-cost', methods=['GET'])
def get_unit_cost():
    """获取单位成本分析"""
    community_id = request.args.get('community_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = CostAnalysisService.get_unit_cost_analysis(
        community_id=community_id,
        start_date=start_date,
        end_date=end_date
    )

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@bp.route('/recommendations', methods=['GET'])
def get_recommendations():
    """获取节能降本建议"""
    community_id = request.args.get('community_id', type=int)

    result = CostAnalysisService.get_cost_reduction_recommendations(
        community_id=community_id
    )

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)
