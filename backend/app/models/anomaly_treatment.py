"""
异常处理工作流数据模型

包含两个模型：
1. AnomalyTreatment - 异常处理记录
2. TreatmentTemplate - 整改措施模板
"""

from app import db
from datetime import datetime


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

    # 处理状态
    status = db.Column(db.String(20), nullable=False, default='pending')  # pending/processing/resolved/closed
    priority = db.Column(db.String(20), default='normal')  # low/normal/high/urgent

    # 处理信息
    assigned_to = db.Column(db.String(100))  # 责任人
    treatment_plan = db.Column(db.Text)  # 整改计划
    treatment_actions = db.Column(db.Text)  # 已采取的措施
    treatment_cost = db.Column(db.Numeric(10, 2))  # 整改成本

    # 验证信息
    verification_date = db.Column(db.Date)  # 验证日期
    verification_result = db.Column(db.Text)  # 验证结果
    effectiveness_score = db.Column(db.Integer)  # 整改效果评分 1-5

    # 备注
    notes = db.Column(db.Text)  # 备注
    attachments = db.Column(db.Text)  # 附件路径（JSON格式）

    # 时间戳
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    resolved_at = db.Column(db.DateTime)  # 解决时间

    # 关系
    meter = db.relationship('Meter', backref=db.backref('treatments', lazy='dynamic'))

    def to_dict(self):
        """转换为字典"""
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
            'status': self.status,
            'priority': self.priority,
            'assigned_to': self.assigned_to,
            'treatment_plan': self.treatment_plan,
            'treatment_actions': self.treatment_actions,
            'treatment_cost': float(self.treatment_cost) if self.treatment_cost else None,
            'verification_date': self.verification_date.strftime('%Y-%m-%d') if self.verification_date else None,
            'verification_result': self.verification_result,
            'effectiveness_score': self.effectiveness_score,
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
