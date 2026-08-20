#!/usr/bin/env python3
"""
SQLite to PostgreSQL 数据迁移脚本

用途：将现有 SQLite 数据库迁移到 PostgreSQL
作者：Claude Code
日期：2026-02-06
"""

import os
import sys
import sqlite3
import psycopg2
from psycopg2 import sql
from datetime import datetime
import argparse

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class DatabaseMigrator:
    """数据库迁移工具类"""

    def __init__(self, sqlite_db_path, pg_config):
        """
        初始化迁移工具

        Args:
            sqlite_db_path: SQLite数据库文件路径
            pg_config: PostgreSQL配置字典 {host, port, database, user, password}
        """
        self.sqlite_db_path = sqlite_db_path
        self.pg_config = pg_config
        self.sqlite_conn = None
        self.pg_conn = None

    def connect_databases(self):
        """连接到两个数据库"""
        try:
            # 连接 SQLite
            print(f"正在连接 SQLite 数据库: {self.sqlite_db_path}")
            self.sqlite_conn = sqlite3.connect(self.sqlite_db_path)
            self.sqlite_conn.row_factory = sqlite3.Row
            print("✓ SQLite 连接成功")

            # 连接 PostgreSQL
            print(f"正在连接 PostgreSQL 数据库: {self.pg_config['host']}:{self.pg_config['port']}/{self.pg_config['database']}")
            self.pg_conn = psycopg2.connect(
                host=self.pg_config['host'],
                port=self.pg_config['port'],
                database=self.pg_config['database'],
                user=self.pg_config['user'],
                password=self.pg_config['password']
            )
            self.pg_conn.autocommit = False
            print("✓ PostgreSQL 连接成功")

        except sqlite3.Error as e:
            print(f"✗ SQLite 连接失败: {e}")
            sys.exit(1)
        except psycopg2.Error as e:
            print(f"✗ PostgreSQL 连接失败: {e}")
            sys.exit(1)

    def close_connections(self):
        """关闭数据库连接"""
        if self.sqlite_conn:
            self.sqlite_conn.close()
            print("✓ SQLite 连接已关闭")
        if self.pg_conn:
            self.pg_conn.close()
            print("✓ PostgreSQL 连接已关闭")

    def create_postgresql_schema(self):
        """在 PostgreSQL 中创建数据库架构"""
        print("\n正在创建 PostgreSQL 数据库架构...")

        cursor = self.pg_conn.cursor()

        try:
            # 删除现有表（如果存在）
            cursor.execute("""
                DROP TABLE IF EXISTS income_records CASCADE;
                DROP TABLE IF EXISTS power_records CASCADE;
                DROP TABLE IF EXISTS meters CASCADE;
                DROP TABLE IF EXISTS communities CASCADE;
            """)

            # 创建 communities 表
            cursor.execute("""
                CREATE TABLE communities (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) NOT NULL UNIQUE,
                    area REAL NOT NULL,
                    building_type VARCHAR(50),
                    address VARCHAR(200),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX idx_communities_name ON communities(name);
                CREATE INDEX idx_communities_building_type ON communities(building_type);
                CREATE INDEX idx_communities_created_at ON communities(created_at);

                COMMENT ON TABLE communities IS '小区信息表';
                COMMENT ON COLUMN communities.name IS '小区名称';
                COMMENT ON COLUMN communities.area IS '管理面积（平方米）';
                COMMENT ON COLUMN communities.building_type IS '建筑类型';
                COMMENT ON COLUMN communities.address IS '地址';
            """)
            print("✓ 创建 communities 表")

            # 创建 meters 表
            cursor.execute("""
                CREATE TABLE meters (
                    id SERIAL PRIMARY KEY,
                    meter_no VARCHAR(50) NOT NULL UNIQUE,
                    community_id INTEGER NOT NULL REFERENCES communities(id) ON DELETE CASCADE,
                    meter_type VARCHAR(50) NOT NULL,
                    location VARCHAR(200),
                    description VARCHAR(500),
                    is_active BOOLEAN DEFAULT TRUE,
                    function_tags VARCHAR(200),
                    area_tag VARCHAR(100),
                    control_mode VARCHAR(50),
                    cost_attribute VARCHAR(50),
                    importance_level VARCHAR(20),
                    responsible_person VARCHAR(50),
                    maintenance_cycle VARCHAR(50),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX idx_meters_meter_no ON meters(meter_no);
                CREATE INDEX idx_meters_community_id ON meters(community_id);
                CREATE INDEX idx_meters_meter_type ON meters(meter_type);
                CREATE INDEX idx_meters_is_active ON meters(is_active);
                CREATE INDEX idx_meters_area_tag ON meters(area_tag);
                CREATE INDEX idx_meters_control_mode ON meters(control_mode);
                CREATE INDEX idx_meters_cost_attribute ON meters(cost_attribute);

                COMMENT ON TABLE meters IS '电表台账表';
                COMMENT ON COLUMN meters.meter_no IS '电表编号';
                COMMENT ON COLUMN meters.meter_type IS '电表类型';
                COMMENT ON COLUMN meters.function_tags IS '功能标签（逗号分隔）';
                COMMENT ON COLUMN meters.area_tag IS '区域标签';
                COMMENT ON COLUMN meters.control_mode IS '控制方式';
                COMMENT ON COLUMN meters.cost_attribute IS '成本属性';
            """)
            print("✓ 创建 meters 表")

            # 创建 power_records 表
            cursor.execute("""
                CREATE TABLE power_records (
                    id SERIAL PRIMARY KEY,
                    meter_id INTEGER NOT NULL REFERENCES meters(id) ON DELETE CASCADE,
                    record_date DATE NOT NULL,
                    consumption REAL NOT NULL,
                    amount REAL NOT NULL,
                    peak_consumption REAL,
                    valley_consumption REAL,
                    import_batch VARCHAR(100),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT uix_meter_date UNIQUE (meter_id, record_date)
                );

                CREATE INDEX idx_power_records_meter_id ON power_records(meter_id);
                CREATE INDEX idx_power_records_record_date ON power_records(record_date);
                CREATE INDEX idx_power_records_import_batch ON power_records(import_batch);
                CREATE INDEX idx_meter_date ON power_records(meter_id, record_date);
                CREATE INDEX idx_date_meter ON power_records(record_date, meter_id);

                COMMENT ON TABLE power_records IS '用电记录表';
                COMMENT ON COLUMN power_records.consumption IS '用电量（kWh）';
                COMMENT ON COLUMN power_records.amount IS '电费金额（元）';
                COMMENT ON COLUMN power_records.peak_consumption IS '峰期用电量';
                COMMENT ON COLUMN power_records.valley_consumption IS '谷期用电量';
            """)
            print("✓ 创建 power_records 表")

            # 创建 income_records 表
            cursor.execute("""
                CREATE TABLE income_records (
                    id SERIAL PRIMARY KEY,
                    community_id INTEGER NOT NULL REFERENCES communities(id) ON DELETE CASCADE,
                    record_date DATE NOT NULL,
                    income_type VARCHAR(50) NOT NULL,
                    amount REAL NOT NULL,
                    meter_id INTEGER REFERENCES meters(id) ON DELETE SET NULL,
                    consumption REAL,
                    unit_price REAL,
                    customer_name VARCHAR(100),
                    description VARCHAR(500),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX idx_income_records_community_id ON income_records(community_id);
                CREATE INDEX idx_income_records_record_date ON income_records(record_date);
                CREATE INDEX idx_income_records_income_type ON income_records(income_type);
                CREATE INDEX idx_income_records_meter_id ON income_records(meter_id);
                CREATE INDEX idx_community_date ON income_records(community_id, record_date);
                CREATE INDEX idx_date_type ON income_records(record_date, income_type);

                COMMENT ON TABLE income_records IS '电费收入记录表';
                COMMENT ON COLUMN income_records.income_type IS '收入类型';
                COMMENT ON COLUMN income_records.amount IS '收入金额（元）';
                COMMENT ON COLUMN income_records.consumption IS '用电量（kWh）';
                COMMENT ON COLUMN income_records.unit_price IS '单价（元/kWh）';
            """)
            print("✓ 创建 income_records 表")

            self.pg_conn.commit()
            print("✓ 数据库架构创建完成")

        except psycopg2.Error as e:
            self.pg_conn.rollback()
            print(f"✗ 创建架构失败: {e}")
            raise
        finally:
            cursor.close()

    def migrate_table_data(self, table_name, columns, pk_column='id'):
        """
        迁移单个表的数据

        Args:
            table_name: 表名
            columns: 列名列表（不包括主键）
            pk_column: 主键列名
        """
        print(f"\n正在迁移表: {table_name}")

        # 从 SQLite 读取数据
        sqlite_cursor = self.sqlite_conn.cursor()
        sqlite_cursor.execute(f"SELECT * FROM {table_name}")
        rows = sqlite_cursor.fetchall()

        if not rows:
            print(f"  表 {table_name} 无数据，跳过")
            return 0

        print(f"  找到 {len(rows)} 条记录")

        # 准备 PostgreSQL 插入语句
        pg_cursor = self.pg_conn.cursor()

        # 构建插入语句（不包括主键，让 PostgreSQL 自动生成）
        placeholders = ', '.join(['%s'] * len(columns))
        insert_sql = f"""
            INSERT INTO {table_name} ({', '.join(columns)})
            VALUES ({placeholders})
        """

        # 批量插入数据
        inserted_count = 0
        try:
            for row in rows:
                # 转换 row 为字典
                row_dict = dict(row)

                # 提取需要插入的列值
                values = [row_dict[col] for col in columns]

                pg_cursor.execute(insert_sql, values)
                inserted_count += 1

            # 更新序列值（确保后续插入不会冲突）
            pg_cursor.execute(f"""
                SELECT setval(pg_get_serial_sequence('{table_name}', '{pk_column}'),
                              (SELECT MAX({pk_column}) FROM {table_name}));
            """)

            self.pg_conn.commit()
            print(f"✓ 成功迁移 {inserted_count} 条记录")
            return inserted_count

        except psycopg2.Error as e:
            self.pg_conn.rollback()
            print(f"✗ 迁移失败: {e}")
            raise
        finally:
            sqlite_cursor.close()
            pg_cursor.close()

    def migrate_all_data(self):
        """迁移所有表的数据"""
        print("\n" + "="*60)
        print("开始数据迁移")
        print("="*60)

        total_migrated = 0

        # 1. 迁移 communities
        count = self.migrate_table_data(
            'communities',
            ['name', 'area', 'building_type', 'address', 'created_at', 'updated_at']
        )
        total_migrated += count

        # 2. 迁移 meters
        count = self.migrate_table_data(
            'meters',
            ['meter_no', 'community_id', 'meter_type', 'location', 'description',
             'is_active', 'function_tags', 'area_tag', 'control_mode', 'cost_attribute',
             'importance_level', 'responsible_person', 'maintenance_cycle',
             'created_at', 'updated_at']
        )
        total_migrated += count

        # 3. 迁移 power_records
        count = self.migrate_table_data(
            'power_records',
            ['meter_id', 'record_date', 'consumption', 'amount',
             'peak_consumption', 'valley_consumption', 'import_batch', 'created_at']
        )
        total_migrated += count

        # 4. 迁移 income_records
        count = self.migrate_table_data(
            'income_records',
            ['community_id', 'record_date', 'income_type', 'amount',
             'meter_id', 'consumption', 'unit_price', 'customer_name',
             'description', 'created_at', 'updated_at']
        )
        total_migrated += count

        print("\n" + "="*60)
        print(f"数据迁移完成！总共迁移 {total_migrated} 条记录")
        print("="*60)

    def verify_migration(self):
        """验证迁移结果"""
        print("\n" + "="*60)
        print("开始数据验证")
        print("="*60)

        tables = ['communities', 'meters', 'power_records', 'income_records']

        sqlite_cursor = self.sqlite_conn.cursor()
        pg_cursor = self.pg_conn.cursor()

        all_match = True

        for table in tables:
            # 统计 SQLite 记录数
            sqlite_cursor.execute(f"SELECT COUNT(*) FROM {table}")
            sqlite_count = sqlite_cursor.fetchone()[0]

            # 统计 PostgreSQL 记录数
            pg_cursor.execute(f"SELECT COUNT(*) FROM {table}")
            pg_count = pg_cursor.fetchone()[0]

            match = "✓" if sqlite_count == pg_count else "✗"
            print(f"{match} {table}: SQLite={sqlite_count}, PostgreSQL={pg_count}")

            if sqlite_count != pg_count:
                all_match = False

        sqlite_cursor.close()
        pg_cursor.close()

        print("="*60)
        if all_match:
            print("✓ 数据验证通过！所有表记录数一致")
        else:
            print("✗ 数据验证失败！存在记录数不一致的表")
        print("="*60)

        return all_match

    def run_migration(self):
        """执行完整的迁移流程"""
        raise RuntimeError(
            "该旧迁移器已停用：它会删除目标表且不能保留完整 v2 主外键与审计数据。"
            "请使用 backend/migrations/20260819_v2_foundation.py，并先在数据库副本演练。"
        )
        try:
            # 1. 连接数据库
            self.connect_databases()

            # 2. 创建 PostgreSQL 架构
            self.create_postgresql_schema()

            # 3. 迁移数据
            self.migrate_all_data()

            # 4. 验证数据
            self.verify_migration()

        except Exception as e:
            print(f"\n迁移过程中发生错误: {e}")
            sys.exit(1)
        finally:
            # 5. 关闭连接
            self.close_connections()


def main():
    """主函数"""
    print("已停用旧 PostgreSQL 迁移脚本，未连接或修改任何数据库。")
    print("原因：旧流程会 DROP 目标表、遗漏 v2 审计表，并可能破坏主外键映射。")
    print("请改用 backend/migrations/20260819_v2_foundation.py；跨库迁移需另行制定可回滚方案。")
    return 2

    parser = argparse.ArgumentParser(description='SQLite to PostgreSQL 数据迁移工具')
    parser.add_argument('--sqlite-db', default='../data/power_analysis.db',
                        help='SQLite 数据库文件路径（默认: ../data/power_analysis.db）')
    parser.add_argument('--pg-host', default='localhost',
                        help='PostgreSQL 主机地址（默认: localhost）')
    parser.add_argument('--pg-port', type=int, default=5432,
                        help='PostgreSQL 端口（默认: 5432）')
    parser.add_argument('--pg-database', default='power_analysis',
                        help='PostgreSQL 数据库名（默认: power_analysis）')
    parser.add_argument('--pg-user', default='postgres',
                        help='PostgreSQL 用户名（默认: postgres）')
    parser.add_argument('--pg-password', required=True,
                        help='PostgreSQL 密码（必填）')

    args = parser.parse_args()

    # 构建 SQLite 数据库完整路径
    script_dir = os.path.dirname(os.path.abspath(__file__))
    sqlite_db_path = os.path.join(script_dir, args.sqlite_db)

    if not os.path.exists(sqlite_db_path):
        print(f"错误：SQLite 数据库文件不存在: {sqlite_db_path}")
        sys.exit(1)

    # PostgreSQL 配置
    pg_config = {
        'host': args.pg_host,
        'port': args.pg_port,
        'database': args.pg_database,
        'user': args.pg_user,
        'password': args.pg_password
    }

    print("="*60)
    print("电耗分析系统 - 数据库迁移工具")
    print("="*60)
    print(f"源数据库（SQLite）: {sqlite_db_path}")
    print(f"目标数据库（PostgreSQL）: {args.pg_user}@{args.pg_host}:{args.pg_port}/{args.pg_database}")
    print("="*60)
    print()

    # 确认执行
    confirm = input("是否继续执行迁移？这将删除 PostgreSQL 数据库中的现有数据！(yes/no): ")
    if confirm.lower() != 'yes':
        print("迁移已取消")
        sys.exit(0)

    # 执行迁移
    migrator = DatabaseMigrator(sqlite_db_path, pg_config)
    migrator.run_migration()

    print("\n迁移完成！")


if __name__ == '__main__':
    raise SystemExit(main())
