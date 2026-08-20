from flask import Blueprint, request, jsonify, current_app, g
import json
from app import db
from app.models import IncomeRecord, Community, Meter, PowerRecord
from app.utils.pagination import get_pagination_params, paginate_query
from datetime import datetime
from sqlalchemy import func
from app.services.recovery_import_workflow import RecoveryImportWorkflow
from app.services.data_revision_service import DataRevisionService
from app.utils.downloads import send_xlsx

bp = Blueprint('income', __name__)


def _month_date(value):
    parsed = datetime.strptime(str(value)[:10], '%Y-%m-%d').date()
    return parsed.replace(day=1)


def _recovery_amounts(data, current=None):
    fallback = current.amount if current is not None else 0
    if 'receivable_amount' in data:
        receivable_value = data.get('receivable_amount')
    elif 'amount' in data:
        receivable_value = data.get('amount')
    else:
        receivable_value = (
            current.receivable_amount
            if current is not None and current.receivable_amount is not None else fallback
        )
    if 'received_amount' in data:
        received_value = data.get('received_amount')
    elif 'amount' in data:
        received_value = data.get('amount')
    else:
        received_value = (
            current.received_amount
            if current is not None and current.received_amount is not None else fallback
        )
    receivable = float(receivable_value or 0)
    received = float(received_value or 0)
    if receivable < 0 or received < 0:
        raise ValueError('应收金额和实收金额不能为负数')
    if receivable == 0 and received == 0:
        status = '无需收款'
    elif received <= 0:
        status = '未收'
    elif received < receivable:
        status = '部分回款'
    else:
        status = '已收'
    return receivable, received, status


@bp.route('/', methods=['GET'])
def list_incomes():
    """获取收入记录列表（支持分页）"""
    community_id = request.args.get('community_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    income_type = request.args.get('income_type')

    query = IncomeRecord.query

    if community_id:
        query = query.filter_by(community_id=community_id)
    if start_date:
        query = query.filter(IncomeRecord.record_date >= start_date)
    if end_date:
        query = query.filter(IncomeRecord.record_date <= end_date)
    if income_type:
        query = query.filter_by(income_type=income_type)

    query = query.order_by(IncomeRecord.record_date.desc())

    # 获取分页参数
    page, page_size = get_pagination_params()

    # 执行分页查询
    result = paginate_query(query, page, page_size)

    return jsonify({
        'success': True,
        'data': [income.to_dict() for income in result['items']],
        'pagination': result['pagination']
    })


@bp.route('/<int:income_id>', methods=['GET'])
def get_income(income_id):
    """获取单条收入记录"""
    income = IncomeRecord.query.get(income_id)
    if not income:
        return jsonify({'success': False, 'message': '记录不存在'}), 404

    return jsonify({
        'success': True,
        'data': income.to_dict()
    })


@bp.route('/', methods=['POST'])
def create_income():
    """创建收入记录"""
    data = request.get_json()

    # 验证必需字段
    required_fields = ['community_id', 'record_date', 'income_type']
    for field in required_fields:
        if field not in data:
            return jsonify({'success': False, 'message': f'缺少必需字段: {field}'}), 400

    # 验证小区是否存在
    community = Community.query.get(data['community_id'])
    if not community:
        return jsonify({'success': False, 'message': '小区不存在'}), 400

    # 验证电表是否存在（如果提供）
    if data.get('meter_id'):
        meter = Meter.query.get(data['meter_id'])
        if not meter:
            return jsonify({'success': False, 'message': '电表不存在'}), 400
        if meter.community_id != data['community_id']:
            return jsonify({'success': False, 'message': '关联电表不属于所选小区'}), 400

    try:
        # 解析日期
        record_date = _month_date(data['record_date'])
        receivable, received, recovery_status = _recovery_amounts(data)
        received_date = (
            datetime.strptime(data['received_date'], '%Y-%m-%d').date()
            if data.get('received_date') else None
        )

        income = IncomeRecord(
            community_id=data['community_id'],
            record_date=record_date,
            income_type=data['income_type'],
            amount=received,
            receivable_amount=receivable,
            received_amount=received,
            recovery_status=recovery_status,
            received_date=received_date,
            meter_id=data.get('meter_id'),
            consumption=float(data.get('consumption', 0) or 0),
            unit_price=float(data.get('unit_price', 0) or 0),
            customer_name=data.get('customer_name', ''),
            external_reference=data.get('external_reference') or None,
            description=data.get('description', '')
        )

        db.session.add(income)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '创建成功',
            'data': income.to_dict()
        }), 201

    except ValueError as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400
    except Exception:
        db.session.rollback()
        return jsonify({'success': False, 'message': '创建失败，请检查数据'}), 500


@bp.route('/<int:income_id>', methods=['PUT'])
def update_income(income_id):
    """更正代收代付记录，并保留不可变的前后值。"""
    income = IncomeRecord.query.get(income_id)
    if not income:
        return jsonify({'success': False, 'message': '记录不存在'}), 404

    data = request.get_json(silent=True) or {}
    if 'community_id' in data:
        try:
            requested_community_id = int(data['community_id'])
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': '小区ID无效'}), 400
        if requested_community_id != income.community_id:
            return jsonify({'success': False, 'message': '不能通过更正改变所属小区，请新建正确记录'}), 400
    changes = {
        key: data[key]
        for key in DataRevisionService.INCOME_FIELDS
        if key in data
    }
    current_user = getattr(g, 'current_user', None)
    actor = current_user.username if current_user else data.get('correction_actor')
    result, status_code = DataRevisionService.correct_income_record(
        income_id,
        changes,
        actor,
        data.get('correction_reason'),
    )
    return jsonify(result), status_code


@bp.route('/<int:income_id>', methods=['DELETE'])
def delete_income(income_id):
    """删除收入记录"""
    income = IncomeRecord.query.get(income_id)
    if not income:
        return jsonify({'success': False, 'message': '记录不存在'}), 404

    try:
        db.session.delete(income)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '删除成功'
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/types', methods=['GET'])
def get_income_types():
    """获取收入类型列表"""
    # 预定义的收入类型
    default_types = [
        {'value': '商铺用电', 'label': '商铺用电', 'icon': '🏪'},
        {'value': '充电桩', 'label': '充电桩', 'icon': '🔌'},
        {'value': '快递柜', 'label': '快递柜', 'icon': '📦'},
        {'value': '业主特殊用电', 'label': '业主特殊用电（婚丧嫁娶等）', 'icon': '🎊'},
        {'value': '广告位用电', 'label': '广告位用电', 'icon': '📺'},
        {'value': '其他', 'label': '其他', 'icon': '📋'}
    ]

    # 从数据库获取已使用的类型
    used_types = db.session.query(IncomeRecord.income_type).distinct().all()
    used_types = [t[0] for t in used_types]

    return jsonify({
        'success': True,
        'data': {
            'default_types': default_types,
            'used_types': used_types
        }
    })


@bp.route('/summary', methods=['GET'])
def get_income_summary():
    """获取收入汇总统计"""
    community_id = request.args.get('community_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    if not community_id:
        return jsonify({'success': False, 'message': '缺少小区ID'}), 400

    query = IncomeRecord.query.filter_by(community_id=community_id)

    if start_date:
        query = query.filter(IncomeRecord.record_date >= start_date)
    if end_date:
        query = query.filter(IncomeRecord.record_date <= end_date)

    incomes = query.all()

    total_receivable = sum(
        income.receivable_amount if income.receivable_amount is not None else income.amount
        for income in incomes
    )
    total_received = sum(
        income.received_amount if income.received_amount is not None else income.amount
        for income in incomes
    )

    # 按类型统计
    type_summary = {}
    for income in incomes:
        if income.income_type not in type_summary:
            type_summary[income.income_type] = {
                'count': 0,
                'amount': 0,
                'receivable_amount': 0,
                'received_amount': 0,
                'outstanding_amount': 0,
                'consumption': 0
            }

        type_summary[income.income_type]['count'] += 1
        receivable = income.receivable_amount if income.receivable_amount is not None else income.amount
        received = income.received_amount if income.received_amount is not None else income.amount
        type_summary[income.income_type]['amount'] += received
        type_summary[income.income_type]['receivable_amount'] += receivable
        type_summary[income.income_type]['received_amount'] += received
        type_summary[income.income_type]['outstanding_amount'] += max(receivable - received, 0)
        if income.consumption:
            type_summary[income.income_type]['consumption'] += income.consumption

    # 月度趋势
    monthly_trend = {}
    for income in incomes:
        month_key = income.record_date.strftime('%Y-%m')
        if month_key not in monthly_trend:
            monthly_trend[month_key] = {'receivable': 0, 'received': 0}
        monthly_trend[month_key]['receivable'] += (
            income.receivable_amount if income.receivable_amount is not None else income.amount
        )
        monthly_trend[month_key]['received'] += (
            income.received_amount if income.received_amount is not None else income.amount
        )

    monthly_data = [
        {
            'month': month,
            'amount': values['received'],
            'receivable_amount': values['receivable'],
            'received_amount': values['received'],
            'outstanding_amount': max(values['receivable'] - values['received'], 0),
        }
        for month, values in sorted(monthly_trend.items())
    ]

    return jsonify({
        'success': True,
        'data': {
            'total_income': total_received,
            'total_receivable': total_receivable,
            'total_received': total_received,
            'total_outstanding': max(total_receivable - total_received, 0),
            'collection_rate': round(total_received / total_receivable * 100, 2) if total_receivable else 0,
            'total_count': len(incomes),
            'type_summary': type_summary,
            'monthly_trend': monthly_data
        }
    })


@bp.route('/batch', methods=['POST'])
def create_incomes_batch():
    """批量创建收入记录"""
    data = request.get_json()
    incomes_data = data.get('incomes', [])

    if not incomes_data:
        return jsonify({'success': False, 'message': '没有提供收入数据'}), 400

    results = {
        'success': 0,
        'failed': 0,
        'errors': []
    }

    try:
        for item in incomes_data:
            try:
                # 验证小区
                community = Community.query.get(item['community_id'])
                if not community:
                    results['failed'] += 1
                    results['errors'].append(f"记录 {item.get('customer_name', 'unknown')}: 小区不存在")
                    continue

                record_date = datetime.strptime(item['record_date'], '%Y-%m-%d').date()

                income = IncomeRecord(
                    community_id=item['community_id'],
                    record_date=record_date,
                    income_type=item['income_type'],
                    amount=float(item['amount']),
                    meter_id=item.get('meter_id'),
                    consumption=float(item.get('consumption', 0) or 0),
                    unit_price=float(item.get('unit_price', 0) or 0),
                    customer_name=item.get('customer_name', ''),
                    description=item.get('description', '')
                )

                db.session.add(income)
                results['success'] += 1

            except Exception as e:
                results['failed'] += 1
                results['errors'].append(f"记录 {item.get('customer_name', 'unknown')}: {str(e)}")

        db.session.commit()

        return jsonify({
            'success': True,
            'results': results
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/net-burden', methods=['GET'])
def get_net_burden():
    """获取净负担分析（第三层分析核心）"""
    community_id = request.args.get('community_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    if not community_id:
        return jsonify({'success': False, 'message': '缺少小区ID'}), 400

    community = Community.query.get(community_id)
    if not community:
        return jsonify({'success': False, 'message': '小区不存在'}), 404

    # 获取用电支出（向供电局缴纳）
    power_query = db.session.query(
        func.sum(PowerRecord.consumption).label('total_consumption'),
        func.sum(PowerRecord.amount).label('total_cost')
    ).join(Meter).filter(Meter.community_id == community_id)

    if start_date:
        power_query = power_query.filter(PowerRecord.record_date >= start_date)
    if end_date:
        power_query = power_query.filter(PowerRecord.record_date <= end_date)

    power_result = power_query.first()
    total_cost = float(power_result.total_cost or 0)
    total_consumption = float(power_result.total_consumption or 0)

    # 获取电费收入（向租户/用户收取）
    receivable_expression = func.coalesce(IncomeRecord.receivable_amount, IncomeRecord.amount)
    received_expression = func.coalesce(IncomeRecord.received_amount, IncomeRecord.amount)
    income_query = db.session.query(
        func.sum(receivable_expression).label('total_receivable'),
        func.sum(received_expression).label('total_income'),
        func.sum(IncomeRecord.consumption).label('total_income_consumption')
    ).filter(IncomeRecord.community_id == community_id)

    if start_date:
        income_query = income_query.filter(IncomeRecord.record_date >= start_date)
    if end_date:
        income_query = income_query.filter(IncomeRecord.record_date <= end_date)

    income_result = income_query.first()
    total_receivable = float(income_result.total_receivable or 0)
    total_income = float(income_result.total_income or 0)
    total_income_consumption = float(income_result.total_income_consumption or 0)

    # 计算净负担
    net_burden = total_cost - total_income
    recovery_rate = (total_income / total_cost * 100) if total_cost > 0 else 0

    # 按收入类型统计
    income_by_type = db.session.query(
        IncomeRecord.income_type,
        func.sum(receivable_expression).label('receivable_amount'),
        func.sum(received_expression).label('amount'),
        func.count().label('count')
    ).filter(IncomeRecord.community_id == community_id)

    if start_date:
        income_by_type = income_by_type.filter(IncomeRecord.record_date >= start_date)
    if end_date:
        income_by_type = income_by_type.filter(IncomeRecord.record_date <= end_date)

    income_by_type = income_by_type.group_by(IncomeRecord.income_type).all()

    income_breakdown = [
        {
            'type': item.income_type,
            'amount': float(item.amount),
            'receivable_amount': float(item.receivable_amount or 0),
            'received_amount': float(item.amount or 0),
            'outstanding_amount': max(float(item.receivable_amount or 0) - float(item.amount or 0), 0),
            'count': item.count
        }
        for item in income_by_type
    ]

    # 按电表类型统计成本
    cost_by_type = db.session.query(
        Meter.meter_type,
        func.sum(PowerRecord.amount).label('amount'),
        func.count().label('count')
    ).join(PowerRecord).filter(Meter.community_id == community_id)

    if start_date:
        cost_by_type = cost_by_type.filter(PowerRecord.record_date >= start_date)
    if end_date:
        cost_by_type = cost_by_type.filter(PowerRecord.record_date <= end_date)

    cost_by_type = cost_by_type.group_by(Meter.meter_type).all()

    cost_breakdown = [
        {
            'type': item.meter_type,
            'amount': float(item.amount),
            'count': item.count
        }
        for item in cost_by_type
    ]

    # 月度收支趋势
    from datetime import datetime
    from dateutil.relativedelta import relativedelta

    # 获取月度支出数据
    monthly_cost = db.session.query(
        func.strftime('%Y-%m', PowerRecord.record_date).label('month'),
        func.sum(PowerRecord.amount).label('cost')
    ).join(Meter).filter(Meter.community_id == community_id)

    if start_date:
        monthly_cost = monthly_cost.filter(PowerRecord.record_date >= start_date)
    if end_date:
        monthly_cost = monthly_cost.filter(PowerRecord.record_date <= end_date)

    monthly_cost = monthly_cost.group_by('month').all()

    # 获取月度收入数据
    monthly_income = db.session.query(
        func.strftime('%Y-%m', IncomeRecord.record_date).label('month'),
        func.sum(receivable_expression).label('receivable'),
        func.sum(received_expression).label('income')
    ).filter(IncomeRecord.community_id == community_id)

    if start_date:
        monthly_income = monthly_income.filter(IncomeRecord.record_date >= start_date)
    if end_date:
        monthly_income = monthly_income.filter(IncomeRecord.record_date <= end_date)

    monthly_income = monthly_income.group_by('month').all()

    # 合并月度数据
    monthly_cost_dict = {item.month: float(item.cost) for item in monthly_cost}
    monthly_income_dict = {item.month: float(item.income) for item in monthly_income}
    monthly_receivable_dict = {item.month: float(item.receivable) for item in monthly_income}

    all_months = sorted(set(list(monthly_cost_dict.keys()) + list(monthly_income_dict.keys())))

    monthly_trend = [
        {
            'month': month,
            'cost': monthly_cost_dict.get(month, 0),
            'income': monthly_income_dict.get(month, 0),
            'receivable': monthly_receivable_dict.get(month, 0),
            'received': monthly_income_dict.get(month, 0),
            'outstanding': max(
                monthly_receivable_dict.get(month, 0) - monthly_income_dict.get(month, 0), 0
            ),
            'net_burden': monthly_cost_dict.get(month, 0) - monthly_income_dict.get(month, 0)
        }
        for month in all_months
    ]

    return jsonify({
        'success': True,
        'data': {
            'community_name': community.name,
            'summary': {
                'total_cost': round(total_cost, 2),
                'total_income': round(total_income, 2),
                'total_receivable': round(total_receivable, 2),
                'total_received': round(total_income, 2),
                'total_outstanding': round(max(total_receivable - total_income, 0), 2),
                'collection_rate': round(total_income / total_receivable * 100, 2) if total_receivable else 0,
                'net_burden': round(net_burden, 2),
                'recovery_rate': round(recovery_rate, 2)
            },
            'income_breakdown': income_breakdown,
            'cost_breakdown': cost_breakdown,
            'monthly_trend': monthly_trend
        }
    })


@bp.route('/net-burden/all-communities', methods=['GET'])
def get_all_communities_net_burden():
    """获取所有小区净负担对比"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    # 获取所有小区
    communities = Community.query.all()

    if not communities:
        return jsonify({'success': False, 'message': '没有找到小区数据'}), 404

    comparison_data = []

    for community in communities:
        # 获取用电支出（向供电局缴纳）
        power_query = db.session.query(
            func.sum(PowerRecord.consumption).label('total_consumption'),
            func.sum(PowerRecord.amount).label('total_cost')
        ).join(Meter).filter(Meter.community_id == community.id)

        if start_date:
            power_query = power_query.filter(PowerRecord.record_date >= start_date)
        if end_date:
            power_query = power_query.filter(PowerRecord.record_date <= end_date)

        power_result = power_query.first()
        total_cost = float(power_result.total_cost or 0)
        total_consumption = float(power_result.total_consumption or 0)

        # 获取电费收入（向租户/用户收取）
        receivable_expression = func.coalesce(IncomeRecord.receivable_amount, IncomeRecord.amount)
        received_expression = func.coalesce(IncomeRecord.received_amount, IncomeRecord.amount)
        income_query = db.session.query(
            func.sum(receivable_expression).label('total_receivable'),
            func.sum(received_expression).label('total_income'),
            func.sum(IncomeRecord.consumption).label('total_income_consumption')
        ).filter(IncomeRecord.community_id == community.id)

        if start_date:
            income_query = income_query.filter(IncomeRecord.record_date >= start_date)
        if end_date:
            income_query = income_query.filter(IncomeRecord.record_date <= end_date)

        income_result = income_query.first()
        total_receivable = float(income_result.total_receivable or 0)
        total_income = float(income_result.total_income or 0)

        # 计算净负担
        net_burden = total_cost - total_income
        recovery_rate = (total_income / total_cost * 100) if total_cost > 0 else 0

        # 计算单位面积指标（如果有管理面积）
        net_burden_per_sqm = 0
        if community.area and community.area > 0:
            net_burden_per_sqm = net_burden / community.area

        comparison_data.append({
            'community_id': community.id,
            'community_name': community.name,
            'area': float(community.area or 0),
            'total_cost': round(total_cost, 2),
            'total_income': round(total_income, 2),
            'total_receivable': round(total_receivable, 2),
            'total_received': round(total_income, 2),
            'total_outstanding': round(max(total_receivable - total_income, 0), 2),
            'collection_rate': round(total_income / total_receivable * 100, 2) if total_receivable else 0,
            'net_burden': round(net_burden, 2),
            'recovery_rate': round(recovery_rate, 2),
            'net_burden_per_sqm': round(net_burden_per_sqm, 2)
        })

    # 按净负担从高到低排序
    comparison_data.sort(key=lambda x: x['net_burden'], reverse=True)

    return jsonify({
        'success': True,
        'data': {
            'communities': comparison_data,
            'total_communities': len(comparison_data)
        }
    })


@bp.route('/excel/template', methods=['GET'])
def download_excel_template():
    """Download the receivable/received recovery template."""
    return send_xlsx(
        RecoveryImportWorkflow.export_template_to_bytes(),
        ascii_name='legacy-recovery-import-template.xlsx',
        display_name='代收代付导入模板.xlsx',
    )

@bp.route('/excel/preview', methods=['POST'])
def preview_excel_import():
    """Stage and validate recovery facts using a server-owned batch."""
    file = request.files.get('file')
    if file is None:
        return jsonify({'success': False, 'message': '未上传文件'}), 400
    if not file.filename:
        return jsonify({'success': False, 'message': '未选择文件'}), 400
    try:
        mapping = json.loads(request.form.get('mapping', '{}'))
        if not isinstance(mapping, dict):
            raise ValueError
    except (TypeError, ValueError, json.JSONDecodeError):
        return jsonify({'success': False, 'message': '字段映射格式无效'}), 400

    payload, status_code = RecoveryImportWorkflow.preview(
        file,
        request.form.get('community_name'),
        current_app.config['UPLOAD_FOLDER'],
        mapping=mapping or None,
        sheet_name=request.form.get('sheet_name') or None,
    )
    return jsonify(payload), status_code

@bp.route('/excel/import', methods=['POST'])
def import_excel_data():
    """Confirm a reviewed recovery batch by UUID only."""
    data = request.get_json(silent=True) or {}
    payload, status_code = RecoveryImportWorkflow.confirm(data.get('batch_id'))
    return jsonify(payload), status_code


@bp.route('/excel/batches/<batch_id>', methods=['GET'])
def get_recovery_import_batch(batch_id):
    """Return recovery batch status without exposing raw uploaded values."""
    payload, status_code = RecoveryImportWorkflow.batch_status(batch_id)
    return jsonify(payload), status_code
