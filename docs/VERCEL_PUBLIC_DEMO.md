# Vercel 公开虚构 Demo

## 用途与边界

这个部署形态只用于远程看界面、核对角色菜单和演练分析口径，不是正式生产环境：

- 只包含“虚构·云栖雅苑试点小区”，不包含真实小区、客户、电表、账单或现场照片；
- 只有能耗管理员、项目经理和只读账号，不创建管理员账号；
- 服务端统一阻断上传、改账、删除、排查状态变更和其他业务写操作；
- SQLite 由受审查的 SQL fixture 在函数临时目录重建，实例冷启动或替换后可能重置；
- 真实试点仍须使用受控数据库、正式账号、备份恢复、HTTPS 和单独的上线验收。

登录页提供三个一键角色入口。公开账号是演示功能的一部分，不应在正式环境复用。

## 部署前检查

1. 运行全部后端测试和前端生产构建；
2. 确认 `backend/public_demo_seed.sql` 只有虚构数据，且没有 `users`、`user_community_access` 或 `audit_logs` 的插入语句；
3. 确认 Git 暂存区没有 `.env`、数据库、日志、Excel/PDF/视频或真实业务资料；
4. 在 Vercel 项目环境中设置至少 32 字符的随机 `SECRET_KEY`，不要写进 Git；
5. 先部署 Preview，完成远程冒烟测试后再决定是否需要 Production 地址。

重新生成 fixture 时，只能使用已通过 Phase 13 验收的完全虚构数据库：

```powershell
python backend/scripts/export_public_demo_fixture.py `
  --source-db <隔离的完整虚构试点.sqlite3> `
  --output backend/public_demo_seed.sql
```

导出脚本以只读方式打开源库，校验固定小区、`PILOT-*` 表号及关键表数量，并排除用户、密码哈希、账号分配和审计日志。

## 远程冒烟测试

- `/health`：应返回 `status=ok`、`auth_required=true`、`public_demo_read_only=true`；
- 登录页：三个角色均能登录；没有管理员入口；
- 能耗管理员：本月工作台默认进入 2026-07，费用拆解、主备组合、用户回款和五条候选可见；
- 项目经理：仅能看到本小区、脱敏回款汇总、现场待办和线路设备；直接访问客户明细应为 403；
- 任一业务写请求：应为 403，并显示公开演示只读说明；
- `/login`、工作台和费用拆解在桌面及手机宽度下没有页面级横向溢出。

Vercel 的 Python Runtime 当前支持 Flask WSGI，但函数实例并不等同于持久服务器；需要长期写入的数据应接独立持久数据库或对象存储。相关配置以 Vercel 官方文档为准：

- https://vercel.com/docs/functions/runtimes/python
- https://vercel.com/docs/frameworks/backend/flask
- https://vercel.com/docs/frameworks/frontend/vite
