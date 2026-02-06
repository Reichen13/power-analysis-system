import sqlite3

# 连接数据库
conn = sqlite3.connect('D:/AI/power-analysis-system/backend/power_analysis.db')
cursor = conn.cursor()

print('开始更新income_records表...')

# 获取现有列
try:
    cursor.execute("PRAGMA table_info(income_records)")
    existing_columns = [row[1] for row in cursor.fetchall()]
    print(f'\n现有字段: {existing_columns}')

    # 需要添加的新字段
    new_columns = {
        'meter_id': 'INTEGER',
        'consumption': 'FLOAT',
        'unit_price': 'FLOAT',
        'customer_name': 'VARCHAR(100)',
        'updated_at': 'DATETIME'
    }

    print('\n正在添加新字段...')
    # 添加缺失的字段
    for col_name, col_type in new_columns.items():
        if col_name not in existing_columns:
            try:
                cursor.execute(f'ALTER TABLE income_records ADD COLUMN {col_name} {col_type}')
                print(f'  ✓ 添加字段: {col_name} ({col_type})')
            except Exception as e:
                print(f'  ✗ 添加字段 {col_name} 失败: {e}')
        else:
            print(f'  - 字段已存在: {col_name}')

    conn.commit()

    # 验证更新
    cursor.execute("PRAGMA table_info(income_records)")
    updated_columns = [row[1] for row in cursor.fetchall()]
    print(f'\n更新后的字段: {updated_columns}')
    print('\n✓ 数据库更新完成！')

except Exception as e:
    print(f'\n✗ 错误: {e}')

conn.close()
