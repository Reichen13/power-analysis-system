"""
成本溯源分析服务

提供电费成本的分类统计、可回收性分析和趋势分析功能
"""

from app import db
from app.models import PowerRecord, Meter, Community, IncomeRecord
from sqlalchemy import func, and_
from datetime import datetime, timedelta
from collections import defaultdict


class CostAnalysisService:
    """成本溯源分析服务类"""

    # 电表类型成本分类
    COST_CATEGORIES = {
        '公共照明': {'category': 'public', 'recoverable': False, 'description': '公共区域照明'},
        '电梯': {'category': 'public', 'recoverable': False, 'description': '电梯运行'},
        '水泵': {'category': 'public', 'recoverable': False, 'description': '供水设备'},
        '消防设备': {'category': 'public', 'recoverable': False, 'description': '消防系统'},
        '配电设备': {'category': 'public', 'recoverable': False, 'description': '配电损耗'},
        '充电桩': {'category': 'service', 'recoverable': True, 'description': '充电服务'},
        '空调': {'category': 'comfort', 'recoverable': False, 'description': '公共区域空调'},
        '其他': {'category': 'other', 'recoverable': False, 'description': '其他用电'}
    }

    @staticmethod
    def get_cost_breakdown(community_id=None, start_date=None, end_date=None):
        """
        获取成本构成分析

        Args:
            community_id: 小区ID（可选）
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            dict: 成本构成分析结果
        """
        try:
            # 构建查询
            query = db.session.query(
                Meter.meter_type,
                func.sum(PowerRecord.consumption).label('total_consumption'),
                func.sum(PowerRecord.amount).label('total_amount'),
                func.count(func.distinct(Meter.id)).label('meter_count')
            ).join(
                Meter, PowerRecord.meter_id == Meter.id
            )

            # 应用筛选条件
            if community_id:
                query = query.filter(Meter.community_id == community_id)

            if start_date:
                query = query.filter(PowerRecord.record_date >= start_date)

            if end_date:
                query = query.filter(PowerRecord.record_date <= end_date)

            # 按电表类型分组
            query = query.group_by(Meter.meter_type)
            results = query.all()

            # 处理结果
            breakdown = []
            total_consumption = 0
            total_amount = 0
            recoverable_amount = 0
            non_recoverable_amount = 0

            for row in results:
                meter_type = row.meter_type or '其他'
                consumption = float(row.total_consumption or 0)
                amount = float(row.total_amount or 0)

                category_info = CostAnalysisService.COST_CATEGORIES.get(
                    meter_type,
                    {'category': 'other', 'recoverable': False, 'description': '其他'}
                )

                item = {
                    'meter_type': meter_type,
                    'consumption': round(consumption, 2),
                    'amount': round(amount, 2),
                    'meter_count': row.meter_count,
                    'category': category_info['category'],
                    'recoverable': category_info['recoverable'],
                    'description': category_info['description']
                }

                breakdown.append(item)
                total_consumption += consumption
                total_amount += amount

                if category_info['recoverable']:
                    recoverable_amount += amount
                else:
                    non_recoverable_amount += amount

            # 计算百分比
            for item in breakdown:
                item['consumption_percent'] = round(
                    item['consumption'] / total_consumption * 100, 1
                ) if total_consumption > 0 else 0
                item['amount_percent'] = round(
                    item['amount'] / total_amount * 100, 1
                ) if total_amount > 0 else 0

            # 按金额排序
            breakdown.sort(key=lambda x: x['amount'], reverse=True)

            return {
                'success': True,
                'data': {
                    'breakdown': breakdown,
                    'summary': {
                        'total_consumption': round(total_consumption, 2),
                        'total_amount': round(total_amount, 2),
                        'recoverable_amount': round(recoverable_amount, 2),
                        'non_recoverable_amount': round(non_recoverable_amount, 2),
                        'recovery_rate': round(
                            recoverable_amount / total_amount * 100, 1
                        ) if total_amount > 0 else 0
                    }
                }
            }

        except Exception as e:
            return {'success': False, 'message': f'分析失败: {str(e)}'}

    @staticmethod
    def get_cost_trend(community_id=None, months=12):
        """
        获取成本趋势分析

        Args:
            community_id: 小区ID（可选）
            months: 分析月数

        Returns:
            dict: 成本趋势数据
        """
        try:
            # 先查询数据的实际日期范围
            date_range_query = db.session.query(
                func.min(PowerRecord.record_date).label('min_date'),
                func.max(PowerRecord.record_date).label('max_date')
            )
            if community_id:
                date_range_query = date_range_query.join(
                    Meter, PowerRecord.meter_id == Meter.id
                ).filter(Meter.community_id == community_id)

            date_range = date_range_query.first()

            # 如果没有数据，返回空结果
            if not date_range.min_date or not date_range.max_date:
                return {
                    'success': True,
                    'data': {
                        'months': [],
                        'meter_types': [],
                        'series': [],
                        'monthly_totals': []
                    }
                }

            # 使用实际数据的日期范围
            start_date = date_range.min_date
            end_date = date_range.max_date

            # 构建查询
            query = db.session.query(
                func.strftime('%Y-%m', PowerRecord.record_date).label('month'),
                Meter.meter_type,
                func.sum(PowerRecord.consumption).label('consumption'),
                func.sum(PowerRecord.amount).label('amount')
            ).join(
                Meter, PowerRecord.meter_id == Meter.id
            ).filter(
                PowerRecord.record_date >= start_date,
                PowerRecord.record_date <= end_date
            )

            if community_id:
                query = query.filter(Meter.community_id == community_id)

            query = query.group_by(
                func.strftime('%Y-%m', PowerRecord.record_date),
                Meter.meter_type
            ).order_by('month')

            results = query.all()

            # 整理数据
            trend_data = defaultdict(lambda: defaultdict(lambda: {'consumption': 0, 'amount': 0}))
            all_months = set()
            all_types = set()

            for row in results:
                month = row.month
                meter_type = row.meter_type or '其他'
                all_months.add(month)
                all_types.add(meter_type)
                trend_data[month][meter_type] = {
                    'consumption': float(row.consumption or 0),
                    'amount': float(row.amount or 0)
                }

            # 转换为列表格式
            months_list = sorted(list(all_months))
            types_list = sorted(list(all_types))

            series = []
            for meter_type in types_list:
                category_info = CostAnalysisService.COST_CATEGORIES.get(
                    meter_type,
                    {'category': 'other', 'recoverable': False}
                )
                series.append({
                    'name': meter_type,
                    'category': category_info['category'],
                    'recoverable': category_info['recoverable'],
                    'data': [
                        {
                            'month': month,
                            'consumption': round(trend_data[month][meter_type]['consumption'], 2),
                            'amount': round(trend_data[month][meter_type]['amount'], 2)
                        }
                        for month in months_list
                    ]
                })

            # 计算月度汇总
            monthly_totals = []
            for month in months_list:
                total_consumption = sum(
                    trend_data[month][t]['consumption'] for t in types_list
                )
                total_amount = sum(
                    trend_data[month][t]['amount'] for t in types_list
                )
                recoverable = sum(
                    trend_data[month][t]['amount']
                    for t in types_list
                    if CostAnalysisService.COST_CATEGORIES.get(t, {}).get('recoverable', False)
                )
                monthly_totals.append({
                    'month': month,
                    'total_consumption': round(total_consumption, 2),
                    'total_amount': round(total_amount, 2),
                    'recoverable_amount': round(recoverable, 2),
                    'net_burden': round(total_amount - recoverable, 2)
                })

            return {
                'success': True,
                'data': {
                    'months': months_list,
                    'meter_types': types_list,
                    'series': series,
                    'monthly_totals': monthly_totals
                }
            }

        except Exception as e:
            return {'success': False, 'message': f'趋势分析失败: {str(e)}'}

    @staticmethod
    def get_net_burden_analysis(community_id=None, start_date=None, end_date=None):
        """
        获取净负担分析

        Args:
            community_id: 小区ID（可选）
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            dict: 净负担分析结果
        """
        try:
            # 获取成本数据
            cost_result = CostAnalysisService.get_cost_breakdown(
                community_id, start_date, end_date
            )

            if not cost_result['success']:
                return cost_result

            cost_data = cost_result['data']

            # 获取收入数据
            income_query = db.session.query(
                IncomeRecord.income_type,
                func.sum(
                    func.coalesce(IncomeRecord.received_amount, IncomeRecord.amount)
                ).label('total_amount')
            )

            if community_id:
                income_query = income_query.filter(IncomeRecord.community_id == community_id)

            if start_date:
                income_query = income_query.filter(IncomeRecord.record_date >= start_date)

            if end_date:
                income_query = income_query.filter(IncomeRecord.record_date <= end_date)

            income_query = income_query.group_by(IncomeRecord.income_type)
            income_results = income_query.all()

            # 处理收入数据
            income_breakdown = []
            total_income = 0

            for row in income_results:
                amount = float(row.total_amount or 0)
                income_breakdown.append({
                    'income_type': row.income_type,
                    'amount': round(amount, 2)
                })
                total_income += amount

            # 计算净负担
            total_cost = cost_data['summary']['total_amount']
            net_burden = total_cost - total_income

            # 按类别汇总成本
            category_costs = defaultdict(float)
            for item in cost_data['breakdown']:
                category_costs[item['category']] += item['amount']

            return {
                'success': True,
                'data': {
                    'cost_breakdown': cost_data['breakdown'],
                    'income_breakdown': income_breakdown,
                    'category_costs': {
                        'public': round(category_costs['public'], 2),
                        'service': round(category_costs['service'], 2),
                        'comfort': round(category_costs['comfort'], 2),
                        'other': round(category_costs['other'], 2)
                    },
                    'summary': {
                        'total_cost': round(total_cost, 2),
                        'total_income': round(total_income, 2),
                        'net_burden': round(net_burden, 2),
                        'recovery_rate': round(
                            total_income / total_cost * 100, 1
                        ) if total_cost > 0 else 0
                    }
                }
            }

        except Exception as e:
            return {'success': False, 'message': f'净负担分析失败: {str(e)}'}

    @staticmethod
    def get_unit_cost_analysis(community_id=None, start_date=None, end_date=None):
        """
        获取单位成本分析（每平方米）

        Args:
            community_id: 小区ID（可选）
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            dict: 单位成本分析结果
        """
        try:
            # 获取小区信息
            if community_id:
                communities = [Community.query.get(community_id)]
            else:
                communities = Community.query.all()

            results = []

            for community in communities:
                if not community:
                    continue

                # 获取该小区的成本数据
                cost_result = CostAnalysisService.get_cost_breakdown(
                    community.id, start_date, end_date
                )

                if not cost_result['success']:
                    continue

                total_amount = cost_result['data']['summary']['total_amount']
                total_consumption = cost_result['data']['summary']['total_consumption']

                # 计算单位面积指标
                area = float(community.total_area) if community.total_area else 0

                results.append({
                    'community_id': community.id,
                    'community_name': community.name,
                    'total_area': area,
                    'total_consumption': round(total_consumption, 2),
                    'total_amount': round(total_amount, 2),
                    'consumption_per_sqm': round(
                        total_consumption / area, 4
                    ) if area > 0 else 0,
                    'cost_per_sqm': round(
                        total_amount / area, 4
                    ) if area > 0 else 0
                })

            # 按单位成本排序
            results.sort(key=lambda x: x['cost_per_sqm'], reverse=True)

            # 计算平均值
            if results:
                avg_consumption_per_sqm = sum(r['consumption_per_sqm'] for r in results) / len(results)
                avg_cost_per_sqm = sum(r['cost_per_sqm'] for r in results) / len(results)
            else:
                avg_consumption_per_sqm = 0
                avg_cost_per_sqm = 0

            return {
                'success': True,
                'data': {
                    'communities': results,
                    'averages': {
                        'avg_consumption_per_sqm': round(avg_consumption_per_sqm, 4),
                        'avg_cost_per_sqm': round(avg_cost_per_sqm, 4)
                    }
                }
            }

        except Exception as e:
            return {'success': False, 'message': f'单位成本分析失败: {str(e)}'}

    @staticmethod
    def get_cost_reduction_recommendations(community_id=None):
        """
        获取降本增效建议

        基于电表标签（功能、区域、控制方式、成本属性）进行多维度分析
        """
        try:
            query = Meter.query.filter_by(is_active=True)
            if community_id:
                query = query.filter_by(community_id=community_id)
            
            meters = query.all()
            
            recommendations = []
            
            # 1. 24小时常开照明优化
            lighting_24h = [m for m in meters if '照明' in (m.function_tags or '') and m.control_mode == '24h常开']
            if lighting_24h:
                meter_nos = [m.meter_no for m in lighting_24h]
                recommendations.append({
                    'type': 'control_optimization',
                    'title': '公共区域照明控制优化',
                    'impact': 'high',
                    'description': f'发现 {len(lighting_24h)} 个照明电表（如 {meter_nos[0]} 等）处于24小时常开状态。',
                    'suggestion': '建议加装时控开关或更换为感应雷达LED灯管。',
                    'potential_saving': '预计可降低该部分能耗 40%-60%'
                })
                
            # 2. 地下室能效分析
            basement_meters = [m for m in meters if m.area_tag == '地下室']
            if basement_meters:
                recommendations.append({
                    'type': 'area_focus',
                    'title': '地下室能耗集中管控',
                    'impact': 'medium',
                    'description': f'地下室共有 {len(basement_meters)} 个电表，属于高频能耗区域。',
                    'suggestion': '检查地下室通风排烟机组是否按需开启，避免无效运行。',
                    'potential_saving': '预计可优化运行费用 15%-25%'
                })
                
            # 3. 可优化成本分析
            optimizable = [m for m in meters if m.cost_attribute == '可优化']
            if optimizable:
                recommendations.append({
                    'type': 'cost_attribute',
                    'title': '重点可优化项清单',
                    'impact': 'high',
                    'description': f'系统标记了 {len(optimizable)} 个“可优化”成本项目。',
                    'suggestion': '针对此清单进行专项能效审计，查看是否存在设备老化或跑冒滴漏。',
                    'potential_saving': '直接聚焦 80% 的可控成本'
                })

            # 4. 回收率分析 (需关联收入数据)
            # 这里简单做一个逻辑：如果充电桩数量多但回收数据少，提出建议
            charging_piles = [m for m in meters if '充电桩' in (m.meter_type or '') or '充电桩' in (m.function_tags or '')]
            if charging_piles:
                 recommendations.append({
                    'type': 'revenue_enhancement',
                    'title': '充电桩收益核查',
                    'impact': 'medium',
                    'description': f'本小区拥有 {len(charging_piles)} 个充电设施相关电表。',
                    'suggestion': '核对充电桩后台电费回收金额与物业支出金额是否匹配，防止收入流失。',
                    'potential_saving': '提高成本回收率，减少经营亏损'
                })

            return {
                'success': True,
                'data': recommendations
            }
        except Exception as e:
            return {'success': False, 'message': f'获取建议失败: {str(e)}'}
