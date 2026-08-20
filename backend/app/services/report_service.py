"""
综合报表生成服务

提供PDF和Excel格式的报表导出功能
"""

import os
import io
from datetime import datetime, timedelta
from collections import defaultdict

from app import db
from app.models import PowerRecord, Meter, Community, AnomalyTreatment, IncomeRecord
from sqlalchemy import func, and_


class ReportService:
    """报表生成服务类"""

    @staticmethod
    def generate_summary_report(community_id=None, start_date=None, end_date=None):
        """
        生成综合汇总报表数据

        Args:
            community_id: 小区ID（可选）
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            dict: 报表数据
        """
        try:
            # 设置默认日期范围（最近3个月）
            if not end_date:
                end_date = datetime.now().strftime('%Y-%m-%d')
            if not start_date:
                start_date = (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d')

            report_data = {
                'report_title': '电耗分析综合报表',
                'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'period': f'{start_date} 至 {end_date}',
                'sections': {}
            }

            # 1. 基础统计
            report_data['sections']['basic_stats'] = ReportService._get_basic_stats(
                community_id, start_date, end_date
            )

            # 2. 成本分析
            report_data['sections']['cost_analysis'] = ReportService._get_cost_analysis(
                community_id, start_date, end_date
            )

            # 3. 异常统计
            report_data['sections']['anomaly_stats'] = ReportService._get_anomaly_stats(
                community_id, start_date, end_date
            )

            # 4. 整改效果汇总
            report_data['sections']['treatment_effect'] = ReportService._get_treatment_effect(
                community_id, start_date, end_date
            )

            # 5. 小区排名
            report_data['sections']['community_ranking'] = ReportService._get_community_ranking(
                start_date, end_date
            )

            return {'success': True, 'data': report_data}

        except Exception as e:
            return {'success': False, 'message': f'生成报表失败: {str(e)}'}

    @staticmethod
    def _get_basic_stats(community_id, start_date, end_date):
        """获取基础统计数据"""
        try:
            query = db.session.query(
                func.count(func.distinct(PowerRecord.meter_id)).label('meter_count'),
                func.sum(PowerRecord.consumption).label('total_consumption'),
                func.sum(PowerRecord.amount).label('total_amount'),
                func.count(PowerRecord.id).label('record_count')
            ).join(
                Meter, PowerRecord.meter_id == Meter.id
            ).filter(
                PowerRecord.record_date >= start_date,
                PowerRecord.record_date <= end_date
            )

            if community_id:
                query = query.filter(Meter.community_id == community_id)

            result = query.first()

            # 获取小区数量
            comm_query = db.session.query(
                func.count(func.distinct(Meter.community_id))
            ).join(
                PowerRecord, PowerRecord.meter_id == Meter.id
            ).filter(
                PowerRecord.record_date >= start_date,
                PowerRecord.record_date <= end_date
            )

            if community_id:
                comm_query = comm_query.filter(Meter.community_id == community_id)

            community_count = comm_query.scalar() or 0

            meter_count = result.meter_count or 0
            total_consumption = float(result.total_consumption or 0)
            total_amount = float(result.total_amount or 0)
            record_count = result.record_count or 0

            return {
                'title': '基础统计',
                'community_count': community_count,
                'meter_count': meter_count,
                'record_count': record_count,
                'total_consumption': round(total_consumption, 2),
                'total_amount': round(total_amount, 2),
                'avg_consumption_per_meter': round(total_consumption / meter_count, 2) if meter_count > 0 else 0
            }
        except Exception as e:
            print(f"_get_basic_stats error: {str(e)}")
            return {
                'title': '基础统计',
                'community_count': 0,
                'meter_count': 0,
                'record_count': 0,
                'total_consumption': 0,
                'total_amount': 0,
                'avg_consumption_per_meter': 0
            }

    @staticmethod
    def _get_cost_analysis(community_id, start_date, end_date):
        """获取成本分析数据"""
        try:
            # 按电表类型统计
            query = db.session.query(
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

            query = query.group_by(Meter.meter_type)
            results = query.all()

            by_type = []
            total_amount = 0
            for row in results:
                amount = float(row.amount or 0)
                by_type.append({
                    'meter_type': row.meter_type or '其他',
                    'consumption': round(float(row.consumption or 0), 2),
                    'amount': round(amount, 2)
                })
                total_amount += amount

            # 计算百分比
            for item in by_type:
                item['percent'] = round(item['amount'] / total_amount * 100, 1) if total_amount > 0 else 0

            # 按金额排序
            by_type.sort(key=lambda x: x['amount'], reverse=True)

            # 获取收入数据
            income_query = db.session.query(
                func.sum(
                    func.coalesce(IncomeRecord.received_amount, IncomeRecord.amount)
                ).label('total_income')
            ).filter(
                IncomeRecord.record_date >= start_date,
                IncomeRecord.record_date <= end_date
            )

            if community_id:
                income_query = income_query.filter(IncomeRecord.community_id == community_id)

            total_income = float(income_query.scalar() or 0)

            return {
                'title': '成本分析',
                'by_type': by_type,
                'total_cost': round(total_amount, 2),
                'total_income': round(total_income, 2),
                'net_burden': round(total_amount - total_income, 2),
                'recovery_rate': round(total_income / total_amount * 100, 1) if total_amount > 0 else 0
            }
        except Exception as e:
            print(f"_get_cost_analysis error: {str(e)}")
            return {
                'title': '成本分析',
                'by_type': [],
                'total_cost': 0,
                'total_income': 0,
                'net_burden': 0,
                'recovery_rate': 0
            }

    @staticmethod
    def _get_anomaly_stats(community_id, start_date, end_date):
        """获取异常统计数据"""
        try:
            query = AnomalyTreatment.query.filter(
                AnomalyTreatment.anomaly_date >= start_date,
                AnomalyTreatment.anomaly_date <= end_date
            )

            if community_id:
                query = query.join(Meter, AnomalyTreatment.meter_id == Meter.id).filter(Meter.community_id == community_id)

            treatments = query.all()

            # 如果没有异常记录，返回空统计
            if not treatments:
                return {
                    'title': '异常统计',
                    'total_count': 0,
                    'by_status': {},
                    'by_priority': {},
                    'by_type': {},
                    'overdue_count': 0,
                    'resolution_rate': 0
                }

            # 统计各状态数量
            status_counts = defaultdict(int)
            priority_counts = defaultdict(int)
            type_counts = defaultdict(int)
            overdue_count = 0

            for t in treatments:
                status_counts[t.status] += 1
                priority_counts[t.priority] += 1
                type_counts[t.anomaly_type or 'unknown'] += 1
                if t.is_overdue:
                    overdue_count += 1

            return {
                'title': '异常统计',
                'total_count': len(treatments),
                'by_status': dict(status_counts),
                'by_priority': dict(priority_counts),
                'by_type': dict(type_counts),
                'overdue_count': overdue_count,
                'resolution_rate': round(
                    (status_counts.get('resolved', 0) + status_counts.get('closed', 0)) / len(treatments) * 100, 1
                )
            }
        except Exception as e:
            # 如果查询出错，返回空统计而不是抛出异常
            return {
                'title': '异常统计',
                'total_count': 0,
                'by_status': {},
                'by_priority': {},
                'by_type': {},
                'overdue_count': 0,
                'resolution_rate': 0
            }

    @staticmethod
    def _get_treatment_effect(community_id, start_date, end_date):
        """获取整改效果汇总"""
        try:
            query = AnomalyTreatment.query.filter(
                AnomalyTreatment.verification_date >= start_date,
                AnomalyTreatment.verification_date <= end_date,
                AnomalyTreatment.consumption_reduction.isnot(None)
            )

            if community_id:
                query = query.join(Meter, AnomalyTreatment.meter_id == Meter.id).filter(Meter.community_id == community_id)

            treatments = query.all()

            if not treatments:
                return {
                    'title': '整改效果汇总',
                    'verified_count': 0,
                    'total_consumption_reduction': 0,
                    'total_cost_savings_monthly': 0,
                    'total_cost_savings_annual': 0,
                    'avg_effectiveness_score': 0,
                    'avg_roi': 0
                }

            total_reduction = sum(float(t.consumption_reduction or 0) for t in treatments)
            total_monthly_savings = sum(float(t.cost_savings_monthly or 0) for t in treatments)
            total_annual_savings = sum(float(t.cost_savings_annual or 0) for t in treatments)
            avg_score = sum(t.effectiveness_score or 0 for t in treatments) / len(treatments)

            roi_treatments = [t for t in treatments if t.roi]
            avg_roi = sum(float(t.roi) for t in roi_treatments) / len(roi_treatments) if roi_treatments else 0

            return {
                'title': '整改效果汇总',
                'verified_count': len(treatments),
                'total_consumption_reduction': round(total_reduction, 2),
                'total_cost_savings_monthly': round(total_monthly_savings, 2),
                'total_cost_savings_annual': round(total_annual_savings, 2),
                'avg_effectiveness_score': round(avg_score, 1),
                'avg_roi': round(avg_roi, 1)
            }
        except Exception as e:
            # 如果查询出错，返回空统计而不是抛出异常
            return {
                'title': '整改效果汇总',
                'verified_count': 0,
                'total_consumption_reduction': 0,
                'total_cost_savings_monthly': 0,
                'total_cost_savings_annual': 0,
                'avg_effectiveness_score': 0,
                'avg_roi': 0
            }

    @staticmethod
    def _get_community_ranking(start_date, end_date):
        """获取小区排名"""
        try:
            query = db.session.query(
                Community.id,
                Community.name,
                Community.total_area,
                func.sum(PowerRecord.consumption).label('consumption'),
                func.sum(PowerRecord.amount).label('amount')
            ).join(
                Meter, Meter.community_id == Community.id
            ).join(
                PowerRecord, PowerRecord.meter_id == Meter.id
            ).filter(
                PowerRecord.record_date >= start_date,
                PowerRecord.record_date <= end_date
            ).group_by(
                Community.id
            )

            results = query.all()

            rankings = []
            for row in results:
                area = float(row.total_area) if row.total_area else 0
                consumption = float(row.consumption or 0)
                amount = float(row.amount or 0)

                rankings.append({
                    'community_name': row.name,
                    'total_consumption': round(consumption, 2),
                    'total_amount': round(amount, 2),
                    'consumption_per_sqm': round(consumption / area, 4) if area > 0 else 0,
                    'cost_per_sqm': round(amount / area, 4) if area > 0 else 0
                })

            # 按单位面积成本排序
            rankings.sort(key=lambda x: x['cost_per_sqm'], reverse=True)

            return {
                'title': '小区排名（按单位面积成本）',
                'rankings': rankings
            }
        except Exception as e:
            print(f"_get_community_ranking error: {str(e)}")
            return {
                'title': '小区排名（按单位面积成本）',
                'rankings': []
            }

    @staticmethod
    def export_to_excel(report_data):
        """
        导出报表为Excel格式

        Args:
            report_data: 报表数据

        Returns:
            bytes: Excel文件内容
        """
        try:
            import pandas as pd

            output = io.BytesIO()

            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                # 基础统计
                basic_stats = report_data['sections']['basic_stats']
                df_basic = pd.DataFrame([{
                    '指标': '小区数量', '数值': basic_stats['community_count']
                }, {
                    '指标': '电表数量', '数值': basic_stats['meter_count']
                }, {
                    '指标': '数据记录数', '数值': basic_stats['record_count']
                }, {
                    '指标': '总用电量(kWh)', '数值': basic_stats['total_consumption']
                }, {
                    '指标': '总电费(元)', '数值': basic_stats['total_amount']
                }, {
                    '指标': '平均每表用电量(kWh)', '数值': basic_stats['avg_consumption_per_meter']
                }])
                df_basic.to_excel(writer, sheet_name='基础统计', index=False)

                # 成本分析
                cost_analysis = report_data['sections']['cost_analysis']
                df_cost = pd.DataFrame(cost_analysis['by_type'])
                df_cost.columns = ['电表类型', '用电量(kWh)', '电费(元)', '占比(%)']
                df_cost.to_excel(writer, sheet_name='成本分析', index=False)

                # 异常统计
                anomaly_stats = report_data['sections']['anomaly_stats']
                df_anomaly = pd.DataFrame([{
                    '指标': '异常总数', '数值': anomaly_stats['total_count']
                }, {
                    '指标': '超期数量', '数值': anomaly_stats['overdue_count']
                }, {
                    '指标': '解决率(%)', '数值': anomaly_stats['resolution_rate']
                }])
                df_anomaly.to_excel(writer, sheet_name='异常统计', index=False)

                # 整改效果
                treatment_effect = report_data['sections']['treatment_effect']
                df_effect = pd.DataFrame([{
                    '指标': '已验证数量', '数值': treatment_effect['verified_count']
                }, {
                    '指标': '总节省用电量(kWh)', '数值': treatment_effect['total_consumption_reduction']
                }, {
                    '指标': '月节省金额(元)', '数值': treatment_effect['total_cost_savings_monthly']
                }, {
                    '指标': '年化节省金额(元)', '数值': treatment_effect['total_cost_savings_annual']
                }, {
                    '指标': '平均效果评分', '数值': treatment_effect['avg_effectiveness_score']
                }, {
                    '指标': '平均ROI(%)', '数值': treatment_effect['avg_roi']
                }])
                df_effect.to_excel(writer, sheet_name='整改效果', index=False)

                # 小区排名
                rankings = report_data['sections']['community_ranking']['rankings']
                if rankings:
                    df_ranking = pd.DataFrame(rankings)
                    df_ranking.columns = ['小区名称', '总用电量(kWh)', '总电费(元)', '单位面积用电量(kWh/㎡)', '单位面积电费(元/㎡)']
                    df_ranking.to_excel(writer, sheet_name='小区排名', index=False)

            output.seek(0)
            return output.getvalue()

        except Exception as e:
            raise Exception(f'导出Excel失败: {str(e)}')
