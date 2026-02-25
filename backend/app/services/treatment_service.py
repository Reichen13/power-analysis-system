"""
异常处理工作流服务

提供异常处理记录的CRUD操作和统计分析功能
"""

from app import db
from app.models import AnomalyTreatment, TreatmentTemplate, Meter
from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_


class AnomalyTreatmentService:
    """异常处理服务类"""

    @staticmethod
    def create_treatment(data):
        """
        创建异常处理记录

        Args:
            data: 处理记录数据字典

        Returns:
            dict: 包含success状态和treatment数据
        """
        try:
            # 验证电表是否存在
            meter = Meter.query.get(data.get('meter_id'))
            if not meter:
                return {'success': False, 'message': '电表不存在'}

            # 创建记录
            treatment = AnomalyTreatment(
                meter_id=data.get('meter_id'),
                anomaly_date=data.get('anomaly_date'),
                anomaly_type=data.get('anomaly_type'),
                anomaly_consumption=data.get('anomaly_consumption'),
                anomaly_z_score=data.get('anomaly_z_score'),
                anomaly_description=data.get('anomaly_description'),
                status=data.get('status', 'pending'),
                priority=data.get('priority', 'normal'),
                assigned_to=data.get('assigned_to'),
                treatment_plan=data.get('treatment_plan'),
                notes=data.get('notes'),
                # 新增字段
                root_cause_category=data.get('root_cause_category'),
                root_cause_subcategory=data.get('root_cause_subcategory'),
                root_cause_notes=data.get('root_cause_notes'),
                baseline_consumption=data.get('baseline_consumption'),
                baseline_period=data.get('baseline_period'),
                detection_threshold=data.get('detection_threshold'),
                due_date=datetime.strptime(data['due_date'], '%Y-%m-%d').date() if data.get('due_date') else None
            )

            db.session.add(treatment)
            db.session.commit()

            return {
                'success': True,
                'message': '创建成功',
                'treatment': treatment.to_dict()
            }

        except Exception as e:
            db.session.rollback()
            return {'success': False, 'message': f'创建失败: {str(e)}'}

    @staticmethod
    def update_treatment(treatment_id, data):
        """
        更新异常处理记录

        Args:
            treatment_id: 处理记录ID
            data: 更新数据字典

        Returns:
            dict: 包含success状态和treatment数据
        """
        try:
            treatment = AnomalyTreatment.query.get(treatment_id)
            if not treatment:
                return {'success': False, 'message': '处理记录不存在'}

            # 更新字段
            for key, value in data.items():
                if hasattr(treatment, key) and key not in ['id', 'created_at', 'meter_id']:
                    setattr(treatment, key, value)

            # 如果状态变更为resolved，记录解决时间
            if data.get('status') == 'resolved' and not treatment.resolved_at:
                treatment.resolved_at = datetime.now()

            treatment.updated_at = datetime.now()
            db.session.commit()

            return {
                'success': True,
                'message': '更新成功',
                'treatment': treatment.to_dict()
            }

        except Exception as e:
            db.session.rollback()
            return {'success': False, 'message': f'更新失败: {str(e)}'}

    @staticmethod
    def get_treatment(treatment_id):
        """
        获取异常处理记录详情

        Args:
            treatment_id: 处理记录ID

        Returns:
            dict: 包含success状态和treatment数据
        """
        treatment = AnomalyTreatment.query.get(treatment_id)
        if not treatment:
            return {'success': False, 'message': '处理记录不存在'}

        return {
            'success': True,
            'treatment': treatment.to_dict()
        }

    @staticmethod
    def list_treatments(filters=None, page=1, page_size=50):
        """
        查询异常处理记录列表

        Args:
            filters: 筛选条件字典
            page: 页码
            page_size: 每页数量

        Returns:
            dict: 包含success状态、treatments列表和pagination信息
        """
        from datetime import date, timedelta

        try:
            query = AnomalyTreatment.query

            # 应用筛选条件
            if filters:
                if filters.get('status'):
                    query = query.filter(AnomalyTreatment.status == filters['status'])

                if filters.get('priority'):
                    query = query.filter(AnomalyTreatment.priority == filters['priority'])

                if filters.get('assigned_to'):
                    query = query.filter(AnomalyTreatment.assigned_to == filters['assigned_to'])

                if filters.get('meter_id'):
                    query = query.filter(AnomalyTreatment.meter_id == filters['meter_id'])

                if filters.get('anomaly_type'):
                    query = query.filter(AnomalyTreatment.anomaly_type == filters['anomaly_type'])

                if filters.get('start_date'):
                    query = query.filter(AnomalyTreatment.anomaly_date >= filters['start_date'])

                if filters.get('end_date'):
                    query = query.filter(AnomalyTreatment.anomaly_date <= filters['end_date'])

                # 超期筛选
                if filters.get('overdue_filter'):
                    today = date.today()
                    overdue_filter = filters['overdue_filter']

                    if overdue_filter == 'overdue':
                        # 仅超期：截止日期已过且未完成
                        query = query.filter(
                            AnomalyTreatment.status.in_(['pending', 'processing']),
                            AnomalyTreatment.due_date.isnot(None),
                            AnomalyTreatment.due_date < today
                        )
                    elif overdue_filter == 'due_soon':
                        # 即将超期：3天内到期
                        three_days_later = today + timedelta(days=3)
                        query = query.filter(
                            AnomalyTreatment.status.in_(['pending', 'processing']),
                            AnomalyTreatment.due_date.isnot(None),
                            AnomalyTreatment.due_date >= today,
                            AnomalyTreatment.due_date <= three_days_later
                        )
                    elif overdue_filter == 'not_overdue':
                        # 未超期
                        query = query.filter(
                            or_(
                                AnomalyTreatment.due_date.is_(None),
                                AnomalyTreatment.due_date >= today,
                                AnomalyTreatment.status.in_(['resolved', 'closed'])
                            )
                        )

            # 排序：超期的优先，然后按优先级，最后按创建时间
            today = date.today()
            overdue_order = db.case(
                (and_(
                    AnomalyTreatment.due_date.isnot(None),
                    AnomalyTreatment.due_date < today,
                    AnomalyTreatment.status.in_(['pending', 'processing'])
                ), 0),
                else_=1
            )
            priority_order = db.case(
                (AnomalyTreatment.priority == 'urgent', 1),
                (AnomalyTreatment.priority == 'high', 2),
                (AnomalyTreatment.priority == 'normal', 3),
                (AnomalyTreatment.priority == 'low', 4),
                else_=5
            )
            query = query.order_by(overdue_order, priority_order, AnomalyTreatment.created_at.desc())

            # 分页
            pagination = query.paginate(page=page, per_page=page_size, error_out=False)

            # 转换为字典并添加额外信息
            treatments = []
            for treatment in pagination.items:
                treatment_dict = treatment.to_dict()

                # 计算已开启天数
                if treatment.status not in ['resolved', 'closed']:
                    days_open = (datetime.now() - treatment.created_at).days
                    treatment_dict['days_open'] = days_open
                else:
                    if treatment.resolved_at:
                        days_open = (treatment.resolved_at - treatment.created_at).days
                        treatment_dict['days_open'] = days_open

                # 计算超期状态
                treatment.calculate_overdue()
                treatment_dict['is_overdue'] = treatment.is_overdue
                treatment_dict['overdue_days'] = treatment.overdue_days

                treatments.append(treatment_dict)

            return {
                'success': True,
                'data': treatments,
                'pagination': {
                    'page': pagination.page,
                    'page_size': pagination.per_page,
                    'total': pagination.total,
                    'total_pages': pagination.pages,
                    'has_next': pagination.has_next,
                    'has_prev': pagination.has_prev
                }
            }

        except Exception as e:
            return {'success': False, 'message': f'查询失败: {str(e)}'}

    @staticmethod
    def get_statistics(filters=None):
        """
        获取异常处理统计数据

        Args:
            filters: 筛选条件字典

        Returns:
            dict: 包含success状态和statistics数据
        """
        try:
            query = AnomalyTreatment.query

            # 应用筛选条件
            if filters:
                if filters.get('start_date'):
                    query = query.filter(AnomalyTreatment.created_at >= filters['start_date'])
                if filters.get('end_date'):
                    query = query.filter(AnomalyTreatment.created_at <= filters['end_date'])

            # 总数统计
            total = query.count()
            pending = query.filter(AnomalyTreatment.status == 'pending').count()
            processing = query.filter(AnomalyTreatment.status == 'processing').count()
            resolved = query.filter(AnomalyTreatment.status == 'resolved').count()
            closed = query.filter(AnomalyTreatment.status == 'closed').count()

            # 优先级统计
            by_priority = {
                'urgent': query.filter(AnomalyTreatment.priority == 'urgent').count(),
                'high': query.filter(AnomalyTreatment.priority == 'high').count(),
                'normal': query.filter(AnomalyTreatment.priority == 'normal').count(),
                'low': query.filter(AnomalyTreatment.priority == 'low').count()
            }

            # 计算平均解决时间（天）
            resolved_treatments = query.filter(
                and_(
                    AnomalyTreatment.status.in_(['resolved', 'closed']),
                    AnomalyTreatment.resolved_at.isnot(None)
                )
            ).all()

            if resolved_treatments:
                total_days = sum([
                    (t.resolved_at - t.created_at).days
                    for t in resolved_treatments
                ])
                avg_resolution_days = round(total_days / len(resolved_treatments), 1)
            else:
                avg_resolution_days = 0

            # 解决率
            resolution_rate = round((resolved + closed) / total * 100, 1) if total > 0 else 0

            # 按责任人统计
            by_assigned = db.session.query(
                AnomalyTreatment.assigned_to,
                func.count(AnomalyTreatment.id).label('count'),
                func.sum(
                    db.case(
                        (AnomalyTreatment.status.in_(['resolved', 'closed']), 1),
                        else_=0
                    )
                ).label('resolved')
            ).filter(
                AnomalyTreatment.assigned_to.isnot(None)
            ).group_by(
                AnomalyTreatment.assigned_to
            ).all()

            by_assigned_list = [
                {
                    'name': item.assigned_to,
                    'count': item.count,
                    'resolved': int(item.resolved) if item.resolved else 0
                }
                for item in by_assigned
            ]

            return {
                'success': True,
                'statistics': {
                    'total': total,
                    'pending': pending,
                    'processing': processing,
                    'resolved': resolved,
                    'closed': closed,
                    'urgent': by_priority['urgent'],
                    'high': by_priority['high'],
                    'avg_resolution_days': avg_resolution_days,
                    'resolution_rate': resolution_rate,
                    'by_priority': by_priority,
                    'by_assigned': by_assigned_list
                }
            }

        except Exception as e:
            return {'success': False, 'message': f'统计失败: {str(e)}'}

    @staticmethod
    def verify_treatment(treatment_id, verification_data):
        """
        验证整改效果

        Args:
            treatment_id: 处理记录ID
            verification_data: 验证数据字典

        Returns:
            dict: 包含success状态和treatment数据
        """
        try:
            treatment = AnomalyTreatment.query.get(treatment_id)
            if not treatment:
                return {'success': False, 'message': '处理记录不存在'}

            # 更新验证信息
            treatment.verification_date = verification_data.get('verification_date', datetime.now().date())
            treatment.verification_result = verification_data.get('verification_result')
            treatment.effectiveness_score = verification_data.get('effectiveness_score')

            # 自动将状态更新为resolved
            if treatment.status == 'processing':
                treatment.status = 'resolved'
                treatment.resolved_at = datetime.now()

            treatment.updated_at = datetime.now()
            db.session.commit()

            return {
                'success': True,
                'message': '验证成功',
                'treatment': treatment.to_dict()
            }

        except Exception as e:
            db.session.rollback()
            return {'success': False, 'message': f'验证失败: {str(e)}'}


class TreatmentTemplateService:
    """整改措施模板服务类"""

    @staticmethod
    def list_templates(filters=None):
        """
        查询整改措施模板列表

        Args:
            filters: 筛选条件字典

        Returns:
            dict: 包含success状态和templates列表
        """
        try:
            query = TreatmentTemplate.query

            # 应用筛选条件
            if filters:
                if filters.get('category'):
                    query = query.filter(TreatmentTemplate.category == filters['category'])

                if filters.get('anomaly_type'):
                    query = query.filter(TreatmentTemplate.anomaly_type == filters['anomaly_type'])

            # 排序：按使用次数和效果评分
            query = query.order_by(
                TreatmentTemplate.usage_count.desc(),
                TreatmentTemplate.avg_effectiveness.desc()
            )

            templates = [t.to_dict() for t in query.all()]

            return {
                'success': True,
                'templates': templates
            }

        except Exception as e:
            return {'success': False, 'message': f'查询失败: {str(e)}'}

    @staticmethod
    def create_template(data):
        """
        创建整改措施模板

        Args:
            data: 模板数据字典

        Returns:
            dict: 包含success状态和template数据
        """
        try:
            template = TreatmentTemplate(
                category=data.get('category'),
                anomaly_type=data.get('anomaly_type'),
                title=data.get('title'),
                description=data.get('description'),
                estimated_cost=data.get('estimated_cost'),
                estimated_duration=data.get('estimated_duration')
            )

            db.session.add(template)
            db.session.commit()

            return {
                'success': True,
                'message': '创建成功',
                'template': template.to_dict()
            }

        except Exception as e:
            db.session.rollback()
            return {'success': False, 'message': f'创建失败: {str(e)}'}
