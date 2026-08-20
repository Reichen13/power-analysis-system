# v2 试点与生产部署边界

## 1. 本地试点

本地试点可先使用 SQLite，默认保持 `APP_ENV=development`、`AUTH_REQUIRED=false`，便于在迁移后的副本上验收。该模式只适合单机、受控网络和脱敏/授权数据，不代表生产安全配置。

`.env.example` 只是环境变量清单，应用不会自动读取 `.env`；请在 PowerShell 或受控进程管理器中注入。后端开发服务器默认只监听 `127.0.0.1:5000`，不会自动暴露到局域网。
未启用登录时，删除接口和批量数据清理默认返回 403。旧版 `/api/data-management/...` 清理/删除逻辑不覆盖新领域表，现已永久返回 410，即使管理员或 `ALLOW_DESTRUCTIVE_OPERATIONS=true` 也不能重新开放；真实数据清理必须另行设计全域、备份可恢复的流程。

`APP_HOST` 只要不是本机回环地址（`127.0.0.1`、`::1` 或 `localhost`），应用在任何环境都要求 `AUTH_REQUIRED=true`，否则启动即失败。不要用 `0.0.0.0` 暴露无认证演示服务。

启用本地账号：

1. 设置独立 `SECRET_KEY`，并将 `AUTH_REQUIRED=true`。
2. 运行 `python backend/scripts/create_admin.py --username admin`，密码只在终端交互输入。
3. 重新启动后端，在 `/login` 登录；再由管理员 API 创建 operator 或 viewer。

角色边界：

- admin：账号管理、删除和数据管理；
- operator：导入、扫描、指派、排查、整改和复核，但不能删除；
- viewer：只读查看，所有写请求返回 403；仍须由管理员显式分配小区，未分配时零可见。

所有已登录写请求都要求 CSRF token。审计日志仅记录操作者、接口、资源 ID、状态码和 request ID，不保存上传行或业务正文。

## 2. 数据库升级

先查看计划，不修改数据库：

```powershell
python backend/migrations/20260819_v2_foundation.py
```

核对目标数据库并完成独立备份后，才执行：

```powershell
python backend/migrations/20260819_v2_foundation.py --apply
```

SQLite 迁移脚本会在原库旁再生成时间戳 `.bak`。正式切换前仍应另做受保护目录备份：

```powershell
python backend/scripts/backup_database.py --output-dir D:\protected-backups\power-analysis
```

备份包含真实业务数据，不应放入 Git、普通共享盘或聊天附件。脚本不自动删除历史备份；保留策略应由管理员单独确认。

## 3. 生产启动硬门槛

非本机监听的认证闸门适用于开发、试点和生产；这是早于生产配置检查的统一安全门槛。

`APP_ENV=production` 时，应用会拒绝以下配置：

- 未启用 `AUTH_REQUIRED`；
- `SECRET_KEY` 少于 32 字符或仍为开发默认值；
- 返回内部异常详情；
- 未启用 HTTPS 安全 Cookie；
- 仍允许应用启动时自动建表。

生产建议 PostgreSQL、反向代理 HTTPS、固定 CORS 来源和独立备份目录。数据库密码通过服务账户的安全环境注入，不写入 `.env.example`、日志或部署文档。

推荐环境变量：

```text
APP_ENV=production
APP_HOST=127.0.0.1
AUTH_REQUIRED=true
AUTO_CREATE_SCHEMA=false
ALLOW_DESTRUCTIVE_OPERATIONS=false
SESSION_COOKIE_SECURE=true
RETURN_ERROR_DETAILS=false
SECRET_KEY=<独立随机值>
CORS_ORIGINS=https://energy.example.internal
DB_TYPE=postgresql
```

生产 schema 只运行显式迁移；不要使用仓库内旧的删表/重建脚本。
空数据库可由 v2 显式迁移创建完整 schema；检测到核心表只存在一部分时迁移会停止，避免在未知残缺库上继续写入。
旧 `migrate_to_postgresql.py` 与旧抽样验证 CLI 已默认停用；旧清理脚本也要求先显式声明已验证备份。不要为了绕过门槛在正式库中启用它们。

## 4. 上线核验

1. `/health` 返回 database=`ok`、auth_required=`true`、environment=`production`。
2. 未分配小区的 viewer 看不到任何小区或用户明细；operator 无法进入数据管理；admin 可查看脱敏审计日志和数据统计，但旧版批量清理接口返回 410。
3. 标准模板和一份脱敏的供电公司样表分别完成预览与确认。
4. 代收代付样例核对“应收、实收、未收、净负担”四个金额。
5. 重复批次确认返回 409，同表同月冲突不覆盖旧事实。
6. 异常扫描重复运行不重复建事件，现场闭环至少完成一条演练；复核节点应留有证据编号、验证方法和复核月份。
7. 从备份副本恢复后，核对 manifest 的 SHA-256、完整性和表记录数。
8. 临时用 `APP_HOST=0.0.0.0`、`AUTH_REQUIRED=false` 启动一次，应在进程监听端口前明确失败；随后恢复计划配置。

## 5. 已知边界

- 当前账号为本地账号，不是企业单点登录；公网部署前应接企业身份系统或放在严格受控内网。
- SQLite 仅适合单机试点；多用户并发和正式生产应使用 PostgreSQL。
- 月度异常是筛查候选，不能代替电气安全检测、计量鉴定或责任认定。
- 天气、入住率、设备运行时长和电气拓扑尚需物业补充，缺失时页面会保留“待核实”而不填造原因。
