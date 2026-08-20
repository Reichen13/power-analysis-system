from sqlalchemy import func, extract
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import numpy as np
from app import db
from app.models import (
    Community,
    IncomeRecord,
    LogicalLine,
    Meter,
    PowerRecord,
    SupplyGroup,
    SupplyGroupMeter,
)
from config import Config
from app.services.anomaly_detection_service import AnomalyDetectionService


class AnalysisService:
    """数据分析服务"""

    @staticmethod
    def analyze_meter(meter_id, start_date=None, end_date=None):
        """
        第一层分析：单个电表分析

        Args:
            meter_id: 电表ID
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            dict: 分析结果
        """
        meter = Meter.query.get(meter_id)
        if not meter:
            return {'success': False, 'message': '电表不存在'}

        # 查询历史记录
        query = PowerRecord.query.filter_by(meter_id=meter_id)

        if start_date:
            query = query.filter(PowerRecord.record_date >= start_date)
        if end_date:
            query = query.filter(PowerRecord.record_date <= end_date)

        records = query.order_by(PowerRecord.record_date).all()

        if not records:
            return {'success': False, 'message': '暂无数据'}

        # 基本统计
        consumptions = [r.consumption for r in records]
        amounts = [r.amount for r in records]

        stats = {
            'total_records': len(records),
            'total_consumption': sum(consumptions),
            'total_amount': sum(amounts),
            'avg_consumption': np.mean(consumptions),
            'avg_amount': np.mean(amounts),
            'max_consumption': max(consumptions),
            'min_consumption': min(consumptions),
            'std_consumption': np.std(consumptions) if len(consumptions) > 1 else 0
        }

        # 趋势数据
        trend_data = []
        for record in records:
            trend_data.append({
                'date': record.record_date.strftime('%Y-%m'),
                'consumption': record.consumption,
                'amount': record.amount
            })

        # 异常检测（使用升级版算法）
        community_area = meter.community.area if meter.community else None
        anomalies = AnomalyDetectionService.detect_anomalies_enhanced(
            records,
            meter_type=meter.meter_type,
            community_area=community_area
        )

        # 异常检测汇总
        anomaly_summary = AnomalyDetectionService.get_detection_summary(anomalies)

        # 同比环比分析（如果有最新记录）
        comparison = None
        if records:
            latest_record = records[-1]
            comparison = AnalysisService._calculate_comparison(meter_id, latest_record)

        return {
            'success': True,
            'meter_info': meter.to_dict(),
            'stats': stats,
            'trend_data': trend_data,
            'anomalies': anomalies,
            'anomaly_summary': anomaly_summary,
            'comparison': comparison,
            'detection_config': {
                'meter_type': meter.meter_type,
                'threshold_used': Config.METER_TYPE_THRESHOLDS.get(meter.meter_type, Config.ANOMALY_THRESHOLD),
                'algorithm': 'enhanced_v2'
            }
        }

    @staticmethod
    def analyze_community(community_id, start_date=None, end_date=None):
        """
        第二层分析：小区级别分析

        Args:
            community_id: 小区ID
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            dict: 分析结果
        """
        community = Community.query.get(community_id)
        if not community:
            return {'success': False, 'message': '小区不存在'}

        # 获取小区所有电表
        meters = Meter.query.filter_by(community_id=community_id, is_active=True).all()

        if not meters:
            return {'success': False, 'message': '该小区暂无电表'}

        meter_ids = [m.id for m in meters]

        # 查询所有电表的记录
        query = PowerRecord.query.filter(PowerRecord.meter_id.in_(meter_ids))

        if start_date:
            query = query.filter(PowerRecord.record_date >= start_date)
        if end_date:
            query = query.filter(PowerRecord.record_date <= end_date)

        # 按月份汇总（单次聚合查询，支持日期过滤）
        monthly_query = db.session.query(
            PowerRecord.record_date,
            func.sum(PowerRecord.consumption).label('total_consumption'),
            func.sum(PowerRecord.amount).label('total_amount')
        ).filter(
            PowerRecord.meter_id.in_(meter_ids)
        )
        if start_date:
            monthly_query = monthly_query.filter(PowerRecord.record_date >= start_date)
        if end_date:
            monthly_query = monthly_query.filter(PowerRecord.record_date <= end_date)
        monthly_data = monthly_query.group_by(
            PowerRecord.record_date
        ).order_by(
            PowerRecord.record_date
        ).all()

        # 按电表类型统计——改用单次 GROUP BY 聚合，彻底消除 N+1 查询
        type_agg_query = db.session.query(
            Meter.meter_type,
            func.count(Meter.id).label('meter_count'),
            func.sum(PowerRecord.consumption).label('total_consumption'),
            func.sum(PowerRecord.amount).label('total_amount')
        ).join(PowerRecord, Meter.id == PowerRecord.meter_id).filter(
            Meter.community_id == community_id,
            Meter.is_active == True
        )
        if start_date:
            type_agg_query = type_agg_query.filter(PowerRecord.record_date >= start_date)
        if end_date:
            type_agg_query = type_agg_query.filter(PowerRecord.record_date <= end_date)
        type_agg = type_agg_query.group_by(Meter.meter_type).all()

        type_stats = {
            row.meter_type: {
                'count': row.meter_count,
                'consumption': float(row.total_consumption or 0),
                'amount': float(row.total_amount or 0)
            }
            for row in type_agg
        }
        # 补充没有用电记录的电表类型（count 仍要精确）
        for meter in meters:
            if meter.meter_type not in type_stats:
                type_stats[meter.meter_type] = {'count': 0, 'consumption': 0, 'amount': 0}
            type_stats[meter.meter_type]['count'] = type_stats[meter.meter_type].get('count', 0)

        # 汇总统计
        total_consumption = sum([m.total_consumption for m in monthly_data])
        total_amount = sum([m.total_amount for m in monthly_data])

        # 趋势数据
        trend_data = []
        for item in monthly_data:
            trend_data.append({
                'date': item.record_date.strftime('%Y-%m'),
                'consumption': float(item.total_consumption),
                'amount': float(item.total_amount)
            })

        return {
            'success': True,
            'community_info': community.to_dict(),
            'summary': {
                'total_meters': len(meters),
                'total_consumption': float(total_consumption) if total_consumption else 0,
                'total_amount': float(total_amount) if total_amount else 0,
                'avg_monthly_consumption': float(total_consumption / len(monthly_data)) if monthly_data else 0,
                'avg_monthly_amount': float(total_amount / len(monthly_data)) if monthly_data else 0
            },
            'type_stats': type_stats,
            'trend_data': trend_data
        }

    @staticmethod
    def _detect_anomalies(records, threshold=2.0):
        """
        检测异常记录（增强版：包含原因分析）

        使用标准差方法：超过均值±threshold*标准差的视为异常

        异常类型分类：
        1. 持续高耗用（连续3个月超均值）
        2. 突增异常（环比增长>30%）
        3. 季节性异常（同比异常但环比正常）
        4. 设备故障可能（用电模式突变）
        5. 数据录入错误（极值异常）
        """
        if len(records) < 3:
            return []

        consumptions = np.array([r.consumption for r in records])
        mean = np.mean(consumptions)
        std = np.std(consumptions)

        anomalies = []
        for i, record in enumerate(records):
            z_score = abs((record.consumption - mean) / std) if std > 0 else 0

            if z_score > threshold:
                # 基本异常信息
                anomaly = {
                    'date': record.record_date.strftime('%Y-%m'),
                    'consumption': record.consumption,
                    'z_score': round(z_score, 2),
                    'level': 'severe' if z_score > threshold * 1.5 else 'moderate'
                }

                # 原因分析
                reasons = []

                # 1. 检测是否为持续高耗用
                if i >= 2:
                    recent_consumptions = consumptions[max(0, i-2):i+1]
                    if all(c > mean for c in recent_consumptions):
                        reasons.append({
                            'type': 'continuous_high',
                            'reason': '持续高耗用',
                            'description': f'连续{len(recent_consumptions)}个月用电量超过平均值'
                        })

                # 2. 检测环比突增
                if i > 0:
                    prev_consumption = records[i-1].consumption
                    if prev_consumption > 0:
                        mom_change = (record.consumption - prev_consumption) / prev_consumption * 100
                        if mom_change > 30:
                            reasons.append({
                                'type': 'sudden_increase',
                                'reason': '突增异常',
                                'description': f'环比增长{round(mom_change, 1)}%，可能存在设备故障或使用异常'
                            })

                # 3. 检测极值异常（可能是数据录入错误）
                if z_score > threshold * 2:
                    reasons.append({
                        'type': 'extreme_value',
                        'reason': '极值异常',
                        'description': f'用电量为{record.consumption}kWh，远超正常范围，建议核查数据准确性'
                    })

                # 4. 检测季节性异常（需要去年同期数据）
                if i >= 12:
                    last_year_consumption = records[i-12].consumption
                    if last_year_consumption > 0:
                        yoy_change = (record.consumption - last_year_consumption) / last_year_consumption * 100
                        # 同比增长显著但环比正常
                        if yoy_change > 30 and i > 0:
                            mom_change = (record.consumption - records[i-1].consumption) / records[i-1].consumption * 100
                            if abs(mom_change) < 15:
                                reasons.append({
                                    'type': 'seasonal',
                                    'reason': '季节性异常',
                                    'description': f'同比增长{round(yoy_change, 1)}%，但环比正常，可能为季节性因素'
                                })

                # 5. 检测用电模式突变
                if i >= 3:
                    recent_std = np.std(consumptions[max(0, i-2):i+1])
                    overall_std = std
                    if recent_std > overall_std * 1.5:
                        reasons.append({
                            'type': 'pattern_change',
                            'reason': '用电模式突变',
                            'description': '近期用电波动明显增大，建议检查设备运行状态'
                        })

                # 如果没有明确原因，给出通用建议
                if not reasons:
                    reasons.append({
                        'type': 'unknown',
                        'reason': '异常用电',
                        'description': '用电量偏离正常范围，建议进一步排查'
                    })

                anomaly['reasons'] = reasons
                anomaly['primary_reason'] = reasons[0]['reason']  # 主要原因

                anomalies.append(anomaly)

        return anomalies

    @staticmethod
    def _calculate_comparison(meter_id, latest_record):
        """计算同比环比"""
        result = {}

        # 环比（上月）
        last_month = latest_record.record_date - relativedelta(months=1)
        last_month_record = PowerRecord.query.filter_by(
            meter_id=meter_id,
            record_date=last_month
        ).first()

        if last_month_record:
            if last_month_record.consumption > 0:
                mom_change = ((latest_record.consumption - last_month_record.consumption) /
                             last_month_record.consumption * 100)
                result['mom'] = {
                    'current': latest_record.consumption,
                    'previous': last_month_record.consumption,
                    'change_rate': round(mom_change, 2)
                }
            else:
                result['mom'] = {
                    'current': latest_record.consumption,
                    'previous': last_month_record.consumption,
                    'change_rate': 100 if latest_record.consumption > 0 else 0
                }

        # 同比（去年同月）
        last_year = latest_record.record_date - relativedelta(years=1)
        last_year_record = PowerRecord.query.filter_by(
            meter_id=meter_id,
            record_date=last_year
        ).first()

        if last_year_record:
            if last_year_record.consumption > 0:
                yoy_change = ((latest_record.consumption - last_year_record.consumption) /
                             last_year_record.consumption * 100)
                result['yoy'] = {
                    'current': latest_record.consumption,
                    'previous': last_year_record.consumption,
                    'change_rate': round(yoy_change, 2)
                }
            else:
                result['yoy'] = {
                    'current': latest_record.consumption,
                    'previous': last_year_record.consumption,
                    'change_rate': 100 if latest_record.consumption > 0 else 0
                }

        return result if result else None


    @staticmethod
    def calculate_standardized_metrics(start_date=None, end_date=None, community_ids=None):
        """
        第四层分析：标准化指标计算

        计算各小区的标准化指标，支持跨小区对比

        核心指标：
        - 单位面积用电量（kWh/㎡）
        - 单位面积电费（元/㎡）
        - 单位电表平均电费
        - 设备能效比（按类型）

        Args:
            start_date: 开始日期
            end_date: 结束日期
            community_ids: 小区ID列表（None表示所有小区）

        Returns:
            dict: 标准化指标分析结果
        """
        # 构建小区查询
        query = Community.query
        if community_ids:
            query = query.filter(Community.id.in_(community_ids))

        communities = query.all()

        if not communities:
            return {'success': False, 'message': '未找到小区数据'}

        # 存储每个小区的标准化指标
        community_metrics = []

        for community in communities:
            # 获取该小区所有电表
            meters = Meter.query.filter_by(community_id=community.id).all()

            if not meters:
                continue

            meter_ids = [m.id for m in meters]

            # 查询该小区的用电记录
            record_query = PowerRecord.query.filter(PowerRecord.meter_id.in_(meter_ids))

            if start_date:
                record_query = record_query.filter(PowerRecord.record_date >= start_date)
            if end_date:
                record_query = record_query.filter(PowerRecord.record_date <= end_date)

            records = record_query.all()

            if not records:
                continue

            # 计算基础数据
            total_consumption = sum(r.consumption for r in records)
            total_amount = sum(r.amount for r in records)
            meter_count = len(meters)

            # 计算标准化指标
            consumption_per_sqm = total_consumption / community.area if community.area else 0
            amount_per_sqm = total_amount / community.area if community.area else 0
            amount_per_meter = total_amount / meter_count if meter_count else 0
            avg_unit_price = total_amount / total_consumption if total_consumption else 0

            # 按电表类型统计（计算设备能效比）
            type_efficiency = {}
            for meter in meters:
                meter_type = meter.meter_type
                if meter_type not in type_efficiency:
                    type_efficiency[meter_type] = {
                        'count': 0,
                        'consumption': 0,
                        'amount': 0,
                        'avg_consumption_per_meter': 0,
                        'avg_amount_per_meter': 0
                    }

                # 该电表的记录
                meter_records = [r for r in records if r.meter_id == meter.id]
                meter_consumption = sum(r.consumption for r in meter_records)
                meter_amount = sum(r.amount for r in meter_records)

                type_efficiency[meter_type]['count'] += 1
                type_efficiency[meter_type]['consumption'] += meter_consumption
                type_efficiency[meter_type]['amount'] += meter_amount

            # 计算每个类型的平均值
            for meter_type in type_efficiency:
                count = type_efficiency[meter_type]['count']
                type_efficiency[meter_type]['avg_consumption_per_meter'] = (
                    type_efficiency[meter_type]['consumption'] / count if count else 0
                )
                type_efficiency[meter_type]['avg_amount_per_meter'] = (
                    type_efficiency[meter_type]['amount'] / count if count else 0
                )

            # 收集该小区的指标
            community_metrics.append({
                'community_id': community.id,
                'community_name': community.name,
                'area': community.area,
                'building_type': community.building_type,
                'meter_count': meter_count,
                'total_consumption': round(total_consumption, 2),
                'total_amount': round(total_amount, 2),
                'consumption_per_sqm': round(consumption_per_sqm, 2),
                'amount_per_sqm': round(amount_per_sqm, 2),
                'amount_per_meter': round(amount_per_meter, 2),
                'avg_unit_price': round(avg_unit_price, 4),
                'type_efficiency': {
                    k: {
                        'count': v['count'],
                        'avg_consumption_per_meter': round(v['avg_consumption_per_meter'], 2),
                        'avg_amount_per_meter': round(v['avg_amount_per_meter'], 2)
                    }
                    for k, v in type_efficiency.items()
                }
            })

        if not community_metrics:
            return {'success': False, 'message': '暂无数据'}

        # 按单位面积电费排序（从高到低）
        community_metrics.sort(key=lambda x: x['amount_per_sqm'], reverse=True)

        # 添加排名
        for rank, metric in enumerate(community_metrics, start=1):
            metric['rank_by_amount_per_sqm'] = rank

        # 计算整体统计
        total_area = sum(m['area'] for m in community_metrics)
        total_consumption_all = sum(m['total_consumption'] for m in community_metrics)
        total_amount_all = sum(m['total_amount'] for m in community_metrics)

        overall_stats = {
            'total_communities': len(community_metrics),
            'total_area': round(total_area, 2),
            'total_consumption': round(total_consumption_all, 2),
            'total_amount': round(total_amount_all, 2),
            'avg_consumption_per_sqm': round(total_consumption_all / total_area if total_area else 0, 2),
            'avg_amount_per_sqm': round(total_amount_all / total_area if total_area else 0, 2),
            'max_amount_per_sqm': max(m['amount_per_sqm'] for m in community_metrics),
            'min_amount_per_sqm': min(m['amount_per_sqm'] for m in community_metrics)
        }

        return {
            'success': True,
            'community_metrics': community_metrics,
            'overall_stats': overall_stats,
            'date_range': {
                'start_date': start_date if start_date else '全部',
                'end_date': end_date if end_date else '全部'
            }
        }


    @staticmethod
    def get_anomalies_overview(community_id=None, start_date=None, end_date=None, anomaly_level=None):
        """
        异常电表仪表盘：获取所有异常电表概览

        功能：
        - 统计异常电表数量和占比
        - 列出所有异常电表及详情
        - 按月统计异常趋势

        Args:
            community_id: 小区ID（可选，默认所有小区）
            start_date: 开始日期
            end_date: 结束日期
            anomaly_level: 异常等级筛选（severe/moderate）

        Returns:
            dict: 异常概览数据
        """
        # 查询电表
        meter_query = Meter.query
        if community_id:
            meter_query = meter_query.filter_by(community_id=community_id)

        meters = meter_query.all()

        if not meters:
            return {'success': False, 'message': '未找到电表数据'}

        # 存储每个电表的异常信息
        anomaly_meters = []
        total_anomaly_consumption = 0
        total_anomaly_amount = 0
        total_consumption = 0
        total_amount = 0

        # 按月统计异常数量
        monthly_anomaly_count = {}

        for meter in meters:
            # 查询该电表的记录
            record_query = PowerRecord.query.filter_by(meter_id=meter.id)

            if start_date:
                record_query = record_query.filter(PowerRecord.record_date >= start_date)
            if end_date:
                record_query = record_query.filter(PowerRecord.record_date <= end_date)

            records = record_query.order_by(PowerRecord.record_date).all()

            if len(records) < 3:
                continue  # 数据太少，无法检测异常

            # 检测异常（使用升级版算法）
            community_area = meter.community.area if meter.community else None
            anomalies = AnomalyDetectionService.detect_anomalies_enhanced(
                records,
                meter_type=meter.meter_type,
                community_area=community_area
            )

            # 筛选异常等级
            if anomaly_level:
                anomalies = [a for a in anomalies if a['level'] == anomaly_level]

            if not anomalies:
                continue  # 该电表无异常

            # 计算该电表的统计数据
            meter_consumption = sum(r.consumption for r in records)
            meter_amount = sum(r.amount for r in records)
            total_consumption += meter_consumption
            total_amount += meter_amount

            # 异常记录的统计
            anomaly_dates = {a['date'] for a in anomalies}
            anomaly_records = [r for r in records if r.record_date.strftime('%Y-%m') in anomaly_dates]
            anomaly_consumption = sum(r.consumption for r in anomaly_records)
            anomaly_amount = sum(r.amount for r in anomaly_records)
            total_anomaly_consumption += anomaly_consumption
            total_anomaly_amount += anomaly_amount

            # 最近一次异常
            latest_anomaly = max(anomalies, key=lambda x: x['date'])

            # 按月统计异常
            for anomaly in anomalies:
                month = anomaly['date'][:7]  # YYYY-MM
                monthly_anomaly_count[month] = monthly_anomaly_count.get(month, 0) + 1

            # 收集电表异常信息
            # 获取异常汇总信息
            anomaly_summary = AnomalyDetectionService.get_detection_summary(anomalies)

            # 统计需要处理和无需处理的异常
            action_required_anomalies = [a for a in anomalies if a.get('action_required', True)]
            no_action_anomalies = [a for a in anomalies if not a.get('action_required', True)]

            anomaly_meters.append({
                'meter_id': meter.id,
                'meter_no': meter.meter_no,
                'meter_type': meter.meter_type,
                'location': meter.location,
                'community_id': meter.community_id,
                'community_name': meter.community.name if meter.community else None,
                'anomaly_count': len(anomalies),
                'action_required_count': len(action_required_anomalies),
                'no_action_count': len(no_action_anomalies),
                'latest_anomaly_date': latest_anomaly['date'],
                'latest_anomaly_level': latest_anomaly['level'],
                'latest_anomaly_consumption': latest_anomaly['consumption'],
                'latest_anomaly_z_score': latest_anomaly['z_score'],
                'latest_anomaly_reasons': latest_anomaly.get('reasons', []),
                'latest_suggested_root_cause': latest_anomaly.get('suggested_root_cause', {}),
                'total_consumption': round(meter_consumption, 2),
                'total_amount': round(meter_amount, 2),
                'anomaly_consumption': round(anomaly_consumption, 2),
                'anomaly_amount': round(anomaly_amount, 2),
                'anomaly_summary': anomaly_summary,
                'anomalies': anomalies  # 完整异常列表
            })

        if not anomaly_meters:
            return {
                'success': True,
                'message': '未发现异常电表',
                'statistics': {
                    'total_meters': len(meters),
                    'anomaly_meters': 0,
                    'anomaly_rate': 0,
                    'total_consumption': 0,
                    'total_amount': 0,
                    'anomaly_consumption': 0,
                    'anomaly_amount': 0,
                    'anomaly_consumption_rate': 0,
                    'anomaly_amount_rate': 0
                },
                'anomaly_meters': [],
                'monthly_trend': []
            }

        # 按异常次数排序（从多到少），优先显示需要处理的
        anomaly_meters.sort(key=lambda x: (x['action_required_count'], x['anomaly_count']), reverse=True)

        # 统计各类原因
        category_stats = {}
        severity_stats = {}
        total_action_required = 0
        total_no_action = 0

        for meter_info in anomaly_meters:
            total_action_required += meter_info['action_required_count']
            total_no_action += meter_info['no_action_count']

            summary = meter_info.get('anomaly_summary', {})
            for category, count in summary.get('by_category', {}).items():
                category_stats[category] = category_stats.get(category, 0) + count
            for severity, count in summary.get('by_severity', {}).items():
                severity_stats[severity] = severity_stats.get(severity, 0) + count

        # 统计数据
        statistics = {
            'total_meters': len(meters),
            'anomaly_meters': len(anomaly_meters),
            'anomaly_rate': round(len(anomaly_meters) / len(meters) * 100, 2),
            'total_consumption': round(total_consumption, 2),
            'total_amount': round(total_amount, 2),
            'anomaly_consumption': round(total_anomaly_consumption, 2),
            'anomaly_amount': round(total_anomaly_amount, 2),
            'anomaly_consumption_rate': round(
                total_anomaly_consumption / total_consumption * 100 if total_consumption else 0, 2
            ),
            'anomaly_amount_rate': round(
                total_anomaly_amount / total_amount * 100 if total_amount else 0, 2
            ),
            # 新增：按原因和严重程度分类统计
            'by_category': category_stats,
            'by_severity': severity_stats,
            'action_required_total': total_action_required,
            'no_action_total': total_no_action
        }

        # 月度异常趋势
        monthly_trend = []
        for month in sorted(monthly_anomaly_count.keys()):
            monthly_trend.append({
                'month': month,
                'count': monthly_anomaly_count[month]
            })

        return {
            'success': True,
            'statistics': statistics,
            'anomaly_meters': anomaly_meters,
            'monthly_trend': monthly_trend
        }


    @staticmethod
    def calculate_meter_health_score(meter_id, start_date=None, end_date=None):
        """
        计算电表健康度评分（0-100分）

        评分维度：
        - 稳定性（40分）：用电量波动幅度
        - 合理性（30分）：与同类电表对比
        - 经济性（20分）：单位电量成本
        - 趋势性（10分）：是否持续恶化

        颜色标识：
        - 绿色（80-100）：健康
        - 黄色（60-79）：关注
        - 橙色（40-59）：预警
        - 红色（0-39）：异常

        Args:
            meter_id: 电表ID
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            dict: 健康度评分结果
        """
        meter = Meter.query.get(meter_id)
        if not meter:
            return {'success': False, 'message': '电表不存在'}

        # 查询该电表的记录
        query = PowerRecord.query.filter_by(meter_id=meter_id)
        if start_date:
            query = query.filter(PowerRecord.record_date >= start_date)
        if end_date:
            query = query.filter(PowerRecord.record_date <= end_date)

        records = query.order_by(PowerRecord.record_date).all()

        if len(records) < 3:
            return {'success': False, 'message': '数据不足，无法评分'}

        consumptions = np.array([r.consumption for r in records])
        amounts = np.array([r.amount for r in records])

        # 1. 稳定性评分（40分）：波动越小越好
        mean_consumption = np.mean(consumptions)
        std_consumption = np.std(consumptions)
        cv = std_consumption / mean_consumption if mean_consumption > 0 else 0  # 变异系数

        if cv < 0.15:
            stability_score = 40
        elif cv < 0.25:
            stability_score = 30
        elif cv < 0.35:
            stability_score = 20
        else:
            stability_score = 10

        # 2. 合理性评分（30分）：与同类电表对比
        # 获取同类型电表的平均用电量
        same_type_meters = Meter.query.filter_by(
            meter_type=meter.meter_type,
            community_id=meter.community_id
        ).all()

        if len(same_type_meters) > 1:
            same_type_consumptions = []
            for m in same_type_meters:
                if m.id == meter_id:
                    continue
                m_records = PowerRecord.query.filter_by(meter_id=m.id)
                if start_date:
                    m_records = m_records.filter(PowerRecord.record_date >= start_date)
                if end_date:
                    m_records = m_records.filter(PowerRecord.record_date <= end_date)
                m_records = m_records.all()
                if m_records:
                    same_type_consumptions.extend([r.consumption for r in m_records])

            if same_type_consumptions:
                avg_same_type = np.mean(same_type_consumptions)
                deviation = abs(mean_consumption - avg_same_type) / avg_same_type if avg_same_type > 0 else 0

                if deviation < 0.1:
                    rationality_score = 30
                elif deviation < 0.2:
                    rationality_score = 25
                elif deviation < 0.3:
                    rationality_score = 20
                else:
                    rationality_score = 10
            else:
                rationality_score = 25  # 无对比数据，给中等分
        else:
            rationality_score = 25  # 无同类电表，给中等分

        # 3. 经济性评分（20分）：单位电量成本
        # 过滤掉用电量为0的记录，避免除以零错误
        valid_indices = consumptions > 0
        if np.any(valid_indices):
            valid_consumptions = consumptions[valid_indices]
            valid_amounts = amounts[valid_indices]
            unit_cost = np.mean(valid_amounts / valid_consumptions)
        else:
            # 如果所有记录用电量都为0，无法计算单价
            unit_cost = 0

        # 假设合理单价区间为 0.5-1.0 元/kWh
        if unit_cost == 0:
            economy_score = 10  # 无法评估，给低分
        elif 0.5 <= unit_cost <= 1.0:
            economy_score = 20
        elif 0.4 <= unit_cost < 0.5 or 1.0 < unit_cost <= 1.2:
            economy_score = 15
        else:
            economy_score = 10

        # 4. 趋势性评分（10分）：是否持续恶化
        if len(records) >= 6:
            # 将数据分为前后两半
            mid = len(consumptions) // 2
            first_half_mean = np.mean(consumptions[:mid])
            second_half_mean = np.mean(consumptions[mid:])

            if second_half_mean <= first_half_mean * 1.1:
                trend_score = 10  # 稳定或改善
            elif second_half_mean <= first_half_mean * 1.3:
                trend_score = 6   # 轻微恶化
            else:
                trend_score = 2   # 持续恶化
        else:
            trend_score = 8  # 数据不足，给中等分

        # 总分
        total_score = stability_score + rationality_score + economy_score + trend_score

        # 健康等级
        if total_score >= 80:
            health_level = 'healthy'
            health_label = '健康'
            health_color = '#67C23A'
        elif total_score >= 60:
            health_level = 'attention'
            health_label = '关注'
            health_color = '#E6A23C'
        elif total_score >= 40:
            health_level = 'warning'
            health_label = '预警'
            health_color = '#F56C6C'
        else:
            health_level = 'abnormal'
            health_label = '异常'
            health_color = '#F56C6C'

        return {
            'success': True,
            'meter_id': meter_id,
            'meter_no': meter.meter_no,
            'meter_type': meter.meter_type,
            'total_score': round(total_score, 1),
            'health_level': health_level,
            'health_label': health_label,
            'health_color': health_color,
            'score_breakdown': {
                'stability': {
                    'score': stability_score,
                    'max_score': 40,
                    'cv': round(cv, 3),
                    'description': '用电量波动幅度'
                },
                'rationality': {
                    'score': rationality_score,
                    'max_score': 30,
                    'description': '与同类电表对比'
                },
                'economy': {
                    'score': economy_score,
                    'max_score': 20,
                    'unit_cost': round(unit_cost, 3),
                    'description': '单位电量成本'
                },
                'trend': {
                    'score': trend_score,
                    'max_score': 10,
                    'description': '用电趋势'
                }
            },
            'statistics': {
                'mean_consumption': round(mean_consumption, 2),
                'std_consumption': round(std_consumption, 2),
                'unit_cost': round(unit_cost, 3),
                'record_count': len(records)
            }
        }


    @staticmethod
    def get_all_meters_health_scores(community_id=None, start_date=None, end_date=None):
        """
        获取所有电表的健康度评分

        Args:
            community_id: 小区ID（可选）
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            dict: 所有电表的健康度评分列表
        """
        query = Meter.query
        if community_id:
            query = query.filter_by(community_id=community_id)

        meters = query.all()

        if not meters:
            return {'success': False, 'message': '未找到电表'}

        health_scores = []
        for meter in meters:
            result = AnalysisService.calculate_meter_health_score(
                meter.id, start_date, end_date
            )
            if result['success']:
                health_scores.append(result)

        if not health_scores:
            return {'success': False, 'message': '无可评分的电表'}

        # 按总分排序
        health_scores.sort(key=lambda x: x['total_score'], reverse=True)

        # 统计
        healthy_count = sum(1 for s in health_scores if s['health_level'] == 'healthy')
        attention_count = sum(1 for s in health_scores if s['health_level'] == 'attention')
        warning_count = sum(1 for s in health_scores if s['health_level'] == 'warning')
        abnormal_count = sum(1 for s in health_scores if s['health_level'] == 'abnormal')

        statistics = {
            'total_meters': len(health_scores),
            'healthy_count': healthy_count,
            'attention_count': attention_count,
            'warning_count': warning_count,
            'abnormal_count': abnormal_count,
            'avg_score': round(np.mean([s['total_score'] for s in health_scores]), 1)
        }

        return {
            'success': True,
            'health_scores': health_scores,
            'statistics': statistics
        }

    @staticmethod
    def get_community_monthly_report(community_id, start_date=None, end_date=None):
        """
        获取小区月度报表数据（行：电表，列：月份）

        Args:
            community_id: 小区ID
            start_date: 开始日期 (YYYY-MM-DD or YYYY-MM)
            end_date: 结束日期 (YYYY-MM-DD or YYYY-MM)

        Returns:
            dict: 包含表头月份和行数据的字典
        """
        community = Community.query.get(community_id)
        if not community:
            return {'success': False, 'message': '小区不存在'}

        # 获取该小区所有电表
        meters = Meter.query.filter_by(community_id=community_id, is_active=True).all()
        if not meters:
            return {'success': False, 'message': '该小区暂无电表数据'}

        meter_ids = [m.id for m in meters]

        # 查询报表期间的所有记录
        query = PowerRecord.query.filter(PowerRecord.meter_id.in_(meter_ids))
        if start_date:
            query = query.filter(PowerRecord.record_date >= start_date)
        if end_date:
            query = query.filter(PowerRecord.record_date <= end_date)

        records = query.order_by(PowerRecord.record_date).all()
        if not records:
            return {'success': False, 'message': '该期间暂无用电数据'}

        # 提取所有出现的月份作为表头
        months_set = set()
        for r in records:
            months_set.add(r.record_date.strftime('%Y-%m'))
        
        sorted_months = sorted(list(months_set))

        # 构建数据矩阵
        meter_data = {}
        for meter in meters:
            meter_data[meter.id] = {
                'meter_no': meter.meter_no,
                'location': meter.location,
                'meter_type': meter.meter_type,
                'monthly_amounts': {m: 0 for m in sorted_months},
                'total_amount': 0
            }

        for r in records:
            month_str = r.record_date.strftime('%Y-%m')
            if month_str in meter_data[r.meter_id]['monthly_amounts']:
                amount = float(r.amount or 0)
                meter_data[r.meter_id]['monthly_amounts'][month_str] += amount
                meter_data[r.meter_id]['total_amount'] += amount

        # 只按显式供电组合汇总，不再用地址中的“主/备”文字猜测关系。
        memberships = SupplyGroupMeter.query.join(SupplyGroup).filter(
            SupplyGroup.community_id == community_id
        ).all()
        membership_by_meter = {item.meter_id: item for item in memberships}
        standalone_lines = {
            line.standalone_meter_id: line
            for line in LogicalLine.query.filter_by(community_id=community_id).all()
            if line.standalone_meter_id
        }
        grouped_rows = {}
        for meter_id, info in meter_data.items():
            membership = membership_by_meter.get(meter_id)
            standalone_line = standalone_lines.get(meter_id)
            if membership:
                group = membership.supply_group
                key = ('supply_group', group.id)
                row_name = group.line.name if group.line else group.name
                row_type = '主备供电组合'
                source_type = 'supply_group'
            elif standalone_line:
                key = ('logical_line', standalone_line.id)
                row_name = standalone_line.name
                row_type = info['meter_type']
                source_type = 'standalone_meter'
            else:
                key = ('physical_meter', meter_id)
                row_name = info['location'] or info['meter_no']
                row_type = info['meter_type']
                source_type = 'unmapped_physical_meter'
            if key not in grouped_rows:
                grouped_rows[key] = {
                    'meter_no': '',
                    'location': row_name,
                    'meter_type': row_type,
                    'source_type': source_type,
                    'physical_meters': [],
                    'monthly_amounts': {m: 0 for m in sorted_months},
                    'total_amount': 0,
                }
            row = grouped_rows[key]
            if info['meter_no'] not in row['physical_meters']:
                row['physical_meters'].append(info['meter_no'])
                row['meter_no'] = ', '.join(row['physical_meters'])
            for month_name, amount in info['monthly_amounts'].items():
                row['monthly_amounts'][month_name] += amount
            row['total_amount'] += info['total_amount']

        final_rows = list(grouped_rows.values())
        final_rows.sort(key=lambda x: x['location'])

        return {
            'success': True,
            'community_name': community.name,
            'months': sorted_months,
            'rows': final_rows,
            'grouping_policy': '仅按已登记供电组合合计；物理电表明细保留，未登记关系不按地址文字猜测',
        }



