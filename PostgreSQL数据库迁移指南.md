# PostgreSQL 数据库迁移文档

## 概述

本文档说明如何将电耗分析系统的数据库从 SQLite 迁移到 PostgreSQL。迁移工具提供完整的架构创建、数据迁移和验证功能。

**迁移日期**: 2026-02-06
**版本**: 1.0

---

## 目录

1. [为什么要迁移到 PostgreSQL](#为什么要迁移到-postgresql)
2. [环境准备](#环境准备)
3. [迁移前检查](#迁移前检查)
4. [执行迁移](#执行迁移)
5. [验证迁移结果](#验证迁移结果)
6. [更新应用配置](#更新应用配置)
7. [回滚方案](#回滚方案)
8. [常见问题](#常见问题)

---

## 为什么要迁移到 PostgreSQL

### SQLite 的局限性

1. **并发性能**: SQLite 在多用户并发写入时性能受限
2. **数据量**: 当数据超过 100 个电表 × 5 年时，查询性能下降
3. **功能限制**: 缺少高级分析函数和优化器
4. **数据类型**: 类型系统较简单，缺少专用类型（如 JSON、数组）

### PostgreSQL 的优势

1. **高并发**: 支持多用户同时读写
2. **大数据量**: 优化的索引和查询计划器，适合大规模数据
3. **丰富功能**:
   - 高级分析函数（窗口函数、CTE）
   - 全文搜索
   - JSON/JSONB 支持
   - 物化视图
4. **可扩展性**: 支持主从复制、分区表
5. **企业级特性**: 完善的备份恢复、监控工具

---

## 环境准备

### 1. 安装 PostgreSQL

#### Windows

下载并安装 PostgreSQL：https://www.postgresql.org/download/windows/

建议版本：PostgreSQL 14 或更高

#### Linux

```bash
# Ubuntu/Debian
sudo apt update
sudo apt install postgresql postgresql-contrib

# CentOS/RHEL
sudo yum install postgresql-server postgresql-contrib
sudo postgresql-setup initdb
sudo systemctl start postgresql
```

#### macOS

```bash
brew install postgresql
brew services start postgresql
```

### 2. 安装 Python 依赖

确保已安装 `psycopg2` 库：

```bash
cd backend
pip install psycopg2-binary
```

### 3. 创建 PostgreSQL 数据库

```bash
# 连接到 PostgreSQL（默认用户 postgres）
psql -U postgres

# 在 psql 命令行中执行：
CREATE DATABASE power_analysis;
CREATE USER power_user WITH PASSWORD 'your_password_here';
GRANT ALL PRIVILEGES ON DATABASE power_analysis TO power_user;
\q
```

---

## 迁移前检查

### 1. 备份现有数据

```bash
# 备份 SQLite 数据库
cd power-analysis-system
cp data/power_analysis.db data/power_analysis.db.backup
```

### 2. 检查数据完整性

```bash
cd backend/scripts
python verify_migration.py \
  --sqlite-db ../data/power_analysis.db \
  --pg-host localhost \
  --pg-port 5432 \
  --pg-database power_analysis \
  --pg-user postgres \
  --pg-password YOUR_PASSWORD
```

> 注意：首次运行会失败，因为 PostgreSQL 数据库还是空的。这一步只是确保 SQLite 数据库可访问。

---

## 执行迁移

### 迁移命令

```bash
cd backend/scripts

python migrate_to_postgresql.py \
  --sqlite-db ../data/power_analysis.db \
  --pg-host localhost \
  --pg-port 5432 \
  --pg-database power_analysis \
  --pg-user postgres \
  --pg-password YOUR_PASSWORD
```

### 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--sqlite-db` | SQLite 数据库文件路径 | `../data/power_analysis.db` |
| `--pg-host` | PostgreSQL 主机地址 | `localhost` |
| `--pg-port` | PostgreSQL 端口 | `5432` |
| `--pg-database` | PostgreSQL 数据库名 | `power_analysis` |
| `--pg-user` | PostgreSQL 用户名 | `postgres` |
| `--pg-password` | PostgreSQL 密码 | **必填** |

### 迁移流程

迁移脚本将执行以下步骤：

1. **连接数据库**: 连接 SQLite 和 PostgreSQL
2. **创建架构**: 在 PostgreSQL 中创建表结构和索引
3. **迁移数据**: 按顺序迁移四个表的数据
   - `communities` (小区信息)
   - `meters` (电表台账)
   - `power_records` (用电记录)
   - `income_records` (收入记录)
4. **验证数据**: 对比两个数据库的记录数

### 预期输出

```
============================================================
电耗分析系统 - 数据库迁移工具
============================================================
源数据库（SQLite）: /path/to/power_analysis.db
目标数据库（PostgreSQL）: postgres@localhost:5432/power_analysis
============================================================

是否继续执行迁移？这将删除 PostgreSQL 数据库中的现有数据！(yes/no): yes

正在连接 SQLite 数据库: /path/to/power_analysis.db
✓ SQLite 连接成功
正在连接 PostgreSQL 数据库: localhost:5432/power_analysis
✓ PostgreSQL 连接成功

正在创建 PostgreSQL 数据库架构...
✓ 创建 communities 表
✓ 创建 meters 表
✓ 创建 power_records 表
✓ 创建 income_records 表
✓ 数据库架构创建完成

============================================================
开始数据迁移
============================================================

正在迁移表: communities
  找到 1 条记录
✓ 成功迁移 1 条记录

正在迁移表: meters
  找到 26 条记录
✓ 成功迁移 26 条记录

正在迁移表: power_records
  找到 55 条记录
✓ 成功迁移 55 条记录

正在迁移表: income_records
  找到 10 条记录
✓ 成功迁移 10 条记录

============================================================
数据迁移完成！总共迁移 92 条记录
============================================================

============================================================
开始数据验证
============================================================
✓ communities: SQLite=1, PostgreSQL=1
✓ meters: SQLite=26, PostgreSQL=26
✓ power_records: SQLite=55, PostgreSQL=55
✓ income_records: SQLite=10, PostgreSQL=10
============================================================
✓ 数据验证通过！所有表记录数一致
============================================================

✓ SQLite 连接已关闭
✓ PostgreSQL 连接已关闭

迁移完成！
```

---

## 验证迁移结果

### 运行详细验证

```bash
cd backend/scripts

python verify_migration.py \
  --sqlite-db ../data/power_analysis.db \
  --pg-host localhost \
  --pg-port 5432 \
  --pg-database power_analysis \
  --pg-user postgres \
  --pg-password YOUR_PASSWORD
```

### 验证内容

验证脚本会检查以下内容：

1. **记录数验证**: 对比每个表的记录总数
2. **样本数据验证**: 对比前 5 条记录的内容
3. **数据完整性验证**: 检查外键关系
4. **数据统计验证**: 对比总面积、总用电量、总电费、总收入等统计数据

### 验证输出示例

```
======================================================================
1. 记录数验证
======================================================================
表名                   SQLite记录数    PostgreSQL记录数    状态
----------------------------------------------------------------------
communities                       1                  1        ✓
meters                           26                 26        ✓
power_records                    55                 55        ✓
income_records                   10                 10        ✓

======================================================================
2. 样本数据验证
======================================================================

【communities 表】
对比前 5 条记录:
  ✓ 记录 1: {'id': 1, 'name': '新翔家园', 'area': 50000.0}
  匹配率: 1/1

【meters 表】
对比前 5 条记录:
  ✓ 记录 1: {'id': 1, 'meter_no': 'M001', 'meter_type': '公共照明'}
  ✓ 记录 2: {'id': 2, 'meter_no': 'M002', 'meter_type': '电梯'}
  ...
  匹配率: 5/5

======================================================================
3. 数据完整性验证
======================================================================

【meters.community_id 外键】
  ✓

【power_records.meter_id 外键】
  ✓

【income_records.community_id 外键】
  ✓

======================================================================
4. 数据统计验证
======================================================================

【communities 总面积】
  ✓ SQLite: 50000.00, PostgreSQL: 50000.00

【power_records 总用电量】
  ✓ SQLite: 123456.78, PostgreSQL: 123456.78

【power_records 总电费】
  ✓ SQLite: 98765.43, PostgreSQL: 98765.43

【income_records 总收入】
  ✓ SQLite: 12345.67, PostgreSQL: 12345.67

======================================================================
✓ 验证完成！数据迁移成功
======================================================================
```

---

## 更新应用配置

### 1. 修改数据库配置

编辑 `backend/config.py`:

```python
class Config:
    # 原 SQLite 配置（注释掉）
    # SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'data', 'power_analysis.db')

    # 新 PostgreSQL 配置
    SQLALCHEMY_DATABASE_URI = (
        f"postgresql://{os.getenv('DB_USER', 'postgres')}:"
        f"{os.getenv('DB_PASSWORD', 'your_password')}@"
        f"{os.getenv('DB_HOST', 'localhost')}:"
        f"{os.getenv('DB_PORT', '5432')}/"
        f"{os.getenv('DB_NAME', 'power_analysis')}"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False  # 生产环境设为 False
```

### 2. 设置环境变量（可选但推荐）

创建 `.env` 文件（不要提交到 Git）：

```bash
DB_HOST=localhost
DB_PORT=5432
DB_NAME=power_analysis
DB_USER=power_user
DB_PASSWORD=your_secure_password_here
```

然后在应用中使用 `python-dotenv`:

```bash
pip install python-dotenv
```

在 `run.py` 顶部添加：

```python
from dotenv import load_dotenv
load_dotenv()
```

### 3. 更新 requirements.txt

```bash
cd backend
echo "psycopg2-binary==2.9.9" >> requirements.txt
echo "python-dotenv==1.0.0" >> requirements.txt
```

### 4. 重启应用

```bash
cd backend
python run.py
```

验证应用是否正常连接到 PostgreSQL：

- 访问 http://localhost:5001/api/test
- 检查日志输出
- 测试基本的 CRUD 操作

---

## 回滚方案

如果迁移后发现问题，可以快速回滚：

### 方案 1: 切换回 SQLite

编辑 `backend/config.py`，注释掉 PostgreSQL 配置，取消注释 SQLite 配置：

```python
# 回滚到 SQLite
SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'data', 'power_analysis.db')

# 暂时不用 PostgreSQL
# SQLALCHEMY_DATABASE_URI = f"postgresql://..."
```

重启应用即可。

### 方案 2: 重新迁移

如果数据有问题，可以重新运行迁移脚本：

```bash
python migrate_to_postgresql.py \
  --sqlite-db ../data/power_analysis.db.backup \
  --pg-host localhost \
  --pg-database power_analysis \
  --pg-user postgres \
  --pg-password YOUR_PASSWORD
```

---

## 常见问题

### Q1: psycopg2 安装失败

**错误**: `Error: pg_config executable not found`

**解决**:

- Windows: 使用 `psycopg2-binary` 代替 `psycopg2`
- Linux: 安装 PostgreSQL 开发包
  ```bash
  # Ubuntu/Debian
  sudo apt install libpq-dev python3-dev

  # CentOS/RHEL
  sudo yum install postgresql-devel python3-devel
  ```

### Q2: 连接 PostgreSQL 被拒绝

**错误**: `connection refused` 或 `could not connect to server`

**解决**:

1. 检查 PostgreSQL 是否运行:
   ```bash
   # Linux
   sudo systemctl status postgresql

   # Windows (服务管理器中检查)
   # macOS
   brew services list
   ```

2. 检查 `pg_hba.conf` 配置（位于 PostgreSQL 数据目录）:
   ```
   # 允许本地连接
   host    all             all             127.0.0.1/32            md5
   ```

3. 重启 PostgreSQL:
   ```bash
   # Linux
   sudo systemctl restart postgresql

   # Windows (服务管理器中重启)
   # macOS
   brew services restart postgresql
   ```

### Q3: 权限不足错误

**错误**: `permission denied for database` 或 `must be owner of table`

**解决**:

```sql
-- 连接到 PostgreSQL
psql -U postgres

-- 授予用户完整权限
GRANT ALL PRIVILEGES ON DATABASE power_analysis TO power_user;
\c power_analysis
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO power_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO power_user;
```

### Q4: 字符编码问题

**错误**: `character encoding mismatch`

**解决**:

创建数据库时指定编码：

```sql
CREATE DATABASE power_analysis
  WITH ENCODING 'UTF8'
  LC_COLLATE='zh_CN.UTF-8'
  LC_CTYPE='zh_CN.UTF-8'
  TEMPLATE=template0;
```

### Q5: 数据迁移后记录数不一致

**原因**: 可能是迁移过程中有错误或数据被过滤

**解决**:

1. 检查迁移脚本的输出日志
2. 运行验证脚本查看详细差异
3. 检查 SQLite 数据库是否有损坏:
   ```bash
   sqlite3 data/power_analysis.db "PRAGMA integrity_check;"
   ```
4. 如有必要，重新运行迁移脚本

### Q6: 迁移后应用启动慢

**原因**: PostgreSQL 查询计划器可能需要收集统计信息

**解决**:

```sql
-- 连接到数据库
psql -U postgres -d power_analysis

-- 分析所有表，收集统计信息
ANALYZE;

-- 或者对单个表
ANALYZE communities;
ANALYZE meters;
ANALYZE power_records;
ANALYZE income_records;
```

---

## 性能优化建议

迁移到 PostgreSQL 后，可以考虑以下优化：

### 1. 创建额外索引

```sql
-- 针对常见查询的组合索引
CREATE INDEX idx_power_records_date_amount
  ON power_records(record_date, amount);

CREATE INDEX idx_income_records_date_amount
  ON income_records(record_date, amount);
```

### 2. 配置连接池

在 `config.py` 中添加：

```python
SQLALCHEMY_ENGINE_OPTIONS = {
    'pool_size': 10,        # 连接池大小
    'max_overflow': 20,     # 最大溢出连接数
    'pool_timeout': 30,     # 连接超时（秒）
    'pool_recycle': 3600,   # 连接回收时间（秒）
}
```

### 3. 启用查询日志（开发环境）

```python
SQLALCHEMY_ECHO = True  # 打印所有 SQL 查询
```

### 4. 定期维护

```sql
-- 每周运行一次
VACUUM ANALYZE;

-- 重建索引（如果查询变慢）
REINDEX DATABASE power_analysis;
```

---

## 后续扩展

迁移到 PostgreSQL 后，可以利用其高级特性：

1. **物化视图**: 缓存复杂分析结果
2. **分区表**: 按月份分区 power_records 表
3. **JSON 字段**: 存储电表的动态标签
4. **全文搜索**: 搜索备注、描述字段
5. **主从复制**: 读写分离，提高性能

---

## 联系与支持

如有问题，请联系：

- 技术文档：参考 `CLAUDE.md`
- 问题报告：创建 GitHub Issue
- 开发者：Claude Code

---

**迁移完成后，请保留此文档作为参考！**
