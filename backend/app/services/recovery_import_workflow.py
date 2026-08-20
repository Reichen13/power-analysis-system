"""Audited import workflow for electricity cost recovery records."""

import io
import math
from collections import Counter
from datetime import datetime

import pandas as pd
from flask import current_app

from app import db
from app.models import Community, ImportBatch, IncomeRecord, Meter
from app.services.import_batch_service import ImportBatchService
from app.services.import_service import ExcelImportService
from app.services.tabular_data_service import TabularDataService


class RecoveryImportWorkflow:
    FIELD_ALIASES = {
        "community_name": ["小区名称", "项目名称", "小区", "项目"],
        "record_month": ["费用所属月份", "应收年月", "记录日期", "月份", "账期"],
        "recovery_type": ["代收类型", "收入类型", "回收类型", "类型"],
        "customer_name": ["客户名称", "计费对象", "商户名称", "租户", "用户名称"],
        "meter_no": ["电表编号", "用户编号", "户号"],
        "receivable_amount": ["应收金额", "本期应收", "应收电费"],
        "received_amount": ["实收金额", "已收金额", "收入金额", "回款金额"],
        "received_date": ["回款日期", "收款日期", "实收日期"],
        "consumption": ["用电量(kWh)", "用电量", "电量", "结算电量"],
        "unit_price": ["单价(元/kWh)", "单价", "电费单价"],
        "external_reference": ["单据号", "参考号", "流水号", "账单号"],
        "description": ["备注", "说明", "描述"],
    }
    VALID_TYPES = {"商铺用电", "充电桩", "快递柜", "业主特殊用电", "广告位用电", "其他"}

    @staticmethod
    def _text(value):
        if value is None:
            return ""
        try:
            if pd.isna(value):
                return ""
        except (TypeError, ValueError):
            pass
        text = str(value).strip()
        return "" if text.lower() in {"nan", "none", "null"} else text

    @classmethod
    def _number(cls, value, field_name, errors, default=None):
        if cls._text(value) == "":
            return default
        try:
            number = float(value)
            if not math.isfinite(number):
                raise ValueError
            return number
        except (TypeError, ValueError, OverflowError):
            errors.append(f"{field_name}不是有效数字")
            return default

    @classmethod
    def _date_text(cls, value, field_name, errors, month=False):
        if cls._text(value) == "":
            return None
        try:
            parsed = ExcelImportService.normalize_month(value) if month else pd.to_datetime(value)
            if pd.isna(parsed):
                raise ValueError
            return parsed.strftime("%Y-%m-%d")
        except (TypeError, ValueError, OverflowError):
            errors.append(f"{field_name}不是有效日期")
            return None

    @classmethod
    def _mapping_ready(cls, mapping, requested_community):
        has_amount = bool(mapping.get("receivable_amount") or mapping.get("received_amount"))
        return bool(mapping.get("record_month")) and has_amount and (
            bool(mapping.get("community_name")) or bool(cls._text(requested_community))
        )

    @staticmethod
    def _business_key(record):
        return (
            record.get("community_name"),
            record.get("record_date"),
            record.get("recovery_type"),
            record.get("customer_name"),
            record.get("meter_no"),
        )

    @classmethod
    def _normalize(cls, dataframe, selected_sheet, mapping, requested_community):
        communities = {community.name: community for community in Community.query.all()}
        meters = {str(meter.meter_no): meter for meter in Meter.query.all()}
        records = []

        def source_value(row, field_name, default=None):
            source_column = mapping.get(field_name)
            return row.get(source_column, default) if source_column else default

        for fallback_index, (_, row) in enumerate(dataframe.iterrows(), start=2):
            errors = []
            warnings = []
            community_name = cls._text(source_value(row, "community_name")) or cls._text(requested_community)
            record_date = cls._date_text(
                source_value(row, "record_month"), "费用所属月份", errors, month=True
            )
            recovery_type = cls._text(source_value(row, "recovery_type", "其他")) or "其他"
            original_type = recovery_type
            if recovery_type not in cls.VALID_TYPES:
                recovery_type = "其他"
                warnings.append(f"原类型“{original_type}”已归入其他")
            customer_name = cls._text(source_value(row, "customer_name"))
            meter_no = ExcelImportService.normalize_meter_no(source_value(row, "meter_no"))
            receivable = cls._number(
                source_value(row, "receivable_amount"), "应收金额", errors
            )
            received = cls._number(
                source_value(row, "received_amount"), "实收金额", errors
            )
            if receivable is None and received is not None:
                receivable = received
                warnings.append("未提供应收金额，暂按实收金额回填")
            if received is None:
                received = 0.0
            consumption = cls._number(
                source_value(row, "consumption"), "用电量", errors, default=0.0
            )
            unit_price = cls._number(
                source_value(row, "unit_price"), "单价", errors, default=0.0
            )
            received_date = cls._date_text(
                source_value(row, "received_date"), "回款日期", errors
            )
            external_reference = cls._text(source_value(row, "external_reference"))
            description = cls._text(source_value(row, "description"))

            if not community_name:
                errors.append("小区名称为空")
            elif community_name not in communities:
                errors.append(f"小区“{community_name}”不存在，请先建立小区台账")
            if not record_date:
                errors.append("费用所属月份为空或无法解析")
            if receivable is None:
                errors.append("应收金额和实收金额至少填写一项")
            elif receivable < 0:
                errors.append("应收金额不能为负数")
            if received < 0:
                errors.append("实收金额不能为负数")
            if consumption is not None and consumption < 0:
                errors.append("用电量不能为负数")
            if unit_price is not None and unit_price < 0:
                errors.append("单价不能为负数")
            if received > 0 and not received_date:
                warnings.append("已有实收金额但未填写回款日期")
            if receivable is not None and received > receivable:
                warnings.append("实收金额大于应收金额，需核实预收或跨期回款")
            if consumption and unit_price and receivable is not None:
                calculated = consumption * unit_price
                if abs(calculated - receivable) > max(1.0, abs(receivable) * 0.02):
                    warnings.append("用电量×单价与应收金额相差超过2%")

            meter = meters.get(meter_no) if meter_no else None
            if meter_no and not meter:
                errors.append(f"关联电表“{meter_no}”不存在")
            elif meter and community_name and meter.community.name != community_name:
                errors.append(f"关联电表属于“{meter.community.name}”，与本行小区不一致")

            if receivable is not None:
                if receivable == 0 and received == 0:
                    status = "无需收款"
                elif received <= 0:
                    status = "未收"
                elif received < receivable:
                    status = "部分回款"
                else:
                    status = "已收"
            else:
                status = "待核实"

            records.append({
                "row_num": fallback_index,
                "source_sheet": str(selected_sheet),
                "community_name": community_name,
                "record_date": record_date,
                "recovery_type": recovery_type,
                "original_type": original_type,
                "customer_name": customer_name,
                "meter_no": meter_no,
                "meter_id": meter.id if meter else None,
                "receivable_amount": receivable,
                "received_amount": received,
                "outstanding_amount": max((receivable or 0) - (received or 0), 0),
                "recovery_status": status,
                "received_date": received_date,
                "consumption": consumption,
                "unit_price": unit_price,
                "external_reference": external_reference,
                "description": description,
                "valid": not errors,
                "errors": errors,
                "warnings": warnings,
                "raw": row.to_dict(),
            })

        key_counts = Counter(cls._business_key(record) for record in records)
        reference_counts = Counter(
            record["external_reference"] for record in records if record["external_reference"]
        )
        for record in records:
            if key_counts[cls._business_key(record)] > 1:
                record["errors"].append("文件内同一计费对象同月出现多行，请合并或补充唯一单据号")
            if record["external_reference"] and reference_counts[record["external_reference"]] > 1:
                record["errors"].append("文件内单据号重复")
            record["valid"] = not record["errors"]

        return records

    @classmethod
    def preview(
        cls,
        file_storage,
        requested_community,
        upload_folder,
        mapping=None,
        sheet_name=None,
    ):
        batch = None
        staged_path = None
        try:
            batch, staged_path = ImportBatchService.stage_upload(
                file_storage,
                upload_folder,
                import_type="recovery",
                community_name=requested_community,
            )
            db.session.commit()

            inspection = TabularDataService.inspect(
                staged_path, cls.FIELD_ALIASES, sheet_name=sheet_name
            )
            effective_mapping = mapping or inspection["suggested_mapping"]
            if not cls._mapping_ready(effective_mapping, requested_community):
                batch.status = "mapping_required"
                batch.mapping_json = ImportBatchService.dumps({
                    "suggested_mapping": inspection["suggested_mapping"],
                    "selected_sheet": inspection["selected_sheet"],
                })
                batch.error_message = "需要确认字段映射后重新预览"
                db.session.commit()
                return {
                    "success": False,
                    "message": batch.error_message,
                    "mapping_required": True,
                    "batch_id": batch.id,
                    "data": ImportBatchService.json_safe(inspection),
                }, 422

            dataframe, selected_sheet, _ = TabularDataService.read_table(
                staged_path, sheet_name=sheet_name or inspection["selected_sheet"]
            )
            missing_columns = [
                source for source in effective_mapping.values()
                if source and source not in dataframe.columns
            ]
            if missing_columns:
                raise ValueError(f"映射列不存在: {', '.join(map(str, missing_columns))}")
            records = cls._normalize(
                dataframe, selected_sheet, effective_mapping, requested_community
            )
            ImportBatchService.persist_preview(
                batch,
                records,
                mapping={
                    "mode": "explicit" if mapping else "auto",
                    "source_sheet": selected_sheet,
                    "columns": inspection["columns"],
                    "fields": effective_mapping,
                },
            )
            db.session.commit()
            return {
                "success": True,
                "data": {
                    "batch_id": batch.id,
                    "file_sha256": batch.file_sha256,
                    "total": batch.total_rows,
                    "valid": batch.valid_rows,
                    "invalid": batch.invalid_rows,
                    "communities": {community.name: community.id for community in Community.query.all()},
                    "records": [
                        {key: value for key, value in record.items() if key != "raw"}
                        for record in records
                    ],
                    "sheet_used": selected_sheet,
                    "column_mapping": effective_mapping,
                },
            }, 200
        except ValueError as error:
            db.session.rollback()
            return {"success": False, "message": str(error)}, 400
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Recovery import preview failed")
            return {"success": False, "message": "回款文件处理失败，请检查格式"}, 500
        finally:
            if staged_path:
                try:
                    ImportBatchService.discard_staged_file(staged_path, upload_folder)
                except Exception:
                    current_app.logger.exception("Failed to remove staged recovery file")

    @classmethod
    def confirm(cls, batch_id):
        batch, error = ImportBatchService.get_confirmable_batch(
            batch_id, import_type="recovery"
        )
        if error:
            status_code = 404 if error == "导入批次不存在" else (409 if "状态" in error or "过期" in error else 400)
            return {"success": False, "message": error}, status_code
        rows = ImportBatchService.valid_rows(batch)
        if not rows:
            return {"success": False, "message": "该批次没有可导入的有效行"}, 400

        existing_keys = {
            (
                item.community.name,
                f"{item.record_date.year:04d}-{item.record_date.month:02d}-01",
                item.income_type,
                item.customer_name or "",
                item.meter.meter_no if item.meter else "",
            )
            for item in IncomeRecord.query.all()
        }
        conflicts = [
            row for row in rows
            if cls._business_key(row.normalized()) in existing_keys
        ]
        if conflicts:
            for row in conflicts:
                row.status = "conflict"
                row.errors_json = ImportBatchService.dumps({
                    "errors": ["该计费对象该月份已有回款事实，请走更正流程"],
                    "warnings": [],
                })
            batch.status = "conflict"
            batch.conflict_rows = len(conflicts)
            batch.error_message = "确认时发现重复回款事实，整批未导入"
            db.session.commit()
            return {
                "success": False,
                "message": batch.error_message,
                "conflict_rows": len(conflicts),
            }, 409

        try:
            for row in rows:
                normalized = row.normalized()
                record_month = datetime.strptime(normalized["record_date"], "%Y-%m-%d").date()
                received_date = (
                    datetime.strptime(normalized["received_date"], "%Y-%m-%d").date()
                    if normalized.get("received_date") else None
                )
                income = IncomeRecord(
                    community_id=Community.query.filter_by(
                        name=normalized["community_name"]
                    ).one().id,
                    record_date=record_month,
                    income_type=normalized["recovery_type"],
                    amount=float(normalized.get("received_amount") or 0),
                    receivable_amount=float(normalized.get("receivable_amount") or 0),
                    received_amount=float(normalized.get("received_amount") or 0),
                    recovery_status=normalized["recovery_status"],
                    received_date=received_date,
                    meter_id=normalized.get("meter_id"),
                    consumption=float(normalized.get("consumption") or 0),
                    unit_price=float(normalized.get("unit_price") or 0),
                    customer_name=normalized.get("customer_name", ""),
                    external_reference=normalized.get("external_reference") or None,
                    source_batch_id=batch.id,
                    source_row_id=row.id,
                    source_sheet=row.sheet_name,
                    source_row_number=row.row_number,
                    description=normalized.get("description") or "从代收代付表导入",
                )
                db.session.add(income)
                db.session.flush()
                row.status = "imported"
                row.target_type = "income_record"
                row.target_id = income.id

            batch.status = "confirmed"
            batch.imported_rows = len(rows)
            batch.confirmed_at = datetime.now()
            batch.error_message = None
            db.session.commit()
            return {
                "success": True,
                "batch_id": batch.id,
                "message": f"已导入 {len(rows)} 条代收代付记录",
                "results": {
                    "success": len(rows),
                    "failed": 0,
                    "skipped": 0,
                    "errors": [],
                },
            }, 200
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Recovery import confirmation failed")
            return {"success": False, "message": "确认导入失败，数据库未写入"}, 500

    @staticmethod
    def export_template_to_bytes():
        dataframe = pd.DataFrame({
            "小区名称": ["示例小区", "示例小区"],
            "费用所属月份": ["2024-01-01", "2024-01-01"],
            "代收类型": ["商铺用电", "充电桩"],
            "客户名称": ["1号商铺", "充电运营方"],
            "电表编号": ["SHOP-001", "CHARGE-001"],
            "应收金额": [600.00, 1200.00],
            "实收金额": [600.00, 900.00],
            "回款日期": ["2024-02-05", "2024-02-10"],
            "用电量(kWh)": [1000.00, 2000.00],
            "单价(元/kWh)": [0.60, 0.60],
            "单据号": ["REC-202401-001", "REC-202401-002"],
            "备注": ["已结清", "部分回款"],
        })
        instructions = pd.DataFrame({
            "字段": ["费用所属月份", "应收金额", "实收金额", "回款日期", "电表编号"],
            "口径": [
                "统一按自然月保存为当月1日",
                "向商户/运营方本期应收的电费",
                "本期实际已收到的金额；净负担只扣实收",
                "有实收时建议填写",
                "选填；填写后必须已存在且属于同一小区",
            ],
        })
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            dataframe.to_excel(writer, index=False, sheet_name="回款数据")
            instructions.to_excel(writer, index=False, sheet_name="填写说明")
        output.seek(0)
        return output.getvalue()

    @staticmethod
    def batch_status(batch_id):
        batch = db.session.get(ImportBatch, batch_id)
        if not batch or batch.import_type != "recovery":
            return {"success": False, "message": "导入批次不存在"}, 404
        data = batch.to_dict(include_rows=False)
        data["rows"] = [
            {
                "row_number": row.row_number,
                "sheet_name": row.sheet_name,
                "status": row.status,
                "errors": row.to_dict()["errors"],
                "target_type": row.target_type,
                "target_id": row.target_id,
            }
            for row in batch.rows.order_by("sheet_name", "row_number").all()
        ]
        return {"success": True, "data": data}, 200
