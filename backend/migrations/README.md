# 数据库迁移

`20260819_v2_foundation.py` 为月度事实、导入审计和代收代付应收/实收字段做加法迁移。

先只查看计划：

```powershell
python backend/migrations/20260819_v2_foundation.py
```

确认数据库地址和操作列表后再执行：

```powershell
python backend/migrations/20260819_v2_foundation.py --apply
```

SQLite 执行前会在原数据库旁自动生成带时间戳的 `.bak` 备份。脚本不会删除表或覆盖旧字段，旧 `IncomeRecord.amount` 会回填为应收和实收以保持历史口径。

## 单小区试点领域表（v3）

完成 v2 后，再为供电组合、逻辑线路、多设备、主备切换、用户内部抄表及“一笔应收多笔回款”创建加法表：

```powershell
python backend/migrations/20260819_v3_pilot_domain.py
python backend/migrations/20260819_v3_pilot_domain.py --apply
```

第一条命令仅展示计划；第二条才执行。SQLite 同样会先做完整性校验备份。v3 不删除、不改写现有业务记录，可重复执行。

## 代收代付账本完整性（v4）

完成 v3 后，再补齐整数分金额、导入批次/源行追溯和回款冲销审计字段：

```powershell
python backend/migrations/20260819_v4_recovery_ledger_integrity.py
python backend/migrations/20260819_v4_recovery_ledger_integrity.py --apply
```

第一条命令仅展示计划；第二条才执行。SQLite 会先生成校验通过的备份。v4 只增加字段与索引，并把旧的元金额按 `ROUND_HALF_UP` 回填为整数分；不会删除应收、回款或旧金额字段，可重复执行。
