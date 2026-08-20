from sqlalchemy import func
from datetime import datetime
from app import db
from app.models import PowerRecord, Meter, Community, IncomeRecord


class NetBurdenAnalysisService:
    """第三层分析：净负担分析服务"""

    @staticmethod
    def analyze_net_burden(community_id, start_date=None, end_date=None):
        """
        计算小区净负担

        净负担 = 总支出（向供电公司支付） - 实收（已实际回款）

        Args:
            community_id: 小区ID
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            dict: 净负担分析结果
        """
        community = Community.query.get(community_id)
        if not community:
            return {'success': False, 'message': '小区不存在'}

        # 获取小区所有电表
        meters = Meter.query.filter_by(community_id=community_id, is_active=True).all()
        if not meters:
            return {'success': False, 'message': '该小区暂无电表'}

        meter_ids = [m.id for m in meters]

        # 查询支出数据（用电记录）
        expense_query = PowerRecord.query.filter(PowerRecord.meter_id.in_(meter_ids))
        if start_date:
            expense_query = expense_query.filter(PowerRecord.record_date >= start_date)
        if end_date:
            expense_query = expense_query.filter(PowerRecord.record_date <= end_date)

        # 按月统计支出
        monthly_expense = db.session.query(
            PowerRecord.record_date,
            func.sum(PowerRecord.consumption).label('consumption'),
            func.sum(PowerRecord.amount).label('amount')
        ).filter(
            PowerRecord.meter_id.in_(meter_ids)
        )

        if start_date:
            monthly_expense = monthly_expense.filter(PowerRecord.record_date >= start_date)
        if end_date:
            monthly_expense = monthly_expense.filter(PowerRecord.record_date <= end_date)

        monthly_expense = monthly_expense.group_by(PowerRecord.record_date).order_by(PowerRecord.record_date).all()

        # 查询收入数据
        income_query = IncomeRecord.query.filter_by(community_id=community_id)
        if start_date:
            income_query = income_query.filter(IncomeRecord.record_date >= start_date)
        if end_date:
            income_query = income_query.filter(IncomeRecord.record_date <= end_date)

        # 按月统计收入
        receivable_expression = func.coalesce(IncomeRecord.receivable_amount, IncomeRecord.amount)
        received_expression = func.coalesce(IncomeRecord.received_amount, IncomeRecord.amount)
        monthly_income = db.session.query(
            IncomeRecord.record_date,
            func.sum(receivable_expression).label('receivable_amount'),
            func.sum(received_expression).label('received_amount')
        ).filter_by(community_id=community_id)

        if start_date:
            monthly_income = monthly_income.filter(IncomeRecord.record_date >= start_date)
        if end_date:
            monthly_income = monthly_income.filter(IncomeRecord.record_date <= end_date)

        monthly_income = monthly_income.group_by(IncomeRecord.record_date).order_by(IncomeRecord.record_date).all()

        # 总计
        total_expense = sum([item.amount for item in monthly_expense])
        total_receivable = sum([item.receivable_amount or 0 for item in monthly_income])
        total_received = sum([item.received_amount or 0 for item in monthly_income])
        total_outstanding = max(total_receivable - total_received, 0)
        net_burden = total_expense - total_received

        # 按收入类型统计
        income_by_type = db.session.query(
            IncomeRecord.income_type,
            func.count(IncomeRecord.id).label('count'),
            func.sum(receivable_expression).label('receivable_amount'),
            func.sum(received_expression).label('received_amount')
        ).filter_by(community_id=community_id)

        if start_date:
            income_by_type = income_by_type.filter(IncomeRecord.record_date >= start_date)
        if end_date:
            income_by_type = income_by_type.filter(IncomeRecord.record_date <= end_date)

        income_by_type = income_by_type.group_by(IncomeRecord.income_type).all()

        income_type_stats = {}
        for item in income_by_type:
            income_type_stats[item.income_type] = {
                'count': item.count,
                'amount': float(item.received_amount or 0),
                'receivable_amount': float(item.receivable_amount or 0),
                'received_amount': float(item.received_amount or 0),
                'outstanding_amount': max(
                    float(item.receivable_amount or 0) - float(item.received_amount or 0), 0
                )
            }

        # 构建月度趋势数据
        trend_data = []

        # 创建日期到数据的映射
        expense_map = {item.record_date.strftime('%Y-%m'): item for item in monthly_expense}
        income_map = {item.record_date.strftime('%Y-%m'): item for item in monthly_income}

        # 合并所有日期
        all_dates = set(expense_map.keys()) | set(income_map.keys())

        for date_str in sorted(all_dates):
            expense_item = expense_map.get(date_str)
            income_item = income_map.get(date_str)

            expense_amount = float(expense_item.amount) if expense_item else 0
            receivable_amount = float(income_item.receivable_amount or 0) if income_item else 0
            received_amount = float(income_item.received_amount or 0) if income_item else 0
            net_amount = expense_amount - received_amount

            trend_data.append({
                'date': date_str,
                'expense': expense_amount,
                'income': received_amount,
                'receivable': receivable_amount,
                'received': received_amount,
                'outstanding': max(receivable_amount - received_amount, 0),
                'net_burden': net_amount,
                'recovery_rate': (received_amount / expense_amount * 100) if expense_amount > 0 else 0,
                'collection_rate': (received_amount / receivable_amount * 100) if receivable_amount > 0 else 0,
            })

        # 计算关键指标
        recovery_rate = (total_received / total_expense * 100) if total_expense > 0 else 0
        collection_rate = (total_received / total_receivable * 100) if total_receivable > 0 else 0
        avg_monthly_expense = total_expense / len(monthly_expense) if monthly_expense else 0
        avg_monthly_income = total_received / len(monthly_income) if monthly_income else 0
        avg_monthly_net_burden = net_burden / max(len(monthly_expense), len(monthly_income), 1)

        return {
            'success': True,
            'community_info': community.to_dict(),
            'summary': {
                'total_expense': float(total_expense),  # 总支出
                'total_income': float(total_received),  # 兼容字段：实收
                'total_receivable': float(total_receivable),
                'total_received': float(total_received),
                'total_outstanding': float(total_outstanding),
                'net_burden': float(net_burden),        # 净负担
                'recovery_rate': round(recovery_rate, 2),  # 成本回收率
                'collection_rate': round(collection_rate, 2),  # 应收回款率
                'avg_monthly_expense': float(avg_monthly_expense),
                'avg_monthly_income': float(avg_monthly_income),
                'avg_monthly_net_burden': float(avg_monthly_net_burden),
                'total_months': max(len(monthly_expense), len(monthly_income))
            },
            'income_type_stats': income_type_stats,
            'trend_data': trend_data
        }

    @staticmethod
    def compare_communities(start_date=None, end_date=None):
        """
        对比多个小区的净负担情况

        Returns:
            dict: 各小区净负担对比
        """
        communities = Community.query.all()

        if not communities:
            return {'success': False, 'message': '暂无小区数据'}

        comparison_data = []

        for community in communities:
            result = NetBurdenAnalysisService.analyze_net_burden(
                community.id,
                start_date,
                end_date
            )

            if result['success']:
                comparison_data.append({
                    'community_id': community.id,
                    'community_name': community.name,
                    'area': community.area,
                    'total_expense': result['summary']['total_expense'],
                    'total_income': result['summary']['total_income'],
                    'total_receivable': result['summary']['total_receivable'],
                    'total_received': result['summary']['total_received'],
                    'total_outstanding': result['summary']['total_outstanding'],
                    'collection_rate': result['summary']['collection_rate'],
                    'net_burden': result['summary']['net_burden'],
                    'recovery_rate': result['summary']['recovery_rate'],
                    'expense_per_sqm': result['summary']['total_expense'] / community.area if community.area > 0 else 0,
                    'net_burden_per_sqm': result['summary']['net_burden'] / community.area if community.area > 0 else 0
                })

        # 排序：按净负担从高到低
        comparison_data.sort(key=lambda x: x['net_burden'], reverse=True)

        return {
            'success': True,
            'data': comparison_data
        }
