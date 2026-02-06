"""
根据原始文件的用电地址信息更新电表分类
"""
import pandas as pd
import requests

# 读取原始文件获取电表分类信息
df = pd.read_excel('新翔家园基础数据导入.xlsx')

# 提取每个电表编号对应的用电地址（取第一次出现的）
meter_info = df.groupby('用户编号').first()[['用电地址']].reset_index()
meter_info.columns = ['电表编号', '用电地址']

print(f"找到 {len(meter_info)} 个电表的分类信息\n")

def classify_meter_from_address(address):
    """根据用电地址智能分类"""
    address = str(address)

    # 商铺
    if '商铺' in address:
        return '商铺', address
    # 电梯（包括电梯水泵）
    elif '电梯' in address:
        return '电梯', address
    # 水泵相关
    elif '水泵' in address or '消防泵' in address:
        if '生活水泵' in address:
            return '生活水泵', address
        elif '消防泵' in address:
            return '消防水泵', address
        elif '排水泵' in address:
            return '排水泵', address
        else:
            return '水泵', address
    # 照明
    elif '照明' in address or '亮化' in address:
        return '公共照明', address
    # 风机
    elif '风机' in address or '排烟' in address:
        return '通风设备', address
    # 物业
    elif '物业' in address:
        return '物业用电', address
    # 消控室
    elif '消控室' in address:
        return '消控室', address
    # 其他
    else:
        return '其他', address

# API地址
api_url = 'http://localhost:5000/api/meter/'

# 更新电表分类
success_count = 0
failed_count = 0

print("电表编号\t\t类型\t\t位置")
print("=" * 80)

for _, row in meter_info.iterrows():
    meter_no = str(row['电表编号'])
    address = row['用电地址']

    meter_type, location = classify_meter_from_address(address)

    # 先获取电表ID
    try:
        response = requests.get(api_url)
        if response.status_code == 200:
            result = response.json()
            meters = result.get('data', [])

            # 查找对应的电表
            target_meter = None
            for meter in meters:
                if str(meter['meter_no']) == meter_no:
                    target_meter = meter
                    break

            if target_meter:
                meter_id = target_meter['id']

                # 更新电表信息
                update_data = {
                    'meter_type': meter_type,
                    'location': location
                }

                update_response = requests.put(f'{api_url}{meter_id}', json=update_data)
                if update_response.status_code == 200:
                    update_result = update_response.json()
                    if update_result.get('success'):
                        success_count += 1
                        print(f"{meter_no}\t{meter_type:12s}\t{location}")
                    else:
                        failed_count += 1
                        print(f"✗ {meter_no} 更新失败: {update_result.get('message')}")
                else:
                    failed_count += 1
                    print(f"✗ {meter_no} HTTP错误: {update_response.status_code}")
            else:
                failed_count += 1
                print(f"✗ {meter_no} 未找到对应电表")
        else:
            failed_count += 1
            print(f"✗ 获取电表列表失败")
    except Exception as e:
        failed_count += 1
        print(f"✗ {meter_no} 异常: {str(e)}")

print("\n" + "=" * 80)
print(f"更新完成！成功: {success_count}, 失败: {failed_count}")

# 统计电表类型分布
print("\n电表类型分布:")
type_counts = {}
for _, row in meter_info.iterrows():
    meter_type, _ = classify_meter_from_address(row['用电地址'])
    type_counts[meter_type] = type_counts.get(meter_type, 0) + 1

for meter_type, count in sorted(type_counts.items(), key=lambda x: x[1], reverse=True):
    print(f"  {meter_type}: {count}个")
