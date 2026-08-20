from flask import Blueprint, request, jsonify
from app import db
from app.models import Meter, Community
from app.services.access_control_service import AccessControlService
from app.utils.pagination import get_pagination_params, paginate_query

bp = Blueprint('meter', __name__)

METER_ROLES = {'boundary', 'submeter', 'standalone'}
TAG_FIELDS = {
    'area_tag', 'control_mode', 'cost_attribute', 'importance_level',
    'responsible_person', 'maintenance_cycle', 'circuit_name', 'equipment_name',
}


def _validate_parent(parent_meter_id, community_id, meter_id=None):
    if parent_meter_id in (None, ''):
        return None, None
    try:
        parent_meter_id = int(parent_meter_id)
    except (TypeError, ValueError):
        return None, '上级电表ID无效'
    if meter_id and parent_meter_id == meter_id:
        return None, '电表不能把自己设为上级电表'
    parent = db.session.get(Meter, parent_meter_id)
    if not parent:
        return None, '上级电表不存在'
    if parent.community_id != community_id:
        return None, '上级电表必须属于同一小区'

    # 防止 A -> B -> A 形成拓扑环路。
    seen = {meter_id} if meter_id else set()
    cursor = parent
    while cursor:
        if cursor.id in seen:
            return None, '电表上下级关系不能形成环路'
        seen.add(cursor.id)
        cursor = cursor.parent_meter
    return parent, None


def _apply_meter_fields(meter, data, community_id, meter_id=None):
    role = data.get('meter_role', meter.meter_role or 'standalone')
    if role not in METER_ROLES:
        raise ValueError('计量角色必须为 boundary、submeter 或 standalone')

    requested_parent_id = data.get('parent_meter_id', meter.parent_meter_id)
    parent, parent_error = _validate_parent(requested_parent_id, community_id, meter_id)
    if parent_error:
        raise ValueError(parent_error)
    if role == 'boundary' and parent:
        raise ValueError('供电边界表不能再设置上级电表')
    if parent and role == 'standalone':
        role = 'submeter'

    meter.meter_role = role
    meter.parent_meter_id = parent.id if parent else None
    if 'function_tags' in data:
        tags = data.get('function_tags') or []
        meter.function_tags = ','.join(tags) if isinstance(tags, list) else str(tags)
    for field in TAG_FIELDS:
        if field in data:
            setattr(meter, field, str(data.get(field) or '').strip() or None)


@bp.route('/', methods=['GET'])
def list_meters():
    """获取电表列表（支持分页）"""
    community_id = request.args.get('community_id', type=int)
    meter_type = request.args.get('meter_type')
    is_active = request.args.get('is_active', type=bool)

    if community_id and not AccessControlService.can_access_community(community_id):
        return jsonify({'success': False, 'message': '无权访问该小区'}), 403
    query = AccessControlService.apply_community_scope(Meter.query, Meter.community_id)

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


@bp.route('/options', methods=['GET'])
def meter_options():
    """返回拓扑选择所需的精简电表清单，不受列表分页影响。"""
    community_id = request.args.get('community_id', type=int)
    if community_id and not AccessControlService.can_access_community(community_id):
        return jsonify({'success': False, 'message': '无权访问该小区'}), 403
    query = AccessControlService.apply_community_scope(
        Meter.query.filter_by(is_active=True), Meter.community_id
    )
    if community_id:
        query = query.filter_by(community_id=community_id)
    meters = query.order_by(Meter.community_id, Meter.meter_no).all()
    return jsonify({
        'success': True,
        'data': [
            {
                'id': meter.id,
                'meter_no': meter.meter_no,
                'community_id': meter.community_id,
                'meter_role': meter.meter_role or 'standalone',
                'circuit_name': meter.circuit_name,
            }
            for meter in meters
        ]
    })


@bp.route('/<int:meter_id>', methods=['GET'])
def get_meter(meter_id):
    """获取单个电表信息"""
    meter = Meter.query.get(meter_id)
    if not meter:
        return jsonify({'success': False, 'message': '电表不存在'}), 404
    if not AccessControlService.can_access_community(meter.community_id):
        return jsonify({'success': False, 'message': '无权访问该电表所属小区'}), 403

    return jsonify({
        'success': True,
        'data': meter.to_dict()
    })


@bp.route('/', methods=['POST'])
def create_meter():
    """创建电表"""
    data = request.get_json(silent=True) or {}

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

        _apply_meter_fields(meter, data, int(data['community_id']))

        db.session.add(meter)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '创建成功',
            'data': meter.to_dict()
        }), 201

    except ValueError as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<int:meter_id>', methods=['PUT'])
def update_meter(meter_id):
    """更新电表信息（含精细化标签）"""
    meter = Meter.query.get(meter_id)
    if not meter:
        return jsonify({'success': False, 'message': '电表不存在'}), 404

    data = request.get_json(silent=True) or {}

    try:
        # 基础字段
        if 'meter_no' in data:
            duplicate = Meter.query.filter(
                Meter.meter_no == data['meter_no'], Meter.id != meter_id
            ).first()
            if duplicate:
                return jsonify({'success': False, 'message': '电表编号已存在'}), 400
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
            if meter.child_meters.count() and meter.community_id != data['community_id']:
                return jsonify({'success': False, 'message': '存在下级电表时不能变更所属小区'}), 400
            meter.community_id = data['community_id']

        _apply_meter_fields(meter, data, meter.community_id, meter_id)

        db.session.commit()

        return jsonify({
            'success': True,
            'message': '更新成功',
            'data': meter.to_dict()
        })

    except ValueError as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400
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
    if not AccessControlService.can_access_community(meter.community_id):
        return jsonify({'success': False, 'message': '无权访问该电表所属小区'}), 403
    if meter.child_meters.count():
        return jsonify({'success': False, 'message': '请先解除下级电表关系后再删除'}), 409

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

                _apply_meter_fields(meter, item, int(item['community_id']))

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
