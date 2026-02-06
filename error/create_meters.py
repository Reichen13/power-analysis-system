import pandas as pd
import json

# 读取原始文件
df = pd.read_excel('D:/AI/power-analysis-system/error/新翔家园基础数据导入.xlsx')

# 获取唯一的电表
meters = df[['用户编号', '用电地址']].drop_duplicates()

# 自动识别电表类型
def classify_meter_type(location):
    """根据位置自动识别电表类型"""
    location = str(location).lower()

    if '商铺' in location:
        return '商铺'
    elif '照明' in location or '亮化' in location:
        return '公共照明'
    elif '电梯' in location:
        return '电梯'
    elif '水泵' in location or '排水泵' in location or '消防泵' in location:
        return '水泵'
    elif '风机' in location or '排烟' in location:
        return '空调'
    elif '消控' in location:
        return '其他'
    elif '物业' in location:
        return '其他'
    else:
        return '其他'

# 构建电表数据
meter_list = []
for _, row in meters.iterrows():
    meter_list.append({
        'meter_no': str(row['用户编号']),
        'meter_type': classify_meter_type(row['用电地址']),
        'location': row['用电地址'],
        'description': f"新翔家园 - {row['用电地址']}"
    })

# 生成JSON数据（用于API批量导入）
output = {
    'meters': meter_list
}

with open('D:/AI/power-analysis-system/error/电表数据.json', 'w', encoding='utf-8') as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

# 生成CSV（方便查看）
df_meters = pd.DataFrame(meter_list)
df_meters.to_csv('D:/AI/power-analysis-system/error/电表列表.csv', index=False, encoding='utf-8-sig')

print('电表数据生成完成！')
print(f'共 {len(meter_list)} 个电表')
print('\n电表分类统计：')
print(df_meters['meter_type'].value_counts())
print('\n前10个电表：')
print(df_meters.head(10))
