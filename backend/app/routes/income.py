from flask import Blueprint, request, jsonify
from app import db
from app.models import IncomeRecord, Community, Meter, PowerRecord
from app.utils.pagination import get_pagination_params, paginate_query
from datetime import datetime
from sqlalchemy import func

bp = Blueprint('income', __name__)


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
    required_fields = ['community_id', 'record_date', 'income_type', 'amount']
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

    try:
        # 解析日期
        record_date = datetime.strptime(data['record_date'], '%Y-%m-%d').date()

        income = IncomeRecord(
            community_id=data['community_id'],
            record_date=record_date,
            income_type=data['income_type'],
            amount=float(data['amount']),
            meter_id=data.get('meter_id'),
            consumption=float(data.get('consumption', 0) or 0),
            unit_price=float(data.get('unit_price', 0) or 0),
            customer_name=data.get('customer_name', ''),
            description=data.get('description', '')
        )

        db.session.add(income)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '创建成功',
            'data': income.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<int:income_id>', methods=['PUT'])
def update_income(income_id):
    """更新收入记录"""
    income = IncomeRecord.query.get(income_id)
    if not income:
        return jsonify({'success': False, 'message': '记录不存在'}), 404

    data = request.get_json()

    try:
        if 'record_date' in data:
            income.record_date = datetime.strptime(data['record_date'], '%Y-%m-%d').date()
        if 'income_type' in data:
            income.income_type = data['income_type']
        if 'amount' in data:
            income.amount = float(data['amount'])
        if 'meter_id' in data:
            income.meter_id = data['meter_id']
        if 'consumption' in data:
            income.consumption = float(data['consumption'] or 0)
        if 'unit_price' in data:
            income.unit_price = float(data['unit_price'] or 0)
        if 'customer_name' in data:
            income.customer_name = data['customer_name']
        if 'description' in data:
            income.description = data['description']

        db.session.commit()

        return jsonify({
            'success': True,
            'message': '更新成功',
            'data': income.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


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

    # 总收入
    total_income = sum(income.amount for income in incomes)

    # 按类型统计
    type_summary = {}
    for income in incomes:
        if income.income_type not in type_summary:
            type_summary[income.income_type] = {
                'count': 0,
                'amount': 0,
                'consumption': 0
            }

        type_summary[income.income_type]['count'] += 1
        type_summary[income.income_type]['amount'] += income.amount
        if income.consumption:
            type_summary[income.income_type]['consumption'] += income.consumption

    # 月度趋势
    monthly_trend = {}
    for income in incomes:
        month_key = income.record_date.strftime('%Y-%m')
        if month_key not in monthly_trend:
            monthly_trend[month_key] = 0
        monthly_trend[month_key] += income.amount

    monthly_data = [
        {'month': month, 'amount': amount}
        for month, amount in sorted(monthly_trend.items())
    ]

    return jsonify({
        'success': True,
        'data': {
            'total_income': total_income,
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
    income_query = db.session.query(
        func.sum(IncomeRecord.amount).label('total_income'),
        func.sum(IncomeRecord.consumption).label('total_income_consumption')
    ).filter(IncomeRecord.community_id == community_id)

    if start_date:
        income_query = income_query.filter(IncomeRecord.record_date >= start_date)
    if end_date:
        income_query = income_query.filter(IncomeRecord.record_date <= end_date)

    income_result = income_query.first()
    total_income = float(income_result.total_income or 0)
    total_income_consumption = float(income_result.total_income_consumption or 0)

    # 计算净负担
    net_burden = total_cost - total_income
    recovery_rate = (total_income / total_cost * 100) if total_cost > 0 else 0

    # 按收入类型统计
    income_by_type = db.session.query(
        IncomeRecord.income_type,
        func.sum(IncomeRecord.amount).label('amount'),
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
        func.sum(IncomeRecord.amount).label('income')
    ).filter(IncomeRecord.community_id == community_id)

    if start_date:
        monthly_income = monthly_income.filter(IncomeRecord.record_date >= start_date)
    if end_date:
        monthly_income = monthly_income.filter(IncomeRecord.record_date <= end_date)

    monthly_income = monthly_income.group_by('month').all()

    # 合并月度数据
    monthly_cost_dict = {item.month: float(item.cost) for item in monthly_cost}
    monthly_income_dict = {item.month: float(item.income) for item in monthly_income}

    all_months = sorted(set(list(monthly_cost_dict.keys()) + list(monthly_income_dict.keys())))

    monthly_trend = [
        {
            'month': month,
            'cost': monthly_cost_dict.get(month, 0),
            'income': monthly_income_dict.get(month, 0),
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
        income_query = db.session.query(
            func.sum(IncomeRecord.amount).label('total_income'),
            func.sum(IncomeRecord.consumption).label('total_income_consumption')
        ).filter(IncomeRecord.community_id == community.id)

        if start_date:
            income_query = income_query.filter(IncomeRecord.record_date >= start_date)
        if end_date:
            income_query = income_query.filter(IncomeRecord.record_date <= end_date)

        income_result = income_query.first()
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
    """下载Excel导入模板"""
    import pandas as pd
    from io import BytesIO
    from flask import send_file

    # 创建示例数据
    template_data = {
        '小区名称': ['新翔家园', '新翔家园'],
        '记录日期': ['2025-04-01', '2025-04-01'],
        '收入类型': ['商铺用电', '充电桩'],
        '客户名称': ['5号商铺（超市）', '业主充电桩'],
        '收入金额': [3500.0, 1800.0],
        '用电量(kWh)': [5000.0, 2500.0],
        '单价(元/kWh)': [0.7, 0.72],
        '说明': ['5号商铺月度电费', '充电桩月度收入']
    }

    df = pd.DataFrame(template_data)

    # 创建Excel文件
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='收入数据', index=False)

        # 添加说明sheet
        instructions = pd.DataFrame({
            '字段名': ['小区名称', '记录日期', '收入类型', '客户名称', '收入金额', '用电量(kWh)', '单价(元/kWh)', '说明'],
            '是否必填': ['必填', '必填', '必填', '可选', '必填', '可选', '可选', '可选'],
            '格式说明': [
                '必须是系统中已存在的小区名称',
                '格式：YYYY-MM-DD，如：2025-04-01',
                '商铺用电/充电桩/快递柜/业主特殊用电/广告位用电/其他',
                '客户或租户名称，如：5号商铺',
                '收入金额，单位：元，必须为数字',
                '用电量，单位：千瓦时(kWh)，可选',
                '电费单价，单位：元/kWh，可选',
                '备注说明，可选'
            ]
        })
        instructions.to_excel(writer, sheet_name='填写说明', index=False)

    output.seek(0)

    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name='收入数据导入模板.xlsx'
    )


@bp.route('/excel/preview', methods=['POST'])
def preview_excel_import():
    """预览Excel导入数据 - 增强版支持多种格式"""
    import pandas as pd
    import numpy as np

    if 'file' not in request.files:
        return jsonify({'success': False, 'message': '未上传文件'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'success': False, 'message': '未选择文件'}), 400

    if not file.filename.endswith(('.xlsx', '.xls')):
        return jsonify({'success': False, 'message': '文件格式错误，仅支持Excel文件'}), 400

    try:
        # 获取可选的小区名称参数（从表单获取）
        form_community_name = request.form.get('community_name', '').strip()
        
        # 读取Excel文件，使用 with 确保关闭
        with pd.ExcelFile(file) as xl:
            sheet_names = xl.sheet_names
            
            # 尝试匹配Sheet名称
            target_sheet = None
            if '收入数据' in sheet_names:
                target_sheet = '收入数据'
            elif '数据' in sheet_names:
                target_sheet = '数据'
            elif 'Sheet1' in sheet_names:
                target_sheet = 'Sheet1'
            else:
                target_sheet = sheet_names[0]  # 默认取第一个
                
            df = xl.parse(target_sheet)

        # 别名映射
        column_mappings = {
            'community_name': ['小区名称', '项目名称', '小区', '供电单位'],
            'record_date': ['记录日期', '应收年月', '费用所属月份', '日期', '月份', '抄表日期'],
            'income_type': ['收入类型', '类型'],
            'amount': ['收入金额', '应收金额', '金额', '费用', '电费金额'],
            'customer_name': ['客户名称', '用电地址', '姓名', '租户', '用户名称'],
            'consumption': ['用电量(kWh)', '电量', '用电量', '本月用电'],
            'unit_price': ['单价(元/kWh)', '单价', '电费单价']
        }

        # 执行自动映射
        found_mappings = {}
        for internal_name, aliases in column_mappings.items():
            for alias in aliases:
                if alias in df.columns:
                    found_mappings[internal_name] = alias
                    break
        
        # 检查核心列是否缺失
        essential_cols = ['record_date', 'amount']
        missing_essential = [col for col in essential_cols if col not in found_mappings]
        
        if missing_essential:
            mapping_hint = {
                'record_date': '日期(如:应收年月)',
                'amount': '金额(如:应收金额)'
            }
            hint_str = ", ".join([mapping_hint[c] for c in missing_essential])
            return jsonify({
                'success': False,
                'message': f'Excel格式识别失败，缺少必需列: {hint_str}。建议使用标准模板。'
            }), 400

        # 获取所有小区名称映射
        communities = {c.name: c.id for c in Community.query.all()}
        valid_types = ['商铺用电', '充电桩', '快递柜', '业主特殊用电', '广告位用电', '其他']

        validation_results = []
        valid_count = 0
        invalid_count = 0

        # 遍历数据
        for idx, row in df.iterrows():
            errors = []
            row_num = idx + 2

            # 1. 提取小区名称
            raw_comm_name = row.get(found_mappings.get('community_name'), '')
            if pd.isna(raw_comm_name) or str(raw_comm_name).strip() == '':
                # 如果行内没有，使用表单提供的
                community_name = form_community_name
            else:
                community_name = str(raw_comm_name).strip()
            
            if not community_name:
                errors.append('小区名称不能为空')
            elif community_name not in communities:
                errors.append(f'小区 "{community_name}" 不存在')

            # 2. 提取日期
            raw_date = row.get(found_mappings.get('record_date'))
            record_date_str = ''
            if pd.isna(raw_date):
                errors.append('记录日期不能为空')
            else:
                try:
                    # 处理特殊格式如 "202501"
                    if isinstance(raw_date, (int, float, np.integer)):
                        d_str = str(int(raw_date))
                        if len(d_str) == 6: # YYYYMM
                            record_date = datetime.strptime(d_str, '%Y%m').date()
                        else:
                            record_date = pd.to_datetime(raw_date).date()
                    else:
                        record_date = pd.to_datetime(raw_date).date()
                    record_date_str = record_date.strftime('%Y-%m-%d')
                except:
                    errors.append(f'日期格式错误: {raw_date}')

            # 3. 提取收入类型
            income_type = str(row.get(found_mappings.get('income_type'), '其他')).strip()
            if income_type == 'nan' or income_type == '':
                income_type = '其他'
            if income_type not in valid_types:
                # 如果不匹配预设，暂时归类为其他，并在描述中记录
                orig_type = income_type
                income_type = '其他'
                
            # 4. 提取金额
            raw_amount = row.get(found_mappings.get('amount'))
            amount = 0
            try:
                if pd.isna(raw_amount):
                    errors.append('收入金额不能为空')
                else:
                    amount = float(raw_amount)
                    if amount < 0:
                        errors.append('收入金额不能为负数')
            except:
                errors.append(f'收入金额格式错误: {raw_amount}')

            # 5. 提取其他可选字段
            customer_name = str(row.get(found_mappings.get('customer_name'), '')).strip()
            if customer_name == 'nan': customer_name = ''
            
            consumption = 0
            raw_cons = row.get(found_mappings.get('consumption'))
            if not pd.isna(raw_cons):
                try: consumption = float(raw_cons)
                except: pass
                
            unit_price = 0
            raw_price = row.get(found_mappings.get('unit_price'))
            if not pd.isna(raw_price):
                try: unit_price = float(raw_price)
                except: pass

            result = {
                'row_num': row_num,
                'community_name': community_name,
                'record_date': record_date_str,
                'income_type': income_type,
                'customer_name': customer_name,
                'amount': amount,
                'consumption': consumption,
                'unit_price': unit_price,
                'description': f"从Excel导入 (原类型:{row.get(found_mappings.get('income_type'), '')})" if income_type == '其他' and found_mappings.get('income_type') in row else '从Excel导入',
                'valid': len(errors) == 0,
                'errors': errors
            }

            validation_results.append(result)
            if len(errors) == 0:
                valid_count += 1
            else:
                invalid_count += 1

        return jsonify({
            'success': True,
            'data': {
                'total': len(df),
                'valid': valid_count,
                'invalid': invalid_count,
                'communities': communities,
                'records': validation_results,
                'sheet_used': target_sheet,
                'column_mapping': found_mappings
            }
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': f'文件解析失败: {str(e)}'}), 500


@bp.route('/excel/import', methods=['POST'])
def import_excel_data():
    """确认导入Excel数据"""
    data = request.get_json()
    records = data.get('records', [])

    if not records:
        return jsonify({'success': False, 'message': '没有要导入的数据'}), 400

    # 获取小区映射
    communities = {c.name: c.id for c in Community.query.all()}

    results = {
        'success': 0,
        'failed': 0,
        'skipped': 0,
        'errors': []
    }

    try:
        for record in records:
            # 只导入验证通过的记录
            if not record.get('valid', False):
                results['failed'] += 1
                results['errors'].append(f"第{record['row_num']}行: 验证未通过")
                continue

            try:
                community_id = communities.get(record['community_name'])
                if not community_id:
                    results['failed'] += 1
                    results['errors'].append(f"第{record['row_num']}行: 小区不存在")
                    continue

                record_date = datetime.strptime(record['record_date'], '%Y-%m-%d').date()

                # 检查是否重复
                existing = IncomeRecord.query.filter_by(
                    community_id=community_id,
                    record_date=record_date,
                    customer_name=record['customer_name'],
                    income_type=record['income_type']
                ).first()

                if existing:
                    results['skipped'] += 1
                    continue

                income = IncomeRecord(
                    community_id=community_id,
                    record_date=record_date,
                    income_type=record['income_type'],
                    amount=float(record['amount']),
                    consumption=float(record.get('consumption', 0) or 0),
                    unit_price=float(record.get('unit_price', 0) or 0),
                    customer_name=record.get('customer_name', ''),
                    description=record.get('description', '')
                )

                db.session.add(income)
                results['success'] += 1

            except Exception as e:
                results['failed'] += 1
                results['errors'].append(f"第{record['row_num']}行: {str(e)}")

        db.session.commit()

        msg = f'导入完成: 成功{results["success"]}条'
        if results["skipped"] > 0:
            msg += f'，跳过重复{results["skipped"]}条'
        if results["failed"] > 0:
            msg += f'，失败{results["failed"]}条'

        return jsonify({
            'success': True,
            'message': msg,
            'results': results
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'导入失败: {str(e)}'}), 500
