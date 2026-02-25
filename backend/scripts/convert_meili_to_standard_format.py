"""
将供电局格式（梅里花苑）转换为标准导入格式（吴锦嘉苑格式）
输出格式参照：吴锦嘉苑基础数据导入.xlsx
"""
import pandas as pd
import os
import sys
from datetime import datetime

def convert_power_bureau_to_standard(input_file, output_file, community_name='梅里花苑三期'):
    """
    转换供电局多Sheet格式为标准单Sheet格式

    Args:
        input_file: 输入文件路径（供电局格式）
        output_file: 输出文件路径（标准格式）
        community_name: 小区名称
    """
    print("="*60)
    print("供电局格式 -> 标准格式 数据清洗")
    print("="*60)

    if not os.path.exists(input_file):
        print(f"❌ 输入文件不存在: {input_file}")
        return False

    print(f"\n输入文件: {input_file}")
    print(f"输出文件: {output_file}")
    print(f"小区名称: {community_name}")

    try:
        # 读取所有Sheet
        excel_file = pd.ExcelFile(input_file)
        print(f"\n找到 {len(excel_file.sheet_names)} 个Sheet")

        all_data = []

        for sheet_name in excel_file.sheet_names:
            print(f"\n处理Sheet: {sheet_name}")
            df_sheet = pd.read_excel(input_file, sheet_name=sheet_name)

            # 检查必需的列
            required_cols = ['用户编号', '用电地址', '电量', '应收年月', '应收金额']
            missing_cols = [col for col in required_cols if col not in df_sheet.columns]

            if missing_cols:
                print(f"  ⚠️  跳过（缺少列: {missing_cols}）")
                continue

            # 转换为标准格式
            df_standard = pd.DataFrame()

            # 基础字段 - 使用系统导入期望的列名
            df_standard['用户编号'] = df_sheet['用户编号'].astype(str)
            df_standard['项目名称'] = community_name
            df_standard['用电地址'] = df_sheet['用电地址']
            df_standard['上月示数'] = df_sheet.get('上月示数', 0)
            df_standard['本月示数'] = df_sheet.get('本月示数', 0)
            df_standard['电量'] = df_sheet['电量']

            # 应收年月 - 转换格式 (202501 -> 2025-01-01)
            # 这里使用"费用所属月份"作为列名，与系统标准格式一致
            def format_year_month(ym):
                try:
                    if pd.isna(ym):
                        return None
                    ym_str = str(int(ym))
                    if len(ym_str) == 6:
                        year = ym_str[:4]
                        month = ym_str[4:6]
                        return f'{year}-{month}-01'
                    return None
                except:
                    return None

            df_standard['费用所属月份'] = df_sheet['应收年月'].apply(format_year_month)
            df_standard['应收金额'] = df_sheet['应收金额']

            # 过滤掉日期解析失败的行
            df_standard = df_standard.dropna(subset=['费用所属月份'])

            all_data.append(df_standard)
            print(f"  ✅ 转换 {len(df_standard)} 条记录")

        if not all_data:
            print("\n❌ 没有成功转换的数据")
            return False

        # 合并所有数据
        df_combined = pd.concat(all_data, ignore_index=True)

        # 按日期和用户编号排序
        df_combined = df_combined.sort_values(['费用所属月份', '用户编号'])

        print(f"\n总计转换: {len(df_combined)} 条记录")
        print(f"唯一电表数: {df_combined['用户编号'].nunique()} 个")
        print(f"时间范围: {df_combined['费用所属月份'].min()} 至 {df_combined['费用所属月份'].max()}")

        # 保存为Excel（确保兼容性）
        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            df_combined.to_excel(writer, index=False, sheet_name='数据')

        print(f"\n✅ 数据清洗完成！")
        print(f"输出文件: {output_file}")

        # 显示统计信息
        print("\n" + "="*60)
        print("统计信息")
        print("="*60)
        print(f"总记录数: {len(df_combined)}")
        print(f"电表数量: {df_combined['用户编号'].nunique()}")

        # 按月份统计
        print("\n按月份统计:")
        monthly_counts = df_combined.groupby('费用所属月份').size()
        for month, count in monthly_counts.items():
            print(f"  {month}: {count} 条")

        # 显示前5条样本
        print("\n前5条样本数据:")
        print(df_combined[['用户编号', '项目名称', '用电地址', '电量', '费用所属月份', '应收金额']].head().to_string())

        return True

    except Exception as e:
        print(f"\n❌ 转换失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    # 文件路径
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    input_file = os.path.join(project_root, '供电局电费明细（梅里花苑三区).xlsx')
    output_file = os.path.join(project_root, '梅里花苑三期基础数据导入.xlsx')

    # 可以通过命令行参数指定小区名称
    community_name = '梅里花苑三期'
    if len(sys.argv) > 1:
        community_name = sys.argv[1]

    # 执行转换
    success = convert_power_bureau_to_standard(input_file, output_file, community_name)

    if success:
        print("\n" + "="*60)
        print("✅ 转换成功！现在可以使用此文件导入系统")
        print("="*60)
        sys.exit(0)
    else:
        print("\n" + "="*60)
        print("❌ 转换失败")
        print("="*60)
        sys.exit(1)
