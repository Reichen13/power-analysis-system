# Task #13: 异常处理工作流设计方案

**任务状态**: 🚧 开发中
**优先级**: 🔥 高
**开始时间**: 2026-02-06

## 需求分析

### 业务目标
建立从"异常发现"到"问题解决"的完整闭环管理流程，确保每个异常都能得到有效跟踪和处理。

### 核心流程
```
异常发现 → 标记处理中 → 记录整改措施 → 验证效果 → 标记已解决
```

### 功能需求
1. **异常备注**: 记录异常原因和现场情况
2. **整改措施记录**: 详细记录采取的措施
3. **责任人分配**: 明确处理责任人
4. **处理状态追踪**: 实时查看处理进度
5. **效果验证**: 对比整改前后数据

## 数据库设计

### 1. 异常处理记录表 (anomaly_treatments)

```sql
CREATE TABLE anomaly_treatments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    -- 关联信息
    meter_id INTEGER NOT NULL,                 -- 电表ID
    anomaly_date VARCHAR(10) NOT NULL,         -- 异常发生日期 YYYY-MM-DD

    -- 异常信息
    anomaly_type VARCHAR(50),                  -- 异常类型（continuous_high, sudden_increase等）
    anomaly_consumption DECIMAL(10,2),         -- 异常用电量
    anomaly_z_score DECIMAL(6,2),             -- Z-Score值
    anomaly_description TEXT,                  -- 异常描述

    -- 处理状态
    status VARCHAR(20) NOT NULL DEFAULT 'pending',  -- pending/processing/resolved/closed
    priority VARCHAR(20) DEFAULT 'normal',     -- low/normal/high/urgent

    -- 处理信息
    assigned_to VARCHAR(100),                  -- 责任人
    treatment_plan TEXT,                       -- 整改计划
    treatment_actions TEXT,                    -- 已采取的措施
    treatment_cost DECIMAL(10,2),             -- 整改成本

    -- 验证信息
    verification_date DATE,                    -- 验证日期
    verification_result TEXT,                  -- 验证结果
    effectiveness_score INTEGER,               -- 整改效果评分 1-5

    -- 备注
    notes TEXT,                               -- 备注
    attachments TEXT,                         -- 附件路径（JSON）

    -- 时间戳
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP,                    -- 解决时间

    -- 外键
    FOREIGN KEY (meter_id) REFERENCES meters(id) ON DELETE CASCADE
);

-- 索引
CREATE INDEX idx_anomaly_treatments_meter ON anomaly_treatments(meter_id);
CREATE INDEX idx_anomaly_treatments_status ON anomaly_treatments(status);
CREATE INDEX idx_anomaly_treatments_date ON anomaly_treatments(anomaly_date);
CREATE INDEX idx_anomaly_treatments_assigned ON anomaly_treatments(assigned_to);
```

### 2. 整改措施模板表 (treatment_templates)

用于积累经验，建立知识库：

```sql
CREATE TABLE treatment_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    -- 分类
    category VARCHAR(50) NOT NULL,            -- 电表类型（照明、电梯、水泵等）
    anomaly_type VARCHAR(50) NOT NULL,        -- 适用的异常类型

    -- 方案
    title VARCHAR(200) NOT NULL,              -- 方案标题
    description TEXT NOT NULL,                -- 详细描述
    estimated_cost DECIMAL(10,2),            -- 预估成本
    estimated_duration VARCHAR(50),           -- 预估工期

    -- 统计
    usage_count INTEGER DEFAULT 0,            -- 使用次数
    avg_effectiveness DECIMAL(3,2),           -- 平均效果评分

    -- 时间
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## API设计

### 1. 异常处理记录管理

#### 1.1 创建处理记录
```
POST /api/anomaly-treatments
Body:
{
  "meter_id": 1,
  "anomaly_date": "2025-12-15",
  "anomaly_type": "continuous_high",
  "anomaly_consumption": 1234.56,
  "anomaly_z_score": 3.2,
  "anomaly_description": "连续3个月用电量超过均值",
  "priority": "high",
  "assigned_to": "张三",
  "notes": "需要现场勘查"
}
```

#### 1.2 更新处理记录
```
PUT /api/anomaly-treatments/:id
Body:
{
  "status": "processing",
  "treatment_plan": "1. 检查电表计量准确性\n2. 排查是否有违规用电",
  "treatment_actions": "已完成现场勘查，发现配电箱老化",
  "treatment_cost": 2500.00
}
```

#### 1.3 验证整改效果
```
POST /api/anomaly-treatments/:id/verify
Body:
{
  "verification_date": "2026-01-15",
  "verification_result": "更换配电箱后用电量恢复正常",
  "effectiveness_score": 5
}
```

#### 1.4 查询处理记录列表
```
GET /api/anomaly-treatments
Query:
  - status: pending/processing/resolved/closed
  - priority: low/normal/high/urgent
  - assigned_to: 责任人
  - meter_id: 电表ID
  - start_date: 开始日期
  - end_date: 结束日期
  - page: 页码
  - page_size: 每页数量

Response:
{
  "success": true,
  "data": [
    {
      "id": 1,
      "meter_no": "XF-DT-001",
      "meter_type": "照明",
      "location": "1号楼配电间",
      "anomaly_date": "2025-12-15",
      "anomaly_type": "continuous_high",
      "status": "processing",
      "priority": "high",
      "assigned_to": "张三",
      "days_open": 52,
      "created_at": "2025-12-16 10:30:00"
    }
  ],
  "pagination": {...}
}
```

#### 1.5 获取处理记录详情
```
GET /api/anomaly-treatments/:id

Response:
{
  "success": true,
  "treatment": {
    "id": 1,
    "meter": {...},
    "anomaly_info": {...},
    "treatment_info": {...},
    "verification_info": {...},
    "timeline": [
      {
        "date": "2025-12-16 10:30:00",
        "action": "创建处理记录",
        "user": "系统"
      },
      {
        "date": "2025-12-16 14:20:00",
        "action": "分配给张三",
        "user": "管理员"
      }
    ]
  }
}
```

#### 1.6 获取处理统计
```
GET /api/anomaly-treatments/statistics

Response:
{
  "success": true,
  "statistics": {
    "total": 156,
    "pending": 12,
    "processing": 35,
    "resolved": 98,
    "closed": 11,
    "avg_resolution_days": 15.5,
    "resolution_rate": 87.5,
    "by_priority": {
      "urgent": 5,
      "high": 23,
      "normal": 78,
      "low": 50
    },
    "by_assigned": [
      {"name": "张三", "count": 45, "resolved": 38},
      {"name": "李四", "count": 32, "resolved": 28}
    ]
  }
}
```

### 2. 整改措施模板管理

#### 2.1 查询模板库
```
GET /api/treatment-templates
Query:
  - category: 电表类型
  - anomaly_type: 异常类型

Response:
{
  "success": true,
  "templates": [
    {
      "id": 1,
      "title": "照明电表持续高耗用处理方案",
      "description": "...",
      "estimated_cost": 2000.00,
      "usage_count": 15,
      "avg_effectiveness": 4.2
    }
  ]
}
```

#### 2.2 创建模板
```
POST /api/treatment-templates
Body:
{
  "category": "照明",
  "anomaly_type": "continuous_high",
  "title": "更换老化配电设备",
  "description": "适用于长期使用导致的设备老化...",
  "estimated_cost": 3000.00,
  "estimated_duration": "2-3天"
}
```

## 前端页面设计

### 1. 异常处理工作台 (AnomalyTreatmentWorkbench.vue)

**页面路由**: `/anomaly-treatment`

**页面布局**:
```
┌─────────────────────────────────────────────────────┐
│  异常处理工作台                                        │
├─────────────────────────────────────────────────────┤
│  [统计卡片区]                                         │
│  ┌──────┐  ┌──────┐  ┌──────┐  ┌──────┐             │
│  │待处理 │  │处理中│  │已解决│  │平均   │             │
│  │  12  │  │  35  │  │  98  │  │15.5天│             │
│  └──────┘  └──────┘  └──────┘  └──────┘             │
├─────────────────────────────────────────────────────┤
│  [筛选条件]                                           │
│  状态: [所有▼] 优先级: [所有▼] 责任人: [所有▼]         │
│  电表类型: [所有▼] 日期范围: [_____ 至 _____]          │
│  [查询] [重置] [新建处理记录]                         │
├─────────────────────────────────────────────────────┤
│  [处理记录列表]                                        │
│  ┌────────────────────────────────────────────────┐  │
│  │ □  电表编号  位置  异常类型  优先级 责任人 状态  │  │
│  │ □  XF-DT-001 1号楼  持续高耗  高   张三  处理中 │  │
│  │    已开启52天                                   │  │
│  │    [查看详情] [更新状态] [验证效果]              │  │
│  ├────────────────────────────────────────────────┤  │
│  │ ... 更多记录 ...                               │  │
│  └────────────────────────────────────────────────┘  │
│  [分页控件]                                          │
└─────────────────────────────────────────────────────┘
```

### 2. 处理记录详情对话框

**功能区块**:
```
┌─────────────────────────────────────────┐
│  处理记录详情                              │
├─────────────────────────────────────────┤
│  [基本信息]                              │
│  电表: XF-DT-001 (1号楼配电间 - 照明)     │
│  异常日期: 2025-12-15                    │
│  异常类型: 连续高耗用                     │
│  异常值: 1,234.56 kWh (Z-Score: 3.2)    │
├─────────────────────────────────────────┤
│  [处理状态]                              │
│  当前状态: ●处理中                        │
│  优先级: 🔴高                            │
│  责任人: 张三                            │
│  已开启: 52天                            │
├─────────────────────────────────────────┤
│  [整改计划]                              │
│  1. 检查电表计量准确性                    │
│  2. 排查是否有违规用电                    │
│  3. 检查配电设备是否老化                  │
├─────────────────────────────────────────┤
│  [已采取措施]                            │
│  2025-12-16: 完成现场勘查                │
│  2025-12-18: 发现配电箱老化，已安排更换    │
│  2025-12-20: 更换配电箱完成              │
│                                         │
│  整改成本: ¥2,500.00                    │
├─────────────────────────────────────────┤
│  [效果验证]                              │
│  验证日期: 2026-01-15                    │
│  验证结果: 更换后用电量恢复正常           │
│  效果评分: ★★★★★                        │
├─────────────────────────────────────────┤
│  [时间线]                                │
│  ● 2025-12-16 10:30 创建记录 (系统)      │
│  ● 2025-12-16 14:20 分配给张三 (管理员)   │
│  ● 2025-12-18 09:15 开始处理 (张三)      │
│  ● 2025-12-20 16:40 措施实施 (张三)      │
│  ● 2026-01-15 10:00 效果验证 (张三)      │
├─────────────────────────────────────────┤
│  [操作按钮]                              │
│  [更新状态] [编辑措施] [验证效果] [关闭]   │
└─────────────────────────────────────────┘
```

### 3. 新建/编辑处理记录对话框

**表单字段**:
```
基本信息:
  - 电表选择 (下拉搜索)
  - 异常日期 (日期选择)
  - 异常类型 (单选)
  - 优先级 (单选: 低/普通/高/紧急)

处理信息:
  - 责任人 (输入框)
  - 整改计划 (多行文本)
  - 备注 (多行文本)

快速选择:
  - 从模板库选择整改方案 (可选)
```

### 4. 效果验证对话框

**表单字段**:
```
验证信息:
  - 验证日期 (日期选择)
  - 验证结果 (多行文本)
  - 效果评分 (星级评分 1-5星)

对比数据:
  - 整改前用电量: 1,234.56 kWh
  - 整改后用电量: 856.32 kWh
  - 降低幅度: -30.6%

[图表] 整改前后用电量对比
```

## 功能特性

### 1. 状态流转规则
```
pending (待处理)
  ↓ 分配责任人
processing (处理中)
  ↓ 措施实施完成
resolved (已解决)
  ↓ 效果验证通过
closed (已关闭)
```

### 2. 自动化功能
- 从异常仪表盘一键创建处理记录
- 超期未处理自动提醒（7天未更新）
- 整改效果自动验证（对比前后数据）

### 3. 数据可视化
- 处理进度仪表盘
- 责任人工作量统计
- 整改效果统计
- 平均处理时长趋势

### 4. 知识库积累
- 记录有效的整改措施
- 统计措施使用频次和效果
- 形成最佳实践模板

## 实现计划

### Phase 1: 数据库和后端API (2-3小时)
- [x] 创建数据模型
- [ ] 实现Service层业务逻辑
- [ ] 实现API路由
- [ ] 单元测试

### Phase 2: 前端页面 (3-4小时)
- [ ] 异常处理工作台页面
- [ ] 处理记录详情对话框
- [ ] 新建/编辑表单
- [ ] 效果验证表单

### Phase 3: 集成和优化 (1-2小时)
- [ ] 与异常仪表盘集成（快捷创建按钮）
- [ ] 数据可视化组件
- [ ] 用户体验优化
- [ ] 完整测试

## 预期效果

### 管理效率提升
- **问题跟踪**: 所有异常100%记录在案
- **责任明确**: 每个问题都有明确的负责人
- **进度透明**: 实时查看处理状态
- **经验积累**: 形成可复用的整改方案库

### 业务价值
- **闭环管理**: 从发现到解决的完整流程
- **数据驱动**: 用数据验证整改效果
- **知识沉淀**: 建立企业知识库
- **持续改进**: 通过统计分析优化流程

## 技术要点

### 后端
- SQLAlchemy ORM模型设计
- 状态机模式管理流转
- 时间线生成算法
- 效果对比计算

### 前端
- Element Plus表单验证
- 状态标签颜色编码
- 时间线组件
- 星级评分组件

### 数据库
- 合理的索引设计
- 外键约束
- 触发器更新updated_at

## 后续扩展

### V2.0 功能
- 移动端APP推送提醒
- 工单打印功能
- 照片附件上传
- 微信/钉钉集成
- 自动生成整改报告

### 数据分析
- 异常处理效率分析
- 成本效益分析
- 责任人绩效考核
- 整改措施有效性排名
