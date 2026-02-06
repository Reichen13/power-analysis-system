"""
创建测试收入数据
用于测试净负担分析功能
"""
from app import create_app, db
from app.models import IncomeRecord, Community, Meter
from datetime import datetime, date
from dateutil.relativedelta import relativedelta

def create_test_income_data():
    """创建测试收入数据"""
    app = create_app()

    with app.app_context():
        print("开始创建测试收入数据...")

        # 获取新翔家园小区
        community = Community.query.filter_by(name='新翔家园').first()
        if not community:
            print("错误：找不到新翔家园小区")
            return

        print(f"找到小区：{community.name} (ID: {community.id})")

        # 获取商铺类电表
        shop_meters = Meter.query.filter_by(
            community_id=community.id,
            meter_type='商铺'
        ).all()

        print(f"找到商铺电表：{len(shop_meters)}个")

        # 创建收入记录
        test_data = []

        # 商铺用电收入（2024年1月-2025年3月，每月）
        start_date = date(2024, 1, 1)
        end_date = date(2025, 3, 1)
        current_date = start_date

        while current_date <= end_date:
            # 商铺A（电表绑定，如果有商铺表的话）
            meter_id = shop_meters[0].id if shop_meters else None
            test_data.append({
                'community_id': community.id,
                'record_date': current_date,
                'income_type': '商铺用电',
                'customer_name': '5号商铺（超市）',
                'amount': 3500.0,  # 每月3500元
                'consumption': 5000.0,  # 5000度电
                'unit_price': 0.7,  # 0.7元/度
                'meter_id': meter_id,
                'description': '5号商铺月度电费'
            })

            # 商铺B
            test_data.append({
                'community_id': community.id,
                'record_date': current_date,
                'income_type': '商铺用电',
                'customer_name': '12号商铺（餐饮）',
                'amount': 4200.0,
                'consumption': 6000.0,
                'unit_price': 0.7,
                'meter_id': None,
                'description': '12号商铺月度电费'
            })

            # 充电桩收入（仅2024年7月后有）
            if current_date >= date(2024, 7, 1):
                test_data.append({
                    'community_id': community.id,
                    'record_date': current_date,
                    'income_type': '充电桩',
                    'customer_name': '业主充电桩',
                    'amount': 1800.0,
                    'consumption': 2500.0,
                    'unit_price': 0.72,
                    'meter_id': None,
                    'description': '充电桩月度收入'
                })

            current_date += relativedelta(months=1)

        # 特殊用电（偶尔有）
        special_dates = [
            (date(2024, 5, 1), '业主婚礼用电', 800.0),
            (date(2024, 10, 1), '业主装修用电', 1200.0),
            (date(2024, 12, 1), '年会活动用电', 500.0),
        ]

        for record_date, customer_name, amount in special_dates:
            test_data.append({
                'community_id': community.id,
                'record_date': record_date,
                'income_type': '业主特殊用电',
                'customer_name': customer_name,
                'amount': amount,
                'consumption': amount / 0.7,
                'unit_price': 0.7,
                'meter_id': None,
                'description': customer_name
            })

        # 快递柜（从2024年6月开始）
        current_date = date(2024, 6, 1)
        while current_date <= end_date:
            test_data.append({
                'community_id': community.id,
                'record_date': current_date,
                'income_type': '快递柜',
                'customer_name': '丰巢快递柜',
                'amount': 300.0,
                'consumption': 400.0,
                'unit_price': 0.75,
                'meter_id': None,
                'description': '快递柜月度电费'
            })
            current_date += relativedelta(months=1)

        # 批量插入
        success_count = 0
        error_count = 0

        for data in test_data:
            try:
                # 检查是否已存在
                existing = IncomeRecord.query.filter_by(
                    community_id=data['community_id'],
                    record_date=data['record_date'],
                    customer_name=data['customer_name']
                ).first()

                if existing:
                    print(f"⊙ 跳过已存在记录：{data['record_date']} - {data['customer_name']}")
                    continue

                income = IncomeRecord(**data)
                db.session.add(income)
                success_count += 1
            except Exception as e:
                print(f"✗ 创建失败：{data['customer_name']} - {e}")
                error_count += 1

        db.session.commit()

        print(f"\n✅ 测试数据创建完成！")
        print(f"   成功：{success_count} 条")
        print(f"   失败：{error_count} 条")

        # 统计
        total_income = db.session.query(db.func.sum(IncomeRecord.amount)).filter_by(
            community_id=community.id
        ).scalar() or 0

        total_count = IncomeRecord.query.filter_by(community_id=community.id).count()

        print(f"\n📊 新翔家园收入统计：")
        print(f"   总收入记录：{total_count} 条")
        print(f"   总收入金额：{total_income:.2f} 元")


if __name__ == '__main__':
    create_test_income_data()
