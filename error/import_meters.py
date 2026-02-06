import requests
import json

# 后端API地址
BASE_URL = 'http://localhost:5000/api'

# 首先获取"新翔家园"小区ID
def get_community_id():
    """获取新翔家园的小区ID"""
    response = requests.get(f'{BASE_URL}/community/')
    if response.status_code == 200:
        data = response.json()
        if data['success']:
            for community in data['data']:
                if community['name'] == '新翔家园':
                    return community['id']
    return None

# 读取电表数据
with open('D:/AI/power-analysis-system/error/电表数据.json', 'r', encoding='utf-8') as f:
    meter_data = json.load(f)

# 获取小区ID
community_id = get_community_id()

if not community_id:
    print('错误：未找到"新翔家园"小区，请先在网页上创建该小区')
    print('步骤：')
    print('1. 打开 http://localhost:3000')
    print('2. 点击"小区管理"')
    print('3. 点击"添加小区"')
    print('4. 填写：')
    print('   - 小区名称：新翔家园')
    print('   - 管理面积：（填写实际面积）')
    print('5. 点击"确定"')
    print('\n创建完成后，再次运行此脚本')
    exit(1)

print(f'找到小区ID: {community_id}')

# 为每个电表添加community_id
for meter in meter_data['meters']:
    meter['community_id'] = community_id

# 批量创建电表
print(f'\n开始导入 {len(meter_data["meters"])} 个电表...')

response = requests.post(
    f'{BASE_URL}/meter/batch',
    json=meter_data,
    headers={'Content-Type': 'application/json'}
)

if response.status_code == 200:
    result = response.json()
    if result['success']:
        print(f'\n✓ 成功导入: {result["results"]["success"]} 个')
        print(f'✗ 失败: {result["results"]["failed"]} 个')

        if result['results']['errors']:
            print('\n错误详情：')
            for error in result['results']['errors']:
                print(f'  - {error}')
    else:
        print(f'导入失败: {result.get("message", "未知错误")}')
else:
    print(f'请求失败: HTTP {response.status_code}')
    print(response.text)

print('\n电表导入完成！')
