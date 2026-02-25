"""
数据库迁移脚本：添加异常处理模型的新字段

运行方式：
cd backend
python scripts/migrate_anomaly_treatment.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db
from sqlalchemy import text

def migrate():
    """执行数据库迁移"""
    app = create_app()

    with app.app_context():
        # 检查表是否存在
        inspector = db.inspect(db.engine)
        if 'anomaly_treatments' not in inspector.get_table_names():
            print("表 anomaly_treatments 不存在，将创建所有表...")
            db.create_all()
            print("所有表创建完成")
            return

        # 获取现有列
        existing_columns = [col['name'] for col in inspector.get_columns('anomaly_treatments')]
        print(f"现有列: {existing_columns}")

        # 需要添加的新列
        new_columns = [
            # 根本原因分类
            ("root_cause_category", "VARCHAR(50)"),
            ("root_cause_subcategory", "VARCHAR(50)"),
            ("root_cause_confirmed", "BOOLEAN DEFAULT 0"),
            ("root_cause_notes", "TEXT"),

            # 基准数据
            ("baseline_consumption", "NUMERIC(10, 2)"),
            ("baseline_period", "VARCHAR(50)"),
            ("detection_threshold", "NUMERIC(4, 2)"),

            # 处理期限
            ("due_date", "DATE"),
            ("is_overdue", "BOOLEAN DEFAULT 0"),
            ("overdue_days", "INTEGER DEFAULT 0"),

            # 效果量化
            ("post_treatment_consumption", "NUMERIC(10, 2)"),
            ("post_treatment_period", "VARCHAR(50)"),
            ("consumption_reduction", "NUMERIC(10, 2)"),
            ("consumption_reduction_rate", "NUMERIC(5, 2)"),
            ("cost_savings_monthly", "NUMERIC(10, 2)"),
            ("cost_savings_annual", "NUMERIC(10, 2)"),
            ("payback_months", "NUMERIC(5, 1)"),
            ("roi", "NUMERIC(6, 2)"),

            # 二次验证
            ("second_verification_date", "DATE"),
            ("second_verification_result", "TEXT"),
            ("second_effectiveness_score", "INTEGER"),
            ("effectiveness_trend", "VARCHAR(20)"),
        ]

        # 添加缺失的列
        added_columns = []
        for col_name, col_type in new_columns:
            if col_name not in existing_columns:
                try:
                    sql = f"ALTER TABLE anomaly_treatments ADD COLUMN {col_name} {col_type}"
                    db.session.execute(text(sql))
                    added_columns.append(col_name)
                    print(f"  添加列: {col_name}")
                except Exception as e:
                    print(f"  添加列 {col_name} 失败: {e}")

        db.session.commit()

        if added_columns:
            print(f"\n成功添加 {len(added_columns)} 个新列")
        else:
            print("\n所有列已存在，无需迁移")


if __name__ == '__main__':
    print("开始数据库迁移...")
    migrate()
    print("迁移完成")
