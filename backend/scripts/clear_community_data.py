"""
测试数据清理工具
可以清理指定小区的所有数据，或清理所有测试数据
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db
from app.models import Community, Meter, PowerRecord, IncomeRecord, AnomalyTreatment
from sqlalchemy import func

def list_communities():
    """列出所有小区及其数据统计"""
    app = create_app()
    with app.app_context():
        print("\n" + "="*80)
        print("所有小区数据统计")
        print("="*80)

        communities = Community.query.all()

        if not communities:
            print("\n❌ 没有任何小区数据")
            return

        print(f"\n共有 {len(communities)} 个小区：\n")

        for comm in communities:
            print(f"【{comm.id}】 {comm.name}")
            print(f"    面积: {comm.area} ㎡")

            # 统计电表数
            meter_count = Meter.query.filter_by(community_id=comm.id).count()
            print(f"    电表数: {meter_count} 个")

            # 统计用电记录
            record_count = db.session.query(func.count(PowerRecord.id)).join(
                Meter, PowerRecord.meter_id == Meter.id
            ).filter(Meter.community_id == comm.id).scalar()
            print(f"    用电记录: {record_count} 条")

            # 统计收入记录
            income_count = IncomeRecord.query.filter_by(community_id=comm.id).count()
            print(f"    收入记录: {income_count} 条")

            # 统计异常处理记录
            anomaly_count = db.session.query(func.count(AnomalyTreatment.id)).join(
                Meter, AnomalyTreatment.meter_id == Meter.id
            ).filter(Meter.community_id == comm.id).scalar()
            print(f"    异常处理: {anomaly_count} 条")

            print()


def clear_community_data(community_id):
    """清理指定小区的所有数据（保留小区本身）"""
    app = create_app()
    with app.app_context():
        community = Community.query.get(community_id)
        if not community:
            print(f"❌ 小区ID {community_id} 不存在")
            return False

        print("\n" + "="*80)
        print(f"清理小区数据：{community.name} (ID: {community_id})")
        print("="*80)

        try:
            # 获取该小区的所有电表
            meters = Meter.query.filter_by(community_id=community_id).all()
            meter_ids = [m.id for m in meters]

            if not meter_ids:
                print("\n该小区没有电表数据，无需清理")
                return True

            # 统计要删除的数据
            record_count = db.session.query(func.count(PowerRecord.id)).filter(
                PowerRecord.meter_id.in_(meter_ids)
            ).scalar()

            income_count = IncomeRecord.query.filter_by(community_id=community_id).count()

            anomaly_count = db.session.query(func.count(AnomalyTreatment.id)).filter(
                AnomalyTreatment.meter_id.in_(meter_ids)
            ).scalar()

            print(f"\n将删除以下数据：")
            print(f"  - 电表: {len(meter_ids)} 个")
            print(f"  - 用电记录: {record_count} 条")
            print(f"  - 收入记录: {income_count} 条")
            print(f"  - 异常处理: {anomaly_count} 条")

            confirm = input(f"\n确认删除小区【{community.name}】的所有数据？(y/n): ")
            if confirm.lower() != 'y':
                print("❌ 用户取消操作")
                return False

            # 删除数据
            # 1. 删除异常处理记录
            deleted_anomalies = db.session.query(AnomalyTreatment).filter(
                AnomalyTreatment.meter_id.in_(meter_ids)
            ).delete(synchronize_session=False)

            # 2. 删除用电记录
            deleted_records = db.session.query(PowerRecord).filter(
                PowerRecord.meter_id.in_(meter_ids)
            ).delete(synchronize_session=False)

            # 3. 删除收入记录
            deleted_incomes = db.session.query(IncomeRecord).filter(
                IncomeRecord.community_id == community_id
            ).delete(synchronize_session=False)

            # 4. 删除电表
            deleted_meters = db.session.query(Meter).filter(
                Meter.community_id == community_id
            ).delete(synchronize_session=False)

            db.session.commit()

            print(f"\n✅ 清理完成！")
            print(f"  - 删除电表: {deleted_meters} 个")
            print(f"  - 删除用电记录: {deleted_records} 条")
            print(f"  - 删除收入记录: {deleted_incomes} 条")
            print(f"  - 删除异常处理: {deleted_anomalies} 条")
            print(f"\n小区【{community.name}】本身已保留（可在小区管理中删除）")

            return True

        except Exception as e:
            db.session.rollback()
            print(f"\n❌ 清理失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return False


def delete_community_completely(community_id):
    """完全删除小区及其所有数据"""
    app = create_app()
    with app.app_context():
        community = Community.query.get(community_id)
        if not community:
            print(f"❌ 小区ID {community_id} 不存在")
            return False

        # 先清理数据
        if not clear_community_data(community_id):
            return False

        try:
            # 删除小区本身
            db.session.delete(community)
            db.session.commit()

            print(f"\n✅ 小区【{community.name}】已完全删除")
            return True

        except Exception as e:
            db.session.rollback()
            print(f"\n❌ 删除小区失败: {str(e)}")
            return False


def clear_all_test_data():
    """清理所有测试数据（慎用！）"""
    app = create_app()
    with app.app_context():
        print("\n" + "="*80)
        print("⚠️  警告：将删除所有数据库数据！")
        print("="*80)

        # 统计所有数据
        community_count = Community.query.count()
        meter_count = Meter.query.count()
        record_count = PowerRecord.query.count()
        income_count = IncomeRecord.query.count()
        anomaly_count = AnomalyTreatment.query.count()

        print(f"\n当前数据统计：")
        print(f"  - 小区: {community_count} 个")
        print(f"  - 电表: {meter_count} 个")
        print(f"  - 用电记录: {record_count} 条")
        print(f"  - 收入记录: {income_count} 条")
        print(f"  - 异常处理: {anomaly_count} 条")

        confirm1 = input(f"\n⚠️  确认删除所有数据？输入 'YES' 确认: ")
        if confirm1 != 'YES':
            print("❌ 用户取消操作")
            return False

        confirm2 = input(f"\n⚠️  再次确认？输入 'DELETE ALL' 确认: ")
        if confirm2 != 'DELETE ALL':
            print("❌ 用户取消操作")
            return False

        try:
            # 删除所有数据
            AnomalyTreatment.query.delete()
            PowerRecord.query.delete()
            IncomeRecord.query.delete()
            Meter.query.delete()
            Community.query.delete()

            db.session.commit()

            print(f"\n✅ 所有数据已清理！")
            print(f"  - 删除小区: {community_count} 个")
            print(f"  - 删除电表: {meter_count} 个")
            print(f"  - 删除用电记录: {record_count} 条")
            print(f"  - 删除收入记录: {income_count} 条")
            print(f"  - 删除异常处理: {anomaly_count} 条")

            return True

        except Exception as e:
            db.session.rollback()
            print(f"\n❌ 清理失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return False


def main():
    """主函数"""
    print("\n" + "="*80)
    print("测试数据清理工具")
    print("="*80)

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if (
            command in {'clear', 'delete', 'clear-all'}
            and os.environ.get('LEGACY_DESTRUCTIVE_BACKUP_CONFIRMED')
            != 'I_HAVE_A_VERIFIED_BACKUP'
        ):
            print("\n拒绝执行：旧清理脚本只允许在已验证备份的受控副本上使用。")
            print("如确属测试副本，请先验证备份，再显式设置：")
            print("LEGACY_DESTRUCTIVE_BACKUP_CONFIRMED=I_HAVE_A_VERIFIED_BACKUP")
            return 2

        if command == 'list':
            list_communities()

        elif command == 'clear':
            if len(sys.argv) < 3:
                print("\n用法: python clear_community_data.py clear <小区ID>")
                list_communities()
                return
            community_id = int(sys.argv[2])
            clear_community_data(community_id)

        elif command == 'delete':
            if len(sys.argv) < 3:
                print("\n用法: python clear_community_data.py delete <小区ID>")
                list_communities()
                return
            community_id = int(sys.argv[2])
            delete_community_completely(community_id)

        elif command == 'clear-all':
            clear_all_test_data()

        else:
            print(f"\n❌ 未知命令: {command}")
            show_help()

    else:
        show_help()


def show_help():
    """显示帮助信息"""
    print("\n使用方法：")
    print("  python clear_community_data.py list              # 列出所有小区及数据统计")
    print("  python clear_community_data.py clear <小区ID>    # 清理指定小区的数据（保留小区）")
    print("  python clear_community_data.py delete <小区ID>   # 完全删除小区及其数据")
    print("  python clear_community_data.py clear-all         # 清理所有数据（慎用！）")
    print("\n示例：")
    print("  python clear_community_data.py list")
    print("  python clear_community_data.py clear 2")
    print()


if __name__ == '__main__':
    raise SystemExit(main() or 0)
