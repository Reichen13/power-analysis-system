"""Secure two-step workflow for monthly electricity spreadsheet imports."""

import math
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime

import pandas as pd
from flask import current_app

from app import db
from app.models import Community, ImportBatch, Meter, PowerRecord
from app.services.import_batch_service import ImportBatchService
from app.services.import_service import ExcelImportService


class PowerImportWorkflow:
    """Turn an uploaded workbook into reviewed rows, then import by batch id."""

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

    @staticmethod
    def _number(value, field_name, errors, default=None):
        if value is None or PowerImportWorkflow._text(value) == "":
            return default
        try:
            number = float(value)
            if not math.isfinite(number):
                raise ValueError
            return number
        except (TypeError, ValueError, OverflowError):
            errors.append(f"{field_name}不是有效数字")
            return default

    @staticmethod
    def _date_text(value, field_name, errors):
        if value is None or PowerImportWorkflow._text(value) == "":
            return None
        try:
            parsed = pd.to_datetime(value)
            if pd.isna(parsed):
                raise ValueError
            return parsed.strftime("%Y-%m-%d")
        except (TypeError, ValueError, OverflowError):
            errors.append(f"{field_name}不是有效日期")
            return None

    @staticmethod
    def _existing_fact_keys():
        keys = set()
        facts = (
            db.session.query(Meter.meter_no, PowerRecord.record_date)
            .join(PowerRecord, PowerRecord.meter_id == Meter.id)
            .all()
        )
        for meter_no, record_date in facts:
            if record_date:
                keys.add((str(meter_no), f"{record_date.year:04d}-{record_date.month:02d}-01"))
        return keys

    @staticmethod
    def _mapping_ready(mapping, community_name):
        required = {"meter_no", "record_month", "consumption", "amount"}
        return required.issubset(mapping) and (
            "community_name" in mapping or bool(str(community_name or "").strip())
        )

    @classmethod
    def _normalize_records(cls, dataframe, preview, requested_community):
        records = []
        existing_communities = {community.name: community.id for community in Community.query.all()}
        existing_meters = {str(meter.meter_no): meter for meter in Meter.query.all()}
        existing_facts = cls._existing_fact_keys()

        for fallback_index, (_, row) in enumerate(dataframe.iterrows(), start=2):
            errors = []
            warnings = []
            row_number = ExcelImportService.safe_row_number(row.get("源行号"), fallback_index)
            source_sheet = cls._text(row.get("源Sheet")) or cls._text(preview.get("source_sheet"))
            meter_no = ExcelImportService.normalize_meter_no(
                row.get("电表编号", row.get("用户编号", ""))
            )
            community_name = cls._text(row.get("小区名称")) or cls._text(requested_community)
            if community_name == "未指定小区":
                community_name = ""
            location = cls._text(row.get("电表位置", row.get("用电地址", "")))

            normalized_month = ExcelImportService.normalize_month(
                row.get("记录日期", row.get("费用所属月份"))
            )
            record_date = None if pd.isna(normalized_month) else normalized_month.strftime("%Y-%m-%d")

            consumption = cls._number(
                row.get("用电量", row.get("电量")), "用电量", errors
            )
            amount = cls._number(
                row.get("电费金额", row.get("应收金额")), "电费金额", errors
            )
            previous_reading = cls._number(row.get("上月示数"), "上月示数", errors)
            current_reading = cls._number(row.get("本月示数"), "本月示数", errors)
            multiplier = cls._number(row.get("倍率"), "倍率", errors, default=1.0)
            peak_consumption = cls._number(row.get("峰期用电量"), "峰期用电量", errors, default=0.0)
            valley_consumption = cls._number(row.get("谷期用电量"), "谷期用电量", errors, default=0.0)
            billing_start = cls._date_text(row.get("计费开始日期"), "计费开始日期", errors)
            billing_end = cls._date_text(row.get("计费结束日期"), "计费结束日期", errors)

            if not meter_no:
                errors.append("电表编号为空")
            if not community_name:
                errors.append("小区名称为空；供电公司文件请在上传时填写小区名称")
            if not record_date:
                errors.append("费用所属月份无法解析")
            if consumption is None:
                errors.append("用电量为空")
            elif consumption < 0:
                errors.append("用电量不能为负数")
            elif consumption == 0:
                warnings.append("用电量为0，需核实停用、停抄、断数或设备实际未运行")
            if amount is None:
                errors.append("电费金额为空")
            elif amount < 0:
                errors.append("电费金额不能为负数")
            if multiplier is None or multiplier <= 0:
                errors.append("倍率必须大于0")
            if peak_consumption is not None and peak_consumption < 0:
                errors.append("峰期用电量不能为负数")
            if valley_consumption is not None and valley_consumption < 0:
                errors.append("谷期用电量不能为负数")
            if billing_start and billing_end and billing_start > billing_end:
                errors.append("计费开始日期不能晚于结束日期")

            if previous_reading is not None and current_reading is not None and multiplier:
                calculated = (current_reading - previous_reading) * multiplier
                if calculated < 0:
                    warnings.append("本月示数小于上月示数，需核实换表、翻转或抄表错误")
                elif consumption is not None:
                    tolerance = max(1.0, abs(consumption) * 0.02)
                    if abs(calculated - consumption) > tolerance:
                        warnings.append(
                            f"读数差×倍率为{calculated:.2f}kWh，与账单电量相差超过2%"
                        )

            time_of_use_total = (peak_consumption or 0.0) + (valley_consumption or 0.0)
            if consumption is not None and time_of_use_total > consumption + max(1.0, consumption * 0.02):
                warnings.append("峰谷电量之和大于总电量，需核实分时口径")

            existing_meter = existing_meters.get(meter_no)
            if existing_meter and community_name and existing_meter.community.name != community_name:
                errors.append(
                    f"电表已属于“{existing_meter.community.name}”，不能导入到“{community_name}”"
                )
            if meter_no and record_date and (meter_no, record_date) in existing_facts:
                errors.append("该电表该月份已有记录；请走更正流程，不能静默覆盖")

            raw = row.get("源原始数据")
            if not isinstance(raw, dict):
                raw = row.to_dict()
            records.append({
                "row_num": row_number,
                "source_sheet": source_sheet,
                "meter_no": meter_no,
                "community_name": community_name,
                "location": location,
                "record_date": record_date,
                "billing_start": billing_start,
                "billing_end": billing_end,
                "previous_reading": previous_reading,
                "current_reading": current_reading,
                "multiplier": multiplier,
                "consumption": consumption,
                "peak_consumption": peak_consumption,
                "valley_consumption": valley_consumption,
                "amount": amount,
                "valid": not errors,
                "errors": errors,
                "warnings": warnings,
                "raw": raw,
            })

        duplicate_counts = Counter(
            (record["meter_no"], record["record_date"])
            for record in records
            if record["meter_no"] and record["record_date"]
        )
        meter_communities = defaultdict(set)
        for record in records:
            if record["meter_no"] and record["community_name"]:
                meter_communities[record["meter_no"]].add(record["community_name"])

        for record in records:
            key = (record["meter_no"], record["record_date"])
            if key[0] and key[1] and duplicate_counts[key] > 1:
                record["errors"].append("文件内同一电表同一月份出现多行，不能自动合并")
            if record["meter_no"] and len(meter_communities[record["meter_no"]]) > 1:
                record["errors"].append("文件内同一电表编号对应多个小区")
            record["valid"] = not record["errors"]
            record["quality_status"] = "manual_review" if record["warnings"] else "valid"
            record["quality_notes"] = "；".join(record["warnings"])

        new_communities = sorted({
            record["community_name"]
            for record in records
            if record["valid"] and record["community_name"] not in existing_communities
        })
        new_meter_map = {}
        for record in records:
            if not record["valid"] or record["meter_no"] in existing_meters:
                continue
            new_meter_map.setdefault(record["meter_no"], {
                "meter_no": record["meter_no"],
                "community": record["community_name"],
                "location": record["location"],
                "type": ExcelImportService._infer_meter_type(record["location"]),
            })

        return records, new_communities, list(new_meter_map.values())

    @classmethod
    def preview(
        cls,
        file_storage,
        community_name,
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
                import_type="power",
                community_name=community_name,
            )
            db.session.commit()

            effective_mapping = mapping or None
            inspection = None
            if effective_mapping:
                parse_result = ExcelImportService.parse_custom_table(
                    staged_path,
                    effective_mapping,
                    community_name=community_name,
                    sheet_name=sheet_name,
                )
            elif Path(staged_path).suffix.lower() == ".csv":
                inspection = ExcelImportService.inspect_custom_table(staged_path)
                effective_mapping = inspection["suggested_mapping"]
                if cls._mapping_ready(effective_mapping, community_name):
                    parse_result = ExcelImportService.parse_custom_table(
                        staged_path,
                        effective_mapping,
                        community_name=community_name,
                    )
                else:
                    parse_result = {"success": False, "mapping_required": True}
            else:
                parse_result = ExcelImportService.parse_excel(
                    staged_path, sheet_name="auto", community_name=community_name
                )
                if not parse_result.get("success"):
                    inspection = ExcelImportService.inspect_custom_table(
                        staged_path, sheet_name=sheet_name
                    )
                    effective_mapping = inspection["suggested_mapping"]
                    if cls._mapping_ready(effective_mapping, community_name):
                        parse_result = ExcelImportService.parse_custom_table(
                            staged_path,
                            effective_mapping,
                            community_name=community_name,
                            sheet_name=sheet_name,
                        )

            if not parse_result.get("success"):
                if parse_result.get("mapping_required") or inspection:
                    inspection = inspection or ExcelImportService.inspect_custom_table(
                        staged_path, sheet_name=sheet_name
                    )
                    batch.status = "mapping_required"
                    batch.mapping_json = ImportBatchService.dumps({
                        "suggested_mapping": inspection.get("suggested_mapping", {}),
                        "selected_sheet": inspection.get("selected_sheet"),
                    })
                    batch.error_message = "需要确认字段映射后重新预览"
                    db.session.commit()
                    safe_inspection = ImportBatchService.json_safe(inspection)
                    return {
                        "success": False,
                        "message": batch.error_message,
                        "mapping_required": True,
                        "batch_id": batch.id,
                        "data": safe_inspection,
                    }, 422
                batch.status = "failed"
                batch.error_message = parse_result.get("message", "文件解析失败")[:1000]
                db.session.commit()
                return {
                    "success": False,
                    "message": batch.error_message,
                    "batch_id": batch.id,
                }, 400

            dataframe = parse_result["data"]
            preview = parse_result.get("preview", {})
            records, new_communities, new_meters = cls._normalize_records(
                dataframe, preview, community_name
            )
            ImportBatchService.persist_preview(
                batch,
                records,
                mapping={
                    "mode": "explicit" if mapping else "auto",
                    "source_sheet": preview.get("source_sheet"),
                    "columns": preview.get("columns", []),
                    "fields": effective_mapping or preview.get("mapping", {}),
                },
            )
            db.session.commit()

            public_records = [
                {key: value for key, value in record.items() if key != "raw"}
                for record in records
            ]
            response_data = {
                "batch_id": batch.id,
                "file_sha256": batch.file_sha256,
                "total": batch.total_rows,
                "valid": batch.valid_rows,
                "invalid": batch.invalid_rows,
                "new_communities": new_communities,
                "new_meters": new_meters,
                "records": public_records,
                "merge_info": {
                    "merged_records": 0,
                    "original_total": len(dataframe),
                    "after_merge_total": len(dataframe),
                    "policy": "同表同月重复行需人工确认，不自动合并",
                },
            }
            if preview.get("is_multi_sheet"):
                response_data["multi_sheet_info"] = {
                    "is_multi_sheet": True,
                    "sheet_count": preview.get("sheet_count", 0),
                    "total_sheets": preview.get("total_sheets", 0),
                    "error_sheets": preview.get("error_sheets", []),
                    "community_name": preview.get("community_name", ""),
                }
            return {"success": True, "data": response_data}, 200
        except ValueError as error:
            db.session.rollback()
            return {"success": False, "message": str(error)}, 400
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Power import preview failed")
            if batch:
                persisted_batch = db.session.get(ImportBatch, batch.id)
                if persisted_batch:
                    persisted_batch.status = "failed"
                    persisted_batch.error_message = "服务器处理失败，请检查模板后重试"
                    db.session.commit()
            return {"success": False, "message": "文件处理失败，请检查模板和数据格式"}, 500
        finally:
            if staged_path:
                try:
                    ImportBatchService.discard_staged_file(staged_path, upload_folder)
                except Exception:
                    current_app.logger.exception("Failed to remove staged import file")

    @classmethod
    def confirm(cls, batch_id):
        batch, error = ImportBatchService.get_confirmable_batch(batch_id, import_type="power")
        if error:
            if error == "导入批次不存在":
                status_code = 404
            elif "状态" in error or "过期" in error:
                status_code = 409
            else:
                status_code = 400
            return {"success": False, "message": error}, status_code

        rows = ImportBatchService.valid_rows(batch)
        if not rows:
            return {"success": False, "message": "该批次没有可导入的有效行"}, 400

        existing_facts = cls._existing_fact_keys()
        conflicts = []
        for import_row in rows:
            normalized = import_row.normalized()
            key = (normalized.get("meter_no"), normalized.get("record_date"))
            if key in existing_facts:
                import_row.status = "conflict"
                import_row.errors_json = ImportBatchService.dumps({
                    "errors": ["确认时发现该电表该月份已有记录，请重新预览或走更正流程"],
                    "warnings": normalized.get("warnings", []),
                })
                conflicts.append(import_row)
        if conflicts:
            batch.status = "conflict"
            batch.conflict_rows = len(conflicts)
            batch.error_message = "确认时数据已发生变化，整批未导入"
            db.session.commit()
            return {
                "success": False,
                "message": batch.error_message,
                "batch_id": batch.id,
                "conflict_rows": len(conflicts),
            }, 409

        dataframe = pd.DataFrame([
            {
                "电表编号": normalized.get("meter_no"),
                "小区名称": normalized.get("community_name"),
                "电表位置": normalized.get("location"),
                "上月示数": normalized.get("previous_reading"),
                "本月示数": normalized.get("current_reading"),
                "倍率": normalized.get("multiplier"),
                "计费开始日期": normalized.get("billing_start"),
                "计费结束日期": normalized.get("billing_end"),
                "用电量": normalized.get("consumption"),
                "峰期用电量": normalized.get("peak_consumption"),
                "谷期用电量": normalized.get("valley_consumption"),
                "记录日期": normalized.get("record_date"),
                "电费金额": normalized.get("amount"),
                "源Sheet": import_row.sheet_name,
                "源行号": import_row.row_number,
                "源审计行ID": import_row.id,
                "质量状态": normalized.get("quality_status", "valid"),
                "质量说明": normalized.get("quality_notes", ""),
            }
            for import_row in rows
            for normalized in [import_row.normalized()]
        ])

        try:
            import_result = ExcelImportService.import_power_records(
                dataframe,
                validate_only=False,
                auto_create_meters=True,
                batch_id=batch.id,
                merge_primary_backup=False,
                commit=False,
            )
            results = import_result.get("results", {}) if import_result.get("success") else {}
            expected = len(rows)
            if (
                not import_result.get("success")
                or results.get("failed", 0)
                or results.get("conflicts", 0)
                or results.get("success", 0) != expected
            ):
                db.session.rollback()
                persisted_batch = db.session.get(ImportBatch, batch.id)
                persisted_batch.status = "preview_ready"
                persisted_batch.error_message = "确认导入未通过，数据库已整批回滚"
                db.session.commit()
                return {
                    "success": False,
                    "message": persisted_batch.error_message,
                    "results": results,
                }, 409

            targets = {
                (str(item.get("source_sheet") or ""), int(item["row_number"])): item.get("target_id")
                for item in results.get("row_results", [])
                if item.get("status") == "imported"
            }
            for import_row in rows:
                import_row.status = "imported"
                import_row.target_type = "power_record"
                import_row.target_id = targets.get((import_row.sheet_name, import_row.row_number))

            batch.status = "confirmed"
            batch.imported_rows = results.get("success", 0)
            batch.conflict_rows = 0
            batch.confirmed_at = datetime.now()
            batch.error_message = None
            db.session.commit()
            return {
                "success": True,
                "batch_id": batch.id,
                "message": f"已导入 {batch.imported_rows} 条月度用电记录",
                "results": results,
            }, 200
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Power import confirmation failed")
            return {"success": False, "message": "确认导入失败，数据库未写入"}, 500

    @staticmethod
    def batch_status(batch_id):
        batch = db.session.get(ImportBatch, batch_id)
        if not batch or batch.import_type != "power":
            return {"success": False, "message": "导入批次不存在"}, 404
        row_summaries = [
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
        data = batch.to_dict(include_rows=False)
        data["rows"] = row_summaries
        return {"success": True, "data": data}, 200
