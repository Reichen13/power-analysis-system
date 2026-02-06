"""
初始化数据库脚本
确保所有表都按照最新的模型定义创建
"""
import os
import sys

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import Community, Meter, PowerRecord, IncomeRecord

def init_database():
    """初始化数据库，创建所有表"""
    app = create_app()

    with app.app_context():
        # 删除所有表（如果存在）
        print("正在删除旧表...")
        db.drop_all()

        # 创建所有表
        print("正在创建新表...")
        db.create_all()

        # 验证表是否创建成功
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()

        print(f"\n✓ 数据库初始化成功！")
        print(f"已创建 {len(tables)} 个表:")
        for table in tables:
            columns = inspector.get_columns(table)
            print(f"  - {table} ({len(columns)} 列)")
            for col in columns:
                print(f"    · {col['name']} ({col['type']})")

        print("\n数据库文件位置:", os.path.abspath('power_analysis.db'))

        # 检查数据库文件大小
        if os.path.exists('power_analysis.db'):
            size = os.path.getsize('power_analysis.db')
            print(f"数据库文件大小: {size} 字节")
            if size > 0:
                print("✓ 数据库文件正常创建")
            else:
                print("✗ 警告：数据库文件大小为0")

if __name__ == '__main__':
    init_database()
