import pandas as pd

# 读取原始文件
df = pd.read_excel('D:/AI/power-analysis-system/error/新翔家园基础数据导入.xlsx')

# 映射列名
df_new = pd.DataFrame()
df_new['电表编号'] = df['用户编号'].astype(str)
df_new['记录日期'] = df['费用所属月份'].dt.strftime('%Y-%m')
df_new['用电量'] = df['电量']
df_new['电费金额'] = df['应收金额']
df_new['峰期用电量'] = 0  # 如果没有可以填0
df_new['谷期用电量'] = 0  # 如果没有可以填0

# 保存为新文件
df_new.to_excel('D:/AI/power-analysis-system/error/新翔家园基础数据导入_已转换.xlsx', index=False)

print('转换完成！')
print(f'共 {len(df_new)} 条记录')
print('\n前5行数据：')
print(df_new.head())
