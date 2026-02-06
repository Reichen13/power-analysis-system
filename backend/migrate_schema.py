"""
数据库表结构迁移脚本
用途：为现有数据库添加新字段和索引
"""
from app import create_app, db
from sqlalchemy import text

def migrate_schema():
    """迁移数据库表结构"""
    app = create_app()

    with app.app_context():
        print("开始数据库表结构迁移...")

        # 获取当前数据库引擎
        engine = db.engine

        # 检查是否是SQLite数据库
        if 'sqlite' in str(engine.url):
            print("检测到SQLite数据库，使用SQLite语法...")
            migrate_sqlite(engine)
        else:
            print("检测到PostgreSQL数据库，使用PostgreSQL语法...")
            migrate_postgresql(engine)

        print("✅ 数据库表结构迁移完成！")


def migrate_sqlite(engine):
    """SQLite数据库迁移"""
    with engine.connect() as conn:
        # 为Meter表添加新字段
        alter_commands = [
            # 多维标签字段
            "ALTER TABLE meters ADD COLUMN function_tags VARCHAR(200)",
            "ALTER TABLE meters ADD COLUMN area_tag VARCHAR(100)",
            "ALTER TABLE meters ADD COLUMN control_mode VARCHAR(50)",
            "ALTER TABLE meters ADD COLUMN cost_attribute VARCHAR(50)",
            "ALTER TABLE meters ADD COLUMN importance_level VARCHAR(20)",
            "ALTER TABLE meters ADD COLUMN responsible_person VARCHAR(50)",
            "ALTER TABLE meters ADD COLUMN maintenance_cycle VARCHAR(50)",
        ]

        for cmd in alter_commands:
            try:
                conn.execute(text(cmd))
                conn.commit()
                print(f"✓ 执行成功: {cmd[:50]}...")
            except Exception as e:
                if 'duplicate column name' in str(e).lower() or 'already exists' in str(e).lower():
                    print(f"⊙ 字段已存在，跳过: {cmd[:50]}...")
                else:
                    print(f"✗ 执行失败: {cmd[:50]}...")
                    print(f"  错误信息: {e}")

        # SQLite不支持直接添加索引到已有列，需要重建表
        print("\n注意: SQLite的索引优化需要在重新创建表时生效")
        print("建议：如果数据量不大，可以删除power_analysis.db后重新运行init_database.py")


def migrate_postgresql(engine):
    """PostgreSQL数据库迁移"""
    with engine.connect() as conn:
        # 为Meter表添加新字段
        alter_commands = [
            # 多维标签字段
            "ALTER TABLE meters ADD COLUMN IF NOT EXISTS function_tags VARCHAR(200)",
            "ALTER TABLE meters ADD COLUMN IF NOT EXISTS area_tag VARCHAR(100)",
            "ALTER TABLE meters ADD COLUMN IF NOT EXISTS control_mode VARCHAR(50)",
            "ALTER TABLE meters ADD COLUMN IF NOT EXISTS cost_attribute VARCHAR(50)",
            "ALTER TABLE meters ADD COLUMN IF NOT EXISTS importance_level VARCHAR(20)",
            "ALTER TABLE meters ADD COLUMN IF NOT EXISTS responsible_person VARCHAR(50)",
            "ALTER TABLE meters ADD COLUMN IF NOT EXISTS maintenance_cycle VARCHAR(50)",
        ]

        # 创建索引
        index_commands = [
            "CREATE INDEX IF NOT EXISTS idx_meters_area_tag ON meters(area_tag)",
            "CREATE INDEX IF NOT EXISTS idx_meters_control_mode ON meters(control_mode)",
            "CREATE INDEX IF NOT EXISTS idx_meters_cost_attribute ON meters(cost_attribute)",
            "CREATE INDEX IF NOT EXISTS idx_communities_name ON communities(name)",
            "CREATE INDEX IF NOT EXISTS idx_communities_building_type ON communities(building_type)",
            "CREATE INDEX IF NOT EXISTS idx_communities_created_at ON communities(created_at)",
        ]

        all_commands = alter_commands + index_commands

        for cmd in all_commands:
            try:
                conn.execute(text(cmd))
                conn.commit()
                print(f"✓ 执行成功: {cmd[:60]}...")
            except Exception as e:
                print(f"✗ 执行失败: {cmd[:60]}...")
                print(f"  错误信息: {e}")


if __name__ == '__main__':
    try:
        migrate_schema()
    except Exception as e:
        print(f"\n❌ 迁移过程出错: {e}")
        import traceback
        traceback.print_exc()
