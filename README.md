# 电耗分析系统 MVP

一个用于物业公司电费精细化管理的Web系统，支持小区电表管理、用电数据导入和四层分析。

## 技术栈

### 后端
- Python 3.8+
- Flask 3.0
- SQLAlchemy (ORM)
- SQLite (数据库)
- Pandas (Excel处理)
- NumPy & SciPy (数据分析)

### 前端
- Vue 3
- Element Plus (UI组件库)
- ECharts (图表)
- Axios (HTTP请求)
- Vite (构建工具)

## 功能特性

### 已实现（MVP）

#### 第一层分析 - 电表级别
- ✅ 单表历史数据对比
- ✅ 同比环比分析
- ✅ 异常检测（基于标准差）
- ✅ 用电趋势图

#### 第二层分析 - 小区级别
- ✅ 汇总所有电表数据
- ✅ 按电表类型分类统计
- ✅ 小区用电趋势分析
- ✅ 可视化展示

#### 基础功能
- ✅ 小区信息管理（CRUD）
- ✅ 电表台账管理（CRUD）
- ✅ Excel数据导入（带预览验证）
- ✅ 数据导入模板下载
- ✅ 响应式界面设计

### 待扩展（后续版本）

#### 第三层分析 - 净负担
- 电费收入管理（业主用电、充电桩等）
- 收支对比分析
- 实际电费负担计算

#### 第四层分析 - 标准化指标
- 单位面积用电量（kWh/㎡）
- 单位面积电费（元/㎡）
- 跨小区横向对比

#### 高级功能
- 用户权限管理
- 数据导出（PDF/Excel报表）
- 预警通知
- 整改建议知识库
- 峰谷电价分析

## 项目结构

```
power-analysis-system/
├── backend/                 # 后端
│   ├── app/
│   │   ├── models/         # 数据库模型
│   │   ├── routes/         # API路由
│   │   ├── services/       # 业务逻辑
│   │   └── __init__.py
│   ├── config.py           # 配置文件
│   ├── run.py              # 启动文件
│   └── requirements.txt    # Python依赖
├── frontend/               # 前端
│   ├── src/
│   │   ├── api/           # API请求
│   │   ├── components/    # Vue组件
│   │   ├── views/         # 页面
│   │   ├── router/        # 路由
│   │   ├── utils/         # 工具函数
│   │   ├── App.vue        # 根组件
│   │   └── main.js        # 入口文件
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── data/                   # 数据目录
│   ├── uploads/           # 上传文件
│   └── exports/           # 导出文件
└── README.md
```

## 安装部署

### 1. 后端安装

```bash
cd power-analysis-system/backend

# 安装Python依赖
pip install -r requirements.txt

# 启动后端服务
python run.py
```

后端服务将运行在 `http://localhost:5000`

### 2. 前端安装

```bash
cd power-analysis-system/frontend

# 安装Node依赖
npm install

# 启动开发服务器
npm run dev
```

前端服务将运行在 `http://localhost:3000`

### 3. 访问系统

打开浏览器访问：`http://localhost:3000`

## 使用流程

### 第一步：创建小区
1. 进入"小区管理"页面
2. 点击"添加小区"
3. 填写小区名称、管理面积等信息
4. 保存

### 第二步：添加电表
1. 进入"电表管理"页面
2. 点击"添加电表"
3. 填写电表编号、选择所属小区、电表类型等
4. 保存

### 第三步：导入数据
1. 进入"数据导入"页面
2. 下载Excel导入模板
3. 按照模板格式填写数据：
   - 电表编号（必须在系统中已存在）
   - 记录日期（格式：yyyy-mm，如：2024-01）
   - 用电量（kWh）
   - 电费金额（元）
   - 峰期用电量（可选）
   - 谷期用电量（可选）
4. 上传填好的Excel文件
5. 预览验证数据
6. 确认导入

### 第四步：查看分析
1. 进入"数据分析"页面
2. 选择分析类型：
   - 第一层：电表分析
   - 第二层：小区分析
3. 选择具体的电表或小区
4. 查看分析结果和图表

## 数据库模型

### Community（小区）
- id: 主键
- name: 小区名称
- area: 管理面积（㎡）
- building_type: 建筑类型
- address: 地址

### Meter（电表）
- id: 主键
- meter_no: 电表编号
- community_id: 所属小区
- meter_type: 电表类型（公共照明、电梯、水泵等）
- location: 安装位置
- is_active: 是否启用

### PowerRecord（用电记录）
- id: 主键
- meter_id: 电表ID
- record_date: 记录日期（年月）
- consumption: 用电量（kWh）
- amount: 电费金额（元）
- peak_consumption: 峰期用电量
- valley_consumption: 谷期用电量

### IncomeRecord（电费收入）
- id: 主键
- community_id: 所属小区
- record_date: 记录日期
- income_type: 收入类型（业主用电、充电桩等）
- amount: 收入金额（元）

## API接口

### 小区管理
- GET /api/community/ - 获取小区列表
- GET /api/community/{id} - 获取单个小区
- POST /api/community/ - 创建小区
- PUT /api/community/{id} - 更新小区
- DELETE /api/community/{id} - 删除小区

### 电表管理
- GET /api/meter/ - 获取电表列表
- GET /api/meter/{id} - 获取单个电表
- POST /api/meter/ - 创建电表
- PUT /api/meter/{id} - 更新电表
- DELETE /api/meter/{id} - 删除电表

### 数据分析
- GET /api/analysis/import/template - 下载导入模板
- POST /api/analysis/import/preview - 预览导入数据
- POST /api/analysis/import/confirm - 确认导入
- GET /api/analysis/meter/{id} - 电表分析
- GET /api/analysis/community/{id} - 小区分析

## 异常检测算法

系统使用**Z-Score标准差法**进行异常检测：

1. 计算历史数据的均值（μ）和标准差（σ）
2. 对每条记录计算Z-Score: `Z = |x - μ| / σ`
3. 当Z-Score > 2.0时，标记为异常
4. 异常等级：
   - 中度异常：2.0 < Z-Score ≤ 3.0
   - 严重异常：Z-Score > 3.0

## 配置说明

### 后端配置（config.py）
- `SQLALCHEMY_DATABASE_URI`: 数据库连接
- `MAX_CONTENT_LENGTH`: 文件上传大小限制（默认16MB）
- `ANOMALY_THRESHOLD`: 异常检测阈值（默认2.0）
- `CHANGE_RATE_WARNING`: 变化率预警阈值（默认20%）

### 前端配置（vite.config.js）
- `server.port`: 前端端口（默认3000）
- `server.proxy`: 后端代理配置

## 开发建议

### 数据准备
1. 建议至少导入3个月以上的历史数据
2. 确保电表编号在导入前已在系统中创建
3. 日期格式严格按照 yyyy-mm 格式

### 性能优化
- 当前MVP版本适用于10-30个电表、1-2年数据
- 如果数据量增大，建议：
  - 使用PostgreSQL替代SQLite
  - 添加数据分页
  - 使用缓存（Redis）

### 安全建议
- 生产环境修改SECRET_KEY
- 添加用户认证系统
- 启用HTTPS
- 限制文件上传类型

## 常见问题

### 1. 导入数据时提示"电表不存在"
- 确保Excel中的电表编号与系统中的电表编号完全一致
- 先在"电表管理"中创建电表，再导入数据

### 2. 图表不显示
- 确保已导入足够的历史数据（至少3条记录）
- 检查浏览器控制台是否有JavaScript错误

### 3. 后端启动失败
- 检查Python版本（需要3.8+）
- 确保所有依赖已正确安装
- 检查端口5000是否被占用

## 后续开发计划

### 短期（1-2周）
- [ ] 第三层分析：电费收入管理和净负担计算
- [ ] 数据导出功能（Excel报表）
- [ ] 批量电表导入

### 中期（3-4周）
- [ ] 第四层分析：标准化指标和横向对比
- [ ] 用户权限系统
- [ ] 预警通知功能
- [ ] 整改措施记录

### 长期（2-3个月）
- [ ] 移动端适配
- [ ] 数据看板（Dashboard）
- [ ] 高级图表分析
- [ ] 整改建议智能推荐
- [ ] 多租户支持

## 技术支持

如有问题，请检查：
1. Python和Node.js版本是否符合要求
2. 依赖是否正确安装
3. 端口是否被占用
4. 数据格式是否正确

## 许可证

MIT License
