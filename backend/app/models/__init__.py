from app import db
from datetime import datetime

class Community(db.Model):
    """小区模型"""
    __tablename__ = 'communities'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True, index=True, comment='小区名称')  # 索引：按名称搜索
    area = db.Column(db.Float, nullable=False, comment='管理面积（平方米）')
    building_type = db.Column(db.String(50), index=True, comment='建筑类型')  # 索引：按类型筛选
    address = db.Column(db.String(200), comment='地址')
    created_at = db.Column(db.DateTime, default=datetime.now, index=True, comment='创建时间')  # 索引：按创建时间排序
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    # 关联关系
    meters = db.relationship('Meter', backref='community', lazy='dynamic', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'area': self.area,
            'building_type': self.building_type,
            'address': self.address,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None
        }


class Meter(db.Model):
    """电表模型（扩展多维标签）"""
    __tablename__ = 'meters'

    id = db.Column(db.Integer, primary_key=True)
    meter_no = db.Column(db.String(50), nullable=False, unique=True, index=True, comment='电表编号')  # 索引：按编号查询
    community_id = db.Column(db.Integer, db.ForeignKey('communities.id'), nullable=False, index=True, comment='所属小区')  # 索引：按小区筛选
    meter_type = db.Column(db.String(50), nullable=False, index=True, comment='电表类型')  # 索引：按类型筛选
    location = db.Column(db.String(200), comment='安装位置')
    description = db.Column(db.String(500), comment='备注说明')
    is_active = db.Column(db.Boolean, default=True, index=True, comment='是否启用')  # 索引：筛选启用的表

    # 多维标签系统（新增字段）
    function_tags = db.Column(db.String(200), comment='功能标签（逗号分隔）：照明,电梯,水泵,消防,空调,弱电等')
    area_tag = db.Column(db.String(100), index=True, comment='区域标签：地下室,大堂,园林,楼层,商铺等')
    control_mode = db.Column(db.String(50), index=True, comment='控制方式：24h常开,时控,感应,人工')
    cost_attribute = db.Column(db.String(50), index=True, comment='成本属性：刚性成本,可优化,可回收')
    importance_level = db.Column(db.String(20), comment='重要等级：高,中,低')
    responsible_person = db.Column(db.String(50), comment='责任人')
    maintenance_cycle = db.Column(db.String(50), comment='维护周期：每日,每周,每月,每季度')

    created_at = db.Column(db.DateTime, default=datetime.now, comment='创建时间')
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    # 关联关系
    records = db.relationship('PowerRecord', backref='meter', lazy='dynamic', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'meter_no': self.meter_no,
            'community_id': self.community_id,
            'community_name': self.community.name if self.community else None,
            'meter_type': self.meter_type,
            'location': self.location,
            'description': self.description,
            'is_active': self.is_active,
            # 多维标签
            'function_tags': self.function_tags.split(',') if self.function_tags else [],
            'area_tag': self.area_tag,
            'control_mode': self.control_mode,
            'cost_attribute': self.cost_attribute,
            'importance_level': self.importance_level,
            'responsible_person': self.responsible_person,
            'maintenance_cycle': self.maintenance_cycle,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None
        }


class PowerRecord(db.Model):
    """用电记录模型"""
    __tablename__ = 'power_records'

    id = db.Column(db.Integer, primary_key=True)
    meter_id = db.Column(db.Integer, db.ForeignKey('meters.id'), nullable=False, index=True, comment='电表ID')  # 索引：按电表查询
    record_date = db.Column(db.Date, nullable=False, index=True, comment='记录日期（年月）')  # 索引：按日期范围查询
    consumption = db.Column(db.Float, nullable=False, comment='用电量（kWh）')
    amount = db.Column(db.Float, nullable=False, comment='电费金额（元）')
    peak_consumption = db.Column(db.Float, comment='峰期用电量')
    valley_consumption = db.Column(db.Float, comment='谷期用电量')
    import_batch = db.Column(db.String(100), index=True, comment='导入批次号')  # 索引：按批次查询
    created_at = db.Column(db.DateTime, default=datetime.now, comment='创建时间')

    # 联合唯一约束和组合索引
    __table_args__ = (
        db.UniqueConstraint('meter_id', 'record_date', name='uix_meter_date'),
        db.Index('idx_meter_date', 'meter_id', 'record_date'),  # 组合索引：单表历史数据查询
        db.Index('idx_date_meter', 'record_date', 'meter_id'),  # 组合索引：某日所有表数据查询
    )

    def to_dict(self):
        return {
            'id': self.id,
            'meter_id': self.meter_id,
            'meter_no': self.meter.meter_no if self.meter else None,
            'record_date': self.record_date.strftime('%Y-%m-%d'),
            'consumption': self.consumption,
            'amount': self.amount,
            'peak_consumption': self.peak_consumption,
            'valley_consumption': self.valley_consumption,
            'import_batch': self.import_batch,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }


class IncomeRecord(db.Model):
    """电费收入记录模型（用于第三层分析）"""
    __tablename__ = 'income_records'

    id = db.Column(db.Integer, primary_key=True)
    community_id = db.Column(db.Integer, db.ForeignKey('communities.id'), nullable=False, index=True, comment='所属小区')  # 索引：按小区查询
    record_date = db.Column(db.Date, nullable=False, index=True, comment='记录日期（年月）')  # 索引：按日期范围查询
    income_type = db.Column(db.String(50), nullable=False, index=True, comment='收入类型')  # 索引：按收入类型筛选
    amount = db.Column(db.Float, nullable=False, comment='收入金额（元）')
    meter_id = db.Column(db.Integer, db.ForeignKey('meters.id'), index=True, comment='关联电表ID')  # 索引：按电表查询
    consumption = db.Column(db.Float, comment='用电量（kWh）')
    unit_price = db.Column(db.Float, comment='单价（元/kWh）')
    customer_name = db.Column(db.String(100), comment='客户名称')
    description = db.Column(db.String(500), comment='说明')
    created_at = db.Column(db.DateTime, default=datetime.now, comment='创建时间')
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    # 关联关系
    community = db.relationship('Community', backref='income_records')
    meter = db.relationship('Meter', backref='income_records')

    # 组合索引：常见查询场景
    __table_args__ = (
        db.Index('idx_community_date', 'community_id', 'record_date'),  # 小区月度收入查询
        db.Index('idx_date_type', 'record_date', 'income_type'),  # 按时间和类型统计
    )

    def to_dict(self):
        return {
            'id': self.id,
            'community_id': self.community_id,
            'community_name': self.community.name if self.community else None,
            'record_date': self.record_date.strftime('%Y-%m-%d'),
            'income_type': self.income_type,
            'amount': self.amount,
            'meter_id': self.meter_id,
            'meter_no': self.meter.meter_no if self.meter else None,
            'consumption': self.consumption,
            'unit_price': self.unit_price,
            'customer_name': self.customer_name,
            'description': self.description,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None
        }

# 导入异常处理工作流模型
from app.models.anomaly_treatment import AnomalyTreatment, TreatmentTemplate
