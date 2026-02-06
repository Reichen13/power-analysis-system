"""
创建异常处理工作流相关表

执行方式：
python scripts/create_treatment_tables.py
"""

import sys
import os

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db
from app.models import AnomalyTreatment, TreatmentTemplate

def create_treatment_tables():
    """创建异常处理工作流表"""
    app = create_app()

    with app.app_context():
        print("开始创建异常处理工作流表...")

        # 创建表
        db.create_all()

        print("✅ 表创建成功！")
        print(f"✅ anomaly_treatments 表已创建")
        print(f"✅ treatment_templates 表已创建")

        # 添加一些初始模板数据
        print("\n添加初始模板数据...")

        templates = [
            {
                'category': '照明',
                'anomaly_type': 'continuous_high',
                'title': '检查照明回路是否有持续常亮灯具',
                'description': '适用于照明电表长期高耗用的情况。\n\n排查步骤：\n1. 检查是否有24小时常亮灯具\n2. 检查光控、时控开关是否失灵\n3. 检查是否有违规私接照明设备\n\n预期效果：降低15-30%用电量',
                'estimated_cost': 500.00,
                'estimated_duration': '1-2天'
            },
            {
                'category': '照明',
                'anomaly_type': 'sudden_increase',
                'title': '排查是否新增照明设备或故障',
                'description': '适用于照明用电突然大幅增加的情况。\n\n排查步骤：\n1. 检查是否有新增灯具\n2. 检查镇流器、启辉器是否故障\n3. 检查线路是否有漏电\n\n预期效果：恢复正常用电',
                'estimated_cost': 800.00,
                'estimated_duration': '1天'
            },
            {
                'category': '电梯',
                'anomaly_type': 'continuous_high',
                'title': '电梯节能改造',
                'description': '适用于电梯用电长期偏高的情况。\n\n改造方案：\n1. 加装能量回馈装置\n2. 更换节能型曳引机\n3. 优化电梯运行模式\n\n预期效果：降低20-40%用电量',
                'estimated_cost': 15000.00,
                'estimated_duration': '3-5天'
            },
            {
                'category': '水泵',
                'anomaly_type': 'continuous_high',
                'title': '水泵变频改造',
                'description': '适用于水泵用电长期偏高的情况。\n\n改造方案：\n1. 加装变频控制系统\n2. 根据实际需求调节转速\n3. 避免大马拉小车现象\n\n预期效果：降低30-50%用电量',
                'estimated_cost': 8000.00,
                'estimated_duration': '2-3天'
            },
            {
                'category': '通用',
                'anomaly_type': 'extreme_value',
                'title': '检查电表计量准确性',
                'description': '适用于出现极端异常值的情况。\n\n排查步骤：\n1. 检查电表是否故障\n2. 检查表底度数是否正常\n3. 必要时申请电力公司校验\n\n预期效果：排除计量误差',
                'estimated_cost': 0.00,
                'estimated_duration': '1-2天'
            },
            {
                'category': '配电设备',
                'anomaly_type': 'continuous_high',
                'title': '更换老化配电设备',
                'description': '适用于设备老化导致的能耗增加。\n\n改造方案：\n1. 更换老化配电箱\n2. 更换老化线缆\n3. 加装节能型变压器\n\n预期效果：降低10-20%线损',
                'estimated_cost': 5000.00,
                'estimated_duration': '2-3天'
            }
        ]

        for template_data in templates:
            # 检查是否已存在
            existing = TreatmentTemplate.query.filter_by(
                category=template_data['category'],
                anomaly_type=template_data['anomaly_type'],
                title=template_data['title']
            ).first()

            if not existing:
                template = TreatmentTemplate(**template_data)
                db.session.add(template)
                print(f"  ✅ 添加模板: {template_data['title']}")

        db.session.commit()

        print("\n🎉 所有操作完成！")
        print(f"📊 共添加 {len(templates)} 个初始模板")

if __name__ == '__main__':
    create_treatment_tables()
