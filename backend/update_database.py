import sqlite3

# 连接数据库
conn = sqlite3.connect('D:/AI/power-analysis-system/backend/power_analysis.db')
cursor = conn.cursor()

# 检查income_records表是否存在
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='income_records'")
table_exists = cursor.fetchone()

if table_exists:
    print('income_records表已存在，添加新字段...')

    # 获取现有列
    cursor.execute("PRAGMA table_info(income_records)")
    existing_columns = [row[1] for row in cursor.fetchall()]
    print(f'现有字段: {existing_columns}')

    # 需要添加的新字段
    new_columns = {
        'meter_id': 'INTEGER',
        'consumption': 'FLOAT',
        'unit_price': 'FLOAT',
        'customer_name': 'VARCHAR(100)',
        'updated_at': 'DATETIME'
    }

    # 添加缺失的字段
    for col_name, col_type in new_columns.items():
        if col_name not in existing_columns:
            try:
                cursor.execute(f'ALTER TABLE income_records ADD COLUMN {col_name} {col_type}')
                print(f'✓ 添加字段: {col_name}')
            except Exception as e:
                print(f'✗ 添加字段 {col_name} 失败: {e}')

    conn.commit()
    print('\n数据库更新完成！')
else:
    print('income_records表不存在，运行后端会自动创建')

conn.close()
