"""
从已转换的Excel文件中自动提取电表编号并创建电表
"""
import pandas as pd
import requests

# 读取Excel文件
excel_file = '新翔家园基础数据导入_已转换.xlsx'
df = pd.read_excel(excel_file)

# 获取所有唯一的电表编号
unique_meters = df['电表编号'].unique()
print(f"发现 {len(unique_meters)} 个唯一电表编号")

# 小区ID（新翔家园）
community_id = 1

# API地址
api_url = 'http://localhost:5000/api/meter/'

# 根据电表编号自动判断类型和位置
def classify_meter(meter_no):
    """根据电表编号或位置自动分类"""
    meter_no_str = str(meter_no)

    # 这里简化处理，实际应根据电表编号规律或位置信息分类
    # 目前先统一设置为"公共照明"，后续可以手动调整
    return {
        'meter_type': '公共照明',
        'location': f'电表{meter_no_str[-4:]}'  # 使用后4位作为位置标识
    }

# 创建电表
success_count = 0
failed_count = 0
failed_meters = []

for meter_no in unique_meters:
    meter_info = classify_meter(meter_no)

    meter_data = {
        'meter_no': str(meter_no),
        'community_id': community_id,
        'meter_type': meter_info['meter_type'],
        'location': meter_info['location'],
        'description': '从用电记录自动创建'
    }

    try:
        response = requests.post(api_url, json=meter_data)
        if response.status_code == 200 or response.status_code == 201:
            result = response.json()
            if result.get('success'):
                success_count += 1
                print(f"✓ 创建成功: {meter_no} - {meter_info['meter_type']} - {meter_info['location']}")
            else:
                failed_count += 1
                failed_meters.append(meter_no)
                print(f"✗ 创建失败: {meter_no} - {result.get('message', '未知错误')}")
        else:
            failed_count += 1
            failed_meters.append(meter_no)
            print(f"✗ HTTP错误: {meter_no} - 状态码 {response.status_code}")
    except Exception as e:
        failed_count += 1
        failed_meters.append(meter_no)
        print(f"✗ 异常错误: {meter_no} - {str(e)}")

print(f"\n" + "="*50)
print(f"创建完成！")
print(f"成功: {success_count}")
print(f"失败: {failed_count}")
if failed_meters:
    print(f"失败的电表编号: {failed_meters}")
