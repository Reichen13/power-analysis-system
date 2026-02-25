"""
异常处理工作流数据模型

包含两个模型：
1. AnomalyTreatment - 异常处理记录
2. TreatmentTemplate - 整改措施模板
"""

from app import db
from datetime import datetime, date


class AnomalyTreatment(db.Model):
    """异常处理记录模型"""
    __tablename__ = 'anomaly_treatments'

    id = db.Column(db.Integer, primary_key=True)

    # 关联信息
    meter_id = db.Column(db.Integer, db.ForeignKey('meters.id', ondelete='CASCADE'), nullable=False)
    anomaly_date = db.Column(db.String(10), nullable=False)  # YYYY-MM-DD

    # 异常信息
    anomaly_type = db.Column(db.String(50))  # continuous_high, sudden_increase, extreme_value等
    anomaly_consumption = db.Column(db.Numeric(10, 2))  # 异常用电量
    anomaly_z_score = db.Column(db.Numeric(6, 2))  # Z-Score值
    anomaly_description = db.Column(db.Text)  # 异常描述

    # === 新增：根本原因分类（RCA）===
    root_cause_category = db.Column(db.String(50))  # seasonal/equipment/human/management/unknown
    root_cause_subcategory = db.Column(db.String(50))  # 子分类
    root_cause_confirmed = db.Column(db.Boolean, default=False)  # 是否已现场确认
    root_cause_notes = db.Column(db.Text)  # 原因确认说明

    # === 新增：基准数据（用于效果验证）===
    baseline_consumption = db.Column(db.Numeric(10, 2))  # 异常前基准用电量
    baseline_period = db.Column(db.String(50))  # 基准期间（如：2024-01至2024-03平均）
    detection_threshold = db.Column(db.Numeric(4, 2))  # 检测时使用的阈值

    # 处理状态
    status = db.Column(db.String(20), nullable=False, default='pending')  # pending/processing/resolved/closed
    priority = db.Column(db.String(20), default='normal')  # low/normal/high/urgent

    # === 新增：处理期限和超期管理 ===
    due_date = db.Column(db.Date)  # 处理期限
    is_overdue = db.Column(db.Boolean, default=False)  # 是否超期
    overdue_days = db.Column(db.Integer, default=0)  # 超期天数

    # 处理信息
    assigned_to = db.Column(db.String(100))  # 责任人
    treatment_plan = db.Column(db.Text)  # 整改计划
    treatment_actions = db.Column(db.Text)  # 已采取的措施
    treatment_cost = db.Column(db.Numeric(10, 2))  # 整改成本

    # 验证信息
    verification_date = db.Column(db.Date)  # 验证日期
    verification_result = db.Column(db.Text)  # 验证结果
    effectiveness_score = db.Column(db.Integer)  # 整改效果评分 1-5

    # === 新增：效果量化验证 ===
    post_treatment_consumption = db.Column(db.Numeric(10, 2))  # 整改后用电量
    post_treatment_period = db.Column(db.String(50))  # 整改后验证期间
    consumption_reduction = db.Column(db.Numeric(10, 2))  # 用电量减少值
    consumption_reduction_rate = db.Column(db.Numeric(5, 2))  # 用电量减少率(%)
    cost_savings_monthly = db.Column(db.Numeric(10, 2))  # 月节省金额
    cost_savings_annual = db.Column(db.Numeric(10, 2))  # 年化节省金额
    payback_months = db.Column(db.Numeric(5, 1))  # 投资回收期（月）
    roi = db.Column(db.Numeric(6, 2))  # 投资回报率(%)

    # === 新增：二次验证 ===
    second_verification_date = db.Column(db.Date)  # 二次验证日期
    second_verification_result = db.Column(db.Text)  # 二次验证结果
    second_effectiveness_score = db.Column(db.Integer)  # 二次效果评分
    effectiveness_trend = db.Column(db.String(20))  # improving/stable/declining

    # 备注
    notes = db.Column(db.Text)  # 备注
    attachments = db.Column(db.Text)  # 附件路径（JSON格式）

    # 时间戳
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    resolved_at = db.Column(db.DateTime)  # 解决时间

    # 关系
    meter = db.relationship('Meter', backref=db.backref('treatments', lazy='dynamic'))

    def calculate_overdue(self):
        """计算是否超期及超期天数"""
        if self.due_date and self.status in ['pending', 'processing']:
            today = date.today()
            if today > self.due_date:
                self.is_overdue = True
                self.overdue_days = (today - self.due_date).days
            else:
                self.is_overdue = False
                self.overdue_days = 0
        return self.is_overdue

    def calculate_effect_metrics(self, post_consumption, unit_price=0.8):
        """
        计算效果量化指标

        Args:
            post_consumption: 整改后用电量
            unit_price: 电价（元/kWh），默认0.8
        """
        if self.baseline_consumption and post_consumption:
            baseline = float(self.baseline_consumption)
            post = float(post_consumption)

            self.post_treatment_consumption = post
            self.consumption_reduction = baseline - post
            self.consumption_reduction_rate = ((baseline - post) / baseline * 100) if baseline > 0 else 0
            self.cost_savings_monthly = (baseline - post) * unit_price
            self.cost_savings_annual = self.cost_savings_monthly * 12

            if self.treatment_cost and float(self.treatment_cost) > 0:
                self.payback_months = float(self.treatment_cost) / float(self.cost_savings_monthly) if self.cost_savings_monthly > 0 else None
                self.roi = (float(self.cost_savings_annual) / float(self.treatment_cost) * 100) if self.treatment_cost else None

    def to_dict(self):
        """转换为字典"""
        # 计算超期状态
        self.calculate_overdue()

        return {
            'id': self.id,
            'meter_id': self.meter_id,
            'meter_no': self.meter.meter_no if self.meter else None,
            'meter_type': self.meter.meter_type if self.meter else None,
            'location': self.meter.location if self.meter else None,
            'community_name': self.meter.community.name if self.meter and self.meter.community else None,
            'anomaly_date': self.anomaly_date,
            'anomaly_type': self.anomaly_type,
            'anomaly_consumption': float(self.anomaly_consumption) if self.anomaly_consumption else None,
            'anomaly_z_score': float(self.anomaly_z_score) if self.anomaly_z_score else None,
            'anomaly_description': self.anomaly_description,

            # 根本原因分类
            'root_cause_category': self.root_cause_category,
            'root_cause_subcategory': self.root_cause_subcategory,
            'root_cause_confirmed': self.root_cause_confirmed,
            'root_cause_notes': self.root_cause_notes,

            # 基准数据
            'baseline_consumption': float(self.baseline_consumption) if self.baseline_consumption else None,
            'baseline_period': self.baseline_period,
            'detection_threshold': float(self.detection_threshold) if self.detection_threshold else None,

            # 状态和期限
            'status': self.status,
            'priority': self.priority,
            'due_date': self.due_date.strftime('%Y-%m-%d') if self.due_date else None,
            'is_overdue': self.is_overdue,
            'overdue_days': self.overdue_days,

            # 处理信息
            'assigned_to': self.assigned_to,
            'treatment_plan': self.treatment_plan,
            'treatment_actions': self.treatment_actions,
            'treatment_cost': float(self.treatment_cost) if self.treatment_cost else None,

            # 验证信息
            'verification_date': self.verification_date.strftime('%Y-%m-%d') if self.verification_date else None,
            'verification_result': self.verification_result,
            'effectiveness_score': self.effectiveness_score,

            # 效果量化
            'post_treatment_consumption': float(self.post_treatment_consumption) if self.post_treatment_consumption else None,
            'post_treatment_period': self.post_treatment_period,
            'consumption_reduction': float(self.consumption_reduction) if self.consumption_reduction else None,
            'consumption_reduction_rate': float(self.consumption_reduction_rate) if self.consumption_reduction_rate else None,
            'cost_savings_monthly': float(self.cost_savings_monthly) if self.cost_savings_monthly else None,
            'cost_savings_annual': float(self.cost_savings_annual) if self.cost_savings_annual else None,
            'payback_months': float(self.payback_months) if self.payback_months else None,
            'roi': float(self.roi) if self.roi else None,

            # 二次验证
            'second_verification_date': self.second_verification_date.strftime('%Y-%m-%d') if self.second_verification_date else None,
            'second_verification_result': self.second_verification_result,
            'second_effectiveness_score': self.second_effectiveness_score,
            'effectiveness_trend': self.effectiveness_trend,

            # 其他
            'notes': self.notes,
            'attachments': self.attachments,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None,
            'resolved_at': self.resolved_at.strftime('%Y-%m-%d %H:%M:%S') if self.resolved_at else None,
        }

    def __repr__(self):
        return f'<AnomalyTreatment {self.id}: Meter {self.meter_id} - {self.status}>'


class TreatmentTemplate(db.Model):
    """整改措施模板模型"""
    __tablename__ = 'treatment_templates'

    id = db.Column(db.Integer, primary_key=True)

    # 分类
    category = db.Column(db.String(50), nullable=False)  # 电表类型（照明、电梯、水泵等）
    anomaly_type = db.Column(db.String(50), nullable=False)  # 适用的异常类型

    # 方案
    title = db.Column(db.String(200), nullable=False)  # 方案标题
    description = db.Column(db.Text, nullable=False)  # 详细描述
    estimated_cost = db.Column(db.Numeric(10, 2))  # 预估成本
    estimated_duration = db.Column(db.String(50))  # 预估工期

    # 统计
    usage_count = db.Column(db.Integer, default=0)  # 使用次数
    avg_effectiveness = db.Column(db.Numeric(3, 2))  # 平均效果评分

    # 时间
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'category': self.category,
            'anomaly_type': self.anomaly_type,
            'title': self.title,
            'description': self.description,
            'estimated_cost': float(self.estimated_cost) if self.estimated_cost else None,
            'estimated_duration': self.estimated_duration,
            'usage_count': self.usage_count,
            'avg_effectiveness': float(self.avg_effectiveness) if self.avg_effectiveness else None,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None,
        }

    def __repr__(self):
        return f'<TreatmentTemplate {self.id}: {self.title}>'
