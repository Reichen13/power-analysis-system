#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
清除测试数据脚本
"""

import sys
import os

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db
from app.models import Community, Meter, PowerRecord, IncomeRecord, AnomalyTreatment, TreatmentTemplate

def clear_all_data():
    """清空所有测试数据"""
    app = create_app()

    with app.app_context():
        try:
            print("开始清除测试数据...")

            # 按依赖关系顺序删除数据
            print("1. 清除异常处理记录...")
            AnomalyTreatment.query.delete()

            print("2. 清除用电记录...")
            PowerRecord.query.delete()

            print("3. 清除收入记录...")
            IncomeRecord.query.delete()

            print("4. 清除电表信息...")
            Meter.query.delete()

            print("5. 清除小区信息...")
            Community.query.delete()

            print("6. 清除整改措施模板...")
            TreatmentTemplate.query.delete()

            # 提交更改
            db.session.commit()
            print("✅ 所有测试数据已清除完成！")

            # 显示清除后的统计
            print("\n清除后统计：")
            print(f"- 小区数量: {Community.query.count()}")
            print(f"- 电表数量: {Meter.query.count()}")
            print(f"- 用电记录: {PowerRecord.query.count()}")
            print(f"- 收入记录: {IncomeRecord.query.count()}")
            print(f"- 异常处理记录: {AnomalyTreatment.query.count()}")
            print(f"- 整改措施模板: {TreatmentTemplate.query.count()}")

        except Exception as e:
            db.session.rollback()
            print(f"❌ 清除数据时出错: {str(e)}")
            return False

    return True

def clear_specific_data(data_type):
    """清除特定类型的数据"""
    app = create_app()

    with app.app_context():
        try:
            if data_type == 'power_records':
                print("清除用电记录...")
                PowerRecord.query.delete()
            elif data_type == 'income_records':
                print("清除收入记录...")
                IncomeRecord.query.delete()
            elif data_type == 'anomaly_treatments':
                print("清除异常处理记录...")
                AnomalyTreatment.query.delete()
            elif data_type == 'meters':
                print("清除电表和相关记录...")
                PowerRecord.query.delete()
                AnomalyTreatment.query.delete()
                Meter.query.delete()
            elif data_type == 'communities':
                print("清除小区和所有相关数据...")
                PowerRecord.query.delete()
                IncomeRecord.query.delete()
                AnomalyTreatment.query.delete()
                Meter.query.delete()
                Community.query.delete()
            else:
                print(f"未知的数据类型: {data_type}")
                return False

            db.session.commit()
            print(f"✅ {data_type} 数据已清除完成！")
            return True

        except Exception as e:
            db.session.rollback()
            print(f"❌ 清除 {data_type} 数据时出错: {str(e)}")
            return False

if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='清除测试数据')
    parser.add_argument('--type', choices=['all', 'power_records', 'income_records', 'anomaly_treatments', 'meters', 'communities'],
                       default='all', help='要清除的数据类型')
    parser.add_argument('--confirm', action='store_true', help='确认执行清除操作')

    args = parser.parse_args()

    if not args.confirm:
        print("⚠️  这将清除数据库中的测试数据，请使用 --confirm 参数确认执行")
        print("\n可用的数据类型:")
        print("  all              - 清除所有数据")
        print("  power_records    - 仅清除用电记录")
        print("  income_records   - 仅清除收入记录")
        print("  anomaly_treatments - 仅清除异常处理记录")
        print("  meters           - 清除电表和相关记录")
        print("  communities      - 清除小区和所有相关数据")
        print("\n示例: python clear_test_data.py --type all --confirm")
        sys.exit(1)

    if (
        os.environ.get('LEGACY_DESTRUCTIVE_BACKUP_CONFIRMED')
        != 'I_HAVE_A_VERIFIED_BACKUP'
    ):
        print("拒绝执行：请只在已验证备份的测试副本上运行旧清理脚本。")
        print("确认目标副本后，显式设置 LEGACY_DESTRUCTIVE_BACKUP_CONFIRMED=I_HAVE_A_VERIFIED_BACKUP。")
        sys.exit(2)

    if args.type == 'all':
        success = clear_all_data()
    else:
        success = clear_specific_data(args.type)

    sys.exit(0 if success else 1)
