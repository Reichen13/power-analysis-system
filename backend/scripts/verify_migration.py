#!/usr/bin/env python3
"""
数据库迁移验证脚本

用途：详细验证 SQLite 和 PostgreSQL 数据库内容的一致性
作者：Claude Code
日期：2026-02-06
"""

import os
import sys
import sqlite3
import psycopg2
import argparse
from datetime import datetime

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class MigrationVerifier:
    """数据库迁移验证工具"""

    def __init__(self, sqlite_db_path, pg_config):
        self.sqlite_db_path = sqlite_db_path
        self.pg_config = pg_config
        self.sqlite_conn = None
        self.pg_conn = None

    def connect_databases(self):
        """连接到两个数据库"""
        try:
            print(f"连接 SQLite: {self.sqlite_db_path}")
            self.sqlite_conn = sqlite3.connect(self.sqlite_db_path)
            self.sqlite_conn.row_factory = sqlite3.Row

            print(f"连接 PostgreSQL: {self.pg_config['host']}:{self.pg_config['port']}/{self.pg_config['database']}")
            self.pg_conn = psycopg2.connect(
                host=self.pg_config['host'],
                port=self.pg_config['port'],
                database=self.pg_config['database'],
                user=self.pg_config['user'],
                password=self.pg_config['password']
            )
            print("✓ 数据库连接成功\n")

        except Exception as e:
            print(f"✗ 数据库连接失败: {e}")
            sys.exit(1)

    def close_connections(self):
        """关闭数据库连接"""
        if self.sqlite_conn:
            self.sqlite_conn.close()
        if self.pg_conn:
            self.pg_conn.close()

    def verify_record_counts(self):
        """验证记录数"""
        print("="*70)
        print("1. 记录数验证")
        print("="*70)

        tables = ['communities', 'meters', 'power_records', 'income_records']

        sqlite_cursor = self.sqlite_conn.cursor()
        pg_cursor = self.pg_conn.cursor()

        results = []
        all_match = True

        for table in tables:
            sqlite_cursor.execute(f"SELECT COUNT(*) FROM {table}")
            sqlite_count = sqlite_cursor.fetchone()[0]

            pg_cursor.execute(f"SELECT COUNT(*) FROM {table}")
            pg_count = pg_cursor.fetchone()[0]

            match = sqlite_count == pg_count
            results.append({
                'table': table,
                'sqlite': sqlite_count,
                'pg': pg_count,
                'match': match
            })

            if not match:
                all_match = False

        # 打印结果表格
        print(f"{'表名':<20} {'SQLite记录数':>15} {'PostgreSQL记录数':>18} {'状态':>8}")
        print("-"*70)
        for r in results:
            status = "✓" if r['match'] else "✗ 不匹配"
            print(f"{r['table']:<20} {r['sqlite']:>15} {r['pg']:>18} {status:>8}")

        sqlite_cursor.close()
        pg_cursor.close()

        print()
        return all_match

    def verify_sample_data(self):
        """验证样本数据内容"""
        print("="*70)
        print("2. 样本数据验证")
        print("="*70)

        # 验证 communities 表
        print("\n【communities 表】")
        self._verify_table_sample('communities', ['id', 'name', 'area'])

        # 验证 meters 表
        print("\n【meters 表】")
        self._verify_table_sample('meters', ['id', 'meter_no', 'meter_type'])

        # 验证 power_records 表
        print("\n【power_records 表】")
        self._verify_table_sample('power_records', ['id', 'meter_id', 'consumption', 'amount'])

        # 验证 income_records 表
        print("\n【income_records 表】")
        self._verify_table_sample('income_records', ['id', 'community_id', 'income_type', 'amount'])

    def _verify_table_sample(self, table_name, columns, limit=5):
        """验证表的样本数据"""
        sqlite_cursor = self.sqlite_conn.cursor()
        pg_cursor = self.pg_conn.cursor()

        # 获取 SQLite 样本数据
        cols_str = ', '.join(columns)
        sqlite_cursor.execute(f"SELECT {cols_str} FROM {table_name} ORDER BY id LIMIT {limit}")
        sqlite_rows = sqlite_cursor.fetchall()

        # 获取 PostgreSQL 样本数据
        pg_cursor.execute(f"SELECT {cols_str} FROM {table_name} ORDER BY id LIMIT {limit}")
        pg_rows = pg_cursor.fetchall()

        print(f"对比前 {limit} 条记录:")

        if len(sqlite_rows) == 0:
            print("  表中无数据")
            return

        # 对比每一行
        match_count = 0
        for i, (sqlite_row, pg_row) in enumerate(zip(sqlite_rows, pg_rows)):
            sqlite_dict = dict(sqlite_row)
            pg_dict = dict(zip(columns, pg_row))

            row_match = True
            for col in columns:
                sqlite_val = sqlite_dict.get(col)
                pg_val = pg_dict.get(col)

                # 浮点数比较（允许微小差异）
                if isinstance(sqlite_val, float) and isinstance(pg_val, float):
                    if abs(sqlite_val - pg_val) > 0.001:
                        row_match = False
                        break
                elif sqlite_val != pg_val:
                    row_match = False
                    break

            status = "✓" if row_match else "✗"
            print(f"  {status} 记录 {i+1}: {dict(sqlite_row)}")
            if row_match:
                match_count += 1

        print(f"  匹配率: {match_count}/{len(sqlite_rows)}")

        sqlite_cursor.close()
        pg_cursor.close()

    def verify_data_integrity(self):
        """验证数据完整性（外键关系）"""
        print("\n" + "="*70)
        print("3. 数据完整性验证")
        print("="*70)

        pg_cursor = self.pg_conn.cursor()

        # 验证 meters.community_id 外键
        print("\n【meters.community_id 外键】")
        pg_cursor.execute("""
            SELECT COUNT(*) FROM meters m
            WHERE NOT EXISTS (SELECT 1 FROM communities c WHERE c.id = m.community_id)
        """)
        orphaned_meters = pg_cursor.fetchone()[0]
        status = "✓" if orphaned_meters == 0 else f"✗ 发现 {orphaned_meters} 个孤立记录"
        print(f"  {status}")

        # 验证 power_records.meter_id 外键
        print("\n【power_records.meter_id 外键】")
        pg_cursor.execute("""
            SELECT COUNT(*) FROM power_records pr
            WHERE NOT EXISTS (SELECT 1 FROM meters m WHERE m.id = pr.meter_id)
        """)
        orphaned_records = pg_cursor.fetchone()[0]
        status = "✓" if orphaned_records == 0 else f"✗ 发现 {orphaned_records} 个孤立记录"
        print(f"  {status}")

        # 验证 income_records.community_id 外键
        print("\n【income_records.community_id 外键】")
        pg_cursor.execute("""
            SELECT COUNT(*) FROM income_records ir
            WHERE NOT EXISTS (SELECT 1 FROM communities c WHERE c.id = ir.community_id)
        """)
        orphaned_incomes = pg_cursor.fetchone()[0]
        status = "✓" if orphaned_incomes == 0 else f"✗ 发现 {orphaned_incomes} 个孤立记录"
        print(f"  {status}")

        pg_cursor.close()

    def verify_data_statistics(self):
        """验证数据统计信息"""
        print("\n" + "="*70)
        print("4. 数据统计验证")
        print("="*70)

        sqlite_cursor = self.sqlite_conn.cursor()
        pg_cursor = self.pg_conn.cursor()

        # 统计 communities 总面积
        print("\n【communities 总面积】")
        sqlite_cursor.execute("SELECT SUM(area) FROM communities")
        sqlite_sum = sqlite_cursor.fetchone()[0] or 0

        pg_cursor.execute("SELECT SUM(area) FROM communities")
        pg_sum = pg_cursor.fetchone()[0] or 0

        match = abs(sqlite_sum - pg_sum) < 0.01
        status = "✓" if match else "✗"
        print(f"  {status} SQLite: {sqlite_sum:.2f}, PostgreSQL: {pg_sum:.2f}")

        # 统计 power_records 总用电量
        print("\n【power_records 总用电量】")
        sqlite_cursor.execute("SELECT SUM(consumption) FROM power_records")
        sqlite_sum = sqlite_cursor.fetchone()[0] or 0

        pg_cursor.execute("SELECT SUM(consumption) FROM power_records")
        pg_sum = pg_cursor.fetchone()[0] or 0

        match = abs(sqlite_sum - pg_sum) < 0.01
        status = "✓" if match else "✗"
        print(f"  {status} SQLite: {sqlite_sum:.2f}, PostgreSQL: {pg_sum:.2f}")

        # 统计 power_records 总电费
        print("\n【power_records 总电费】")
        sqlite_cursor.execute("SELECT SUM(amount) FROM power_records")
        sqlite_sum = sqlite_cursor.fetchone()[0] or 0

        pg_cursor.execute("SELECT SUM(amount) FROM power_records")
        pg_sum = pg_cursor.fetchone()[0] or 0

        match = abs(sqlite_sum - pg_sum) < 0.01
        status = "✓" if match else "✗"
        print(f"  {status} SQLite: {sqlite_sum:.2f}, PostgreSQL: {pg_sum:.2f}")

        # 统计 income_records 总收入
        print("\n【income_records 总收入】")
        sqlite_cursor.execute("SELECT SUM(amount) FROM income_records")
        sqlite_sum = sqlite_cursor.fetchone()[0] or 0

        pg_cursor.execute("SELECT SUM(amount) FROM income_records")
        pg_sum = pg_cursor.fetchone()[0] or 0

        match = abs(sqlite_sum - pg_sum) < 0.01
        status = "✓" if match else "✗"
        print(f"  {status} SQLite: {sqlite_sum:.2f}, PostgreSQL: {pg_sum:.2f}")

        sqlite_cursor.close()
        pg_cursor.close()

    def run_verification(self):
        """执行完整验证流程"""
        try:
            self.connect_databases()

            # 1. 验证记录数
            counts_match = self.verify_record_counts()

            # 2. 验证样本数据
            self.verify_sample_data()

            # 3. 验证数据完整性
            self.verify_data_integrity()

            # 4. 验证数据统计
            self.verify_data_statistics()

            # 总结
            print("\n" + "="*70)
            if counts_match:
                print("✓ 验证完成！数据迁移成功")
            else:
                print("✗ 验证发现问题，请检查上述输出")
            print("="*70)

        except Exception as e:
            print(f"\n验证过程中发生错误: {e}")
            sys.exit(1)
        finally:
            self.close_connections()


def main():
    """主函数"""
    print("已停用旧迁移验证脚本，未连接或读取任何数据库。")
    print("原因：旧脚本只抽样旧四表、会输出业务样本，并要求在命令行传入数据库密码。")
    print("请按 docs/DEPLOYMENT_V2.md 使用脱敏计数、哈希、完整性和恢复演练验收。")
    return 2

    parser = argparse.ArgumentParser(description='数据库迁移验证工具')
    parser.add_argument('--sqlite-db', default='../data/power_analysis.db',
                        help='SQLite 数据库文件路径')
    parser.add_argument('--pg-host', default='localhost',
                        help='PostgreSQL 主机地址')
    parser.add_argument('--pg-port', type=int, default=5432,
                        help='PostgreSQL 端口')
    parser.add_argument('--pg-database', default='power_analysis',
                        help='PostgreSQL 数据库名')
    parser.add_argument('--pg-user', default='postgres',
                        help='PostgreSQL 用户名')
    parser.add_argument('--pg-password', required=True,
                        help='PostgreSQL 密码')

    args = parser.parse_args()

    # 构建完整路径
    script_dir = os.path.dirname(os.path.abspath(__file__))
    sqlite_db_path = os.path.join(script_dir, args.sqlite_db)

    if not os.path.exists(sqlite_db_path):
        print(f"错误：SQLite 数据库文件不存在: {sqlite_db_path}")
        sys.exit(1)

    pg_config = {
        'host': args.pg_host,
        'port': args.pg_port,
        'database': args.pg_database,
        'user': args.pg_user,
        'password': args.pg_password
    }

    print("="*70)
    print("电耗分析系统 - 数据库迁移验证工具")
    print("="*70)
    print(f"SQLite: {sqlite_db_path}")
    print(f"PostgreSQL: {args.pg_user}@{args.pg_host}:{args.pg_port}/{args.pg_database}")
    print("="*70)
    print()

    verifier = MigrationVerifier(sqlite_db_path, pg_config)
    verifier.run_verification()


if __name__ == '__main__':
    raise SystemExit(main())
