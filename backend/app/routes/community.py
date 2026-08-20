from flask import Blueprint, request, jsonify
from app import db
from app.models import Community
from app.services.access_control_service import AccessControlService
from app.utils.pagination import get_pagination_params, paginate_query

bp = Blueprint('community', __name__)


@bp.route('/', methods=['GET'])
def list_communities():
    """获取小区列表（支持分页）"""
    building_type = request.args.get('building_type')

    query = AccessControlService.apply_community_scope(Community.query, Community.id)

    if building_type:
        query = query.filter_by(building_type=building_type)

    query = query.order_by(Community.id.desc())

    # 获取分页参数
    page, page_size = get_pagination_params()

    # 执行分页查询
    result = paginate_query(query, page, page_size)

    return jsonify({
        'success': True,
        'data': [c.to_dict() for c in result['items']],
        'pagination': result['pagination']
    })


@bp.route('/<int:community_id>', methods=['GET'])
def get_community(community_id):
    """获取单个小区信息"""
    if not AccessControlService.can_access_community(community_id):
        return jsonify({'success': False, 'message': '无权访问该小区'}), 403
    community = Community.query.get(community_id)
    if not community:
        return jsonify({'success': False, 'message': '小区不存在'}), 404

    return jsonify({
        'success': True,
        'data': community.to_dict()
    })


@bp.route('/', methods=['POST'])
def create_community():
    """创建小区"""
    data = request.get_json()

    # 验证必需字段
    if not data.get('name') or not data.get('area'):
        return jsonify({'success': False, 'message': '缺少必需字段'}), 400

    # 检查是否已存在
    existing = Community.query.filter_by(name=data['name']).first()
    if existing:
        return jsonify({'success': False, 'message': '小区名称已存在'}), 400

    try:
        community = Community(
            name=data['name'],
            area=float(data['area']),
            building_type=data.get('building_type', ''),
            address=data.get('address', '')
        )

        db.session.add(community)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '创建成功',
            'data': community.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<int:community_id>', methods=['PUT'])
def update_community(community_id):
    """更新小区信息"""
    community = Community.query.get(community_id)
    if not community:
        return jsonify({'success': False, 'message': '小区不存在'}), 404

    data = request.get_json()

    try:
        if 'name' in data:
            community.name = data['name']
        if 'area' in data:
            community.area = float(data['area'])
        if 'building_type' in data:
            community.building_type = data['building_type']
        if 'address' in data:
            community.address = data['address']

        db.session.commit()

        return jsonify({
            'success': True,
            'message': '更新成功',
            'data': community.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<int:community_id>', methods=['DELETE'])
def delete_community(community_id):
    """删除小区"""
    community = Community.query.get(community_id)
    if not community:
        return jsonify({'success': False, 'message': '小区不存在'}), 404

    try:
        db.session.delete(community)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '删除成功'
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
