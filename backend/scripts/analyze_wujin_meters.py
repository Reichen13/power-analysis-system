#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析吴锦嘉苑主备表情况
"""

import sys
import os
import pandas as pd

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

file_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '..', '吴锦嘉苑基础数据导入.xlsx')

df = pd.read_excel(file_path)

# 分析电表 3203110741780
meter_no = 3203110741780
meter_records = df[df['用户编号'] == meter_no]

print(f"电表 {meter_no} 的记录:")
print("=" * 100)
for idx, row in meter_records.iterrows():
    print(f"日期: {row['应收年月']} | 地址: {row['用电地址']} | 电量: {row['电量']} | 金额: {row['应收金额']} | 计量编号: {row['计量编号']}")

print("\n" + "=" * 100)
print("\n分析:")
print(f"总记录数: {len(meter_records)}")
print(f"不同日期数: {meter_records['应收年月'].nunique()}")
print(f"不同计量编号数: {meter_records['计量编号'].nunique()}")
print(f"不同地址数: {meter_records['用电地址'].nunique()}")

print("\n按日期和计量编号分组:")
grouped = meter_records.groupby(['应收年月', '计量编号']).agg({
    '电量': 'sum',
    '应收金额': 'sum',
    '用电地址': 'first'
})
print(grouped)

print("\n结论:")
print("- 这个电表有4条记录：2个月份 × 2个计量编号（主备表）")
print("- 地址相同，但计量编号不同，代表主表和备表")
print("- 需要按【用户编号 + 日期】分组，合并不同计量编号的记录")
