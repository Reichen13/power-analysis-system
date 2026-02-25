from flask import Blueprint, request, jsonify
from app import db
from app.models import Meter, Community
from app.utils.pagination import get_pagination_params, paginate_query

bp = Blueprint('meter', __name__)


@bp.route('/', methods=['GET'])
def list_meters():
    """获取电表列表（支持分页）"""
    community_id = request.args.get('community_id', type=int)
    meter_type = request.args.get('meter_type')
    is_active = request.args.get('is_active', type=bool)

    query = Meter.query

    if community_id:
        query = query.filter_by(community_id=community_id)
    if meter_type:
        query = query.filter_by(meter_type=meter_type)
    if is_active is not None:
        query = query.filter_by(is_active=is_active)

    query = query.order_by(Meter.id.desc())

    # 获取分页参数
    page, page_size = get_pagination_params()

    # 执行分页查询
    result = paginate_query(query, page, page_size)

    return jsonify({
        'success': True,
        'data': [m.to_dict() for m in result['items']],
        'pagination': result['pagination']
    })


@bp.route('/<int:meter_id>', methods=['GET'])
def get_meter(meter_id):
    """获取单个电表信息"""
    meter = Meter.query.get(meter_id)
    if not meter:
        return jsonify({'success': False, 'message': '电表不存在'}), 404

    return jsonify({
        'success': True,
        'data': meter.to_dict()
    })


@bp.route('/', methods=['POST'])
def create_meter():
    """创建电表"""
    data = request.get_json()

    # 验证必需字段
    required_fields = ['meter_no', 'community_id', 'meter_type']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'success': False, 'message': f'缺少必需字段: {field}'}), 400

    # 验证小区是否存在
    community = Community.query.get(data['community_id'])
    if not community:
        return jsonify({'success': False, 'message': '小区不存在'}), 400

    # 检查电表编号是否已存在
    existing = Meter.query.filter_by(meter_no=data['meter_no']).first()
    if existing:
        return jsonify({'success': False, 'message': '电表编号已存在'}), 400

    try:
        meter = Meter(
            meter_no=data['meter_no'],
            community_id=data['community_id'],
            meter_type=data['meter_type'],
            location=data.get('location', ''),
            description=data.get('description', ''),
            is_active=data.get('is_active', True)
        )

        db.session.add(meter)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '创建成功',
            'data': meter.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<int:meter_id>', methods=['PUT'])
def update_meter(meter_id):
    """更新电表信息（含精细化标签）"""
    meter = Meter.query.get(meter_id)
    if not meter:
        return jsonify({'success': False, 'message': '电表不存在'}), 404

    data = request.get_json()

    try:
        # 基础字段
        if 'meter_no' in data:
            meter.meter_no = data['meter_no']
        if 'meter_type' in data:
            meter.meter_type = data['meter_type']
        if 'location' in data:
            meter.location = data['location']
        if 'description' in data:
            meter.description = data['description']
        if 'is_active' in data:
            meter.is_active = data['is_active']
        if 'community_id' in data:
            community = Community.query.get(data['community_id'])
            if not community:
                return jsonify({'success': False, 'message': '小区不存在'}), 400
            meter.community_id = data['community_id']

        # 精细化标签字段
        if 'function_tags' in data:
            tags = data['function_tags']
            # 兼容数组和逗号分隔字符串两种格式
            meter.function_tags = ','.join(tags) if isinstance(tags, list) else tags
        if 'area_tag' in data:
            meter.area_tag = data['area_tag']
        if 'control_mode' in data:
            meter.control_mode = data['control_mode']
        if 'cost_attribute' in data:
            meter.cost_attribute = data['cost_attribute']
        if 'importance_level' in data:
            meter.importance_level = data['importance_level']
        if 'responsible_person' in data:
            meter.responsible_person = data['responsible_person']
        if 'maintenance_cycle' in data:
            meter.maintenance_cycle = data['maintenance_cycle']

        db.session.commit()

        return jsonify({
            'success': True,
            'message': '更新成功',
            'data': meter.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<int:meter_id>/toggle', methods=['PATCH'])
def toggle_meter_active(meter_id):
    """快捷切换电表启用/停用状态"""
    meter = Meter.query.get(meter_id)
    if not meter:
        return jsonify({'success': False, 'message': '电表不存在'}), 404

    try:
        meter.is_active = not meter.is_active
        db.session.commit()
        status_text = '已启用' if meter.is_active else '已停用'
        return jsonify({
            'success': True,
            'message': status_text,
            'is_active': meter.is_active
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<int:meter_id>', methods=['DELETE'])
def delete_meter(meter_id):
    """删除电表"""
    meter = Meter.query.get(meter_id)
    if not meter:
        return jsonify({'success': False, 'message': '电表不存在'}), 404

    try:
        db.session.delete(meter)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '删除成功'
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/batch', methods=['POST'])
def create_meters_batch():
    """批量创建电表"""
    data = request.get_json()
    meters_data = data.get('meters', [])

    if not meters_data:
        return jsonify({'success': False, 'message': '没有提供电表数据'}), 400

    results = {
        'success': 0,
        'failed': 0,
        'errors': []
    }

    try:
        for item in meters_data:
            try:
                # 验证小区
                community = Community.query.get(item['community_id'])
                if not community:
                    results['failed'] += 1
                    results['errors'].append(f"电表 {item['meter_no']}: 小区不存在")
                    continue

                # 检查重复
                existing = Meter.query.filter_by(meter_no=item['meter_no']).first()
                if existing:
                    results['failed'] += 1
                    results['errors'].append(f"电表 {item['meter_no']}: 编号已存在")
                    continue

                meter = Meter(
                    meter_no=item['meter_no'],
                    community_id=item['community_id'],
                    meter_type=item['meter_type'],
                    location=item.get('location', ''),
                    description=item.get('description', '')
                )

                db.session.add(meter)
                results['success'] += 1

            except Exception as e:
                results['failed'] += 1
                results['errors'].append(f"电表 {item.get('meter_no', 'unknown')}: {str(e)}")

        db.session.commit()

        return jsonify({
            'success': True,
            'results': results
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
