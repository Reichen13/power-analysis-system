"""Audited spreadsheet import for the normalized customer recovery ledger.

One source row can carry one internal-meter reading and one payment. Rows are
grouped by community, customer and billing month so the same receivable may be
paired with multiple readings and multiple payments without flattening them
into a single legacy income row.
"""

import io
import math
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import pandas as pd
from flask import current_app
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import (
    Community,
    CustomerMeter,
    CustomerMeterReading,
    CustomerReceivable,
    ImportBatch,
    Meter,
    ReceivablePayment,
    RecoveryCustomer,
)
from app.services.access_control_service import AccessControlService
from app.services.import_batch_service import ImportBatchService
from app.services.import_service import ExcelImportService
from app.services.tabular_data_service import TabularDataService


class RecoveryLedgerImportWorkflow:
    IMPORT_TYPE = "recovery_ledger"
    FIELD_ALIASES = {
        "community_name": ["小区名称", "项目名称", "小区", "项目"],
        "settlement_meter_no": ["供电结算表编号", "结算总表编号", "总表编号", "供电表号"],
        "customer_code": ["用户编码", "客户编码", "商户编码", "计费对象编码"],
        "customer_name": ["用户名称", "客户名称", "商户名称", "计费对象"],
        "customer_type": ["用户类型", "客户类型", "代收类型", "业务类型"],
        "internal_meter_no": ["内部电表编号", "用户分表编号", "分表编号", "内部表号"],
        "internal_meter_location": ["内部表位置", "分表位置", "安装位置"],
        "record_month": ["费用所属月份", "应收年月", "账期", "月份"],
        "reading_date": ["抄表日期", "本期抄表日"],
        "previous_reading": ["上期示数", "期初示数", "上月示数"],
        "current_reading": ["本期示数", "期末示数", "本月示数"],
        "multiplier": ["倍率", "电表倍率", "计量倍率"],
        "reading_consumption": ["内部分表电量(kWh)", "分表电量", "抄表电量"],
        "billing_consumption": ["本期计费电量(kWh)", "计费电量", "结算电量"],
        "unit_price": ["单价(元/kWh)", "计费单价", "电费单价", "单价"],
        "receivable_amount": ["应收金额", "本期应收", "应收电费"],
        "due_date": ["应收截止日", "到期日", "缴费期限"],
        "receivable_reference": ["应收单号", "账单号", "应收编号"],
        "payment_date": ["回款日期", "收款日期", "到账日期"],
        "payment_amount": ["本次回款金额", "回款金额", "实收金额", "到账金额"],
        "payment_reference": ["回款流水号", "收款单号", "流水号", "收据号"],
        "payment_method": ["回款方式", "收款方式", "支付方式"],
        "notes": ["备注", "说明"],
    }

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
    def _number(cls, value, label, errors, default=None, minimum=None):
        if cls._text(value) == "":
            return default
        try:
            number = float(value)
            if not math.isfinite(number):
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            errors.append(f"{label}不是有效数字")
            return default
        if minimum is not None and number < minimum:
            errors.append(f"{label}不能小于{minimum}")
        return number

    @classmethod
    def _money_cents(cls, value, label, errors, allow_none=True):
        if cls._text(value) == "":
            return None if allow_none else 0
        try:
            amount = Decimal(str(value)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if not amount.is_finite():
                raise InvalidOperation
            cents = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
        except (InvalidOperation, TypeError, ValueError):
            errors.append(f"{label}不是有效金额")
            return None
        if cents < 0:
            errors.append(f"{label}不能为负数")
        return cents

    @classmethod
    def _date_text(cls, value, label, errors, month=False):
        if cls._text(value) == "":
            return None
        try:
            parsed = (
                ExcelImportService.normalize_month(value)
                if month
                else pd.to_datetime(value)
            )
            if pd.isna(parsed):
                raise ValueError
            return parsed.strftime("%Y-%m-%d")
        except (TypeError, ValueError, OverflowError):
            errors.append(f"{label}不是有效日期")
            return None

    @classmethod
    def _mapping_ready(cls, mapping, requested_community):
        required = {
            "settlement_meter_no",
            "customer_code",
            "customer_name",
            "record_month",
        }
        has_community = bool(mapping.get("community_name")) or bool(
            cls._text(requested_community)
        )
        has_receivable = bool(
            mapping.get("receivable_amount") or mapping.get("unit_price")
        )
        return has_community and has_receivable and all(mapping.get(item) for item in required)

    @staticmethod
    def _append_unique(bucket, message):
        if message not in bucket:
            bucket.append(message)

    @staticmethod
    def _group_key(record):
        return (
            record.get("community_name"),
            record.get("customer_code"),
            record.get("record_month"),
        )

    @classmethod
    def _normalize(cls, dataframe, selected_sheet, mapping, requested_community):
        communities = {item.name: item for item in Community.query.all()}
        meters = {str(item.meter_no): item for item in Meter.query.all()}
        customers = {
            (item.community_id, item.customer_code): item
            for item in RecoveryCustomer.query.all()
        }
        internal_meters = {
            (item.customer.community_id, item.meter_no): item
            for item in CustomerMeter.query.join(RecoveryCustomer).all()
        }
        active_payment_references = {
            (item.receivable.customer.community_id, item.reference): item.id
            for item in ReceivablePayment.query.join(CustomerReceivable)
            .join(RecoveryCustomer)
            .filter(ReceivablePayment.reversed_at.is_(None))
            .all()
            if item.reference
        }
        records = []

        def source_value(row, field, default=None):
            column = mapping.get(field)
            return row.get(column, default) if column else default

        for row_number, (_, row) in enumerate(dataframe.iterrows(), start=2):
            errors = []
            warnings = []
            community_name = cls._text(source_value(row, "community_name")) or cls._text(
                requested_community
            )
            community = communities.get(community_name)
            settlement_meter_no = ExcelImportService.normalize_meter_no(
                source_value(row, "settlement_meter_no")
            )
            settlement_meter = meters.get(settlement_meter_no)
            customer_code = cls._text(source_value(row, "customer_code"))
            customer_name = cls._text(source_value(row, "customer_name"))
            customer_type = cls._text(source_value(row, "customer_type")) or "其他"
            internal_meter_no = ExcelImportService.normalize_meter_no(
                source_value(row, "internal_meter_no")
            )
            record_month = cls._date_text(
                source_value(row, "record_month"), "费用所属月份", errors, month=True
            )
            reading_date = cls._date_text(
                source_value(row, "reading_date"), "抄表日期", errors
            )
            previous_reading = cls._number(
                source_value(row, "previous_reading"), "上期示数", errors
            )
            current_reading = cls._number(
                source_value(row, "current_reading"), "本期示数", errors
            )
            multiplier = cls._number(
                source_value(row, "multiplier"), "倍率", errors, default=1.0, minimum=0.000001
            )
            supplied_reading_consumption = cls._number(
                source_value(row, "reading_consumption"),
                "内部分表电量",
                errors,
                minimum=0,
            )
            billing_consumption = cls._number(
                source_value(row, "billing_consumption"),
                "本期计费电量",
                errors,
                minimum=0,
            )
            unit_price = cls._number(
                source_value(row, "unit_price"), "计费单价", errors, minimum=0
            )
            receivable_cents = cls._money_cents(
                source_value(row, "receivable_amount"), "应收金额", errors
            )
            due_date = cls._date_text(source_value(row, "due_date"), "到期日", errors)
            payment_date = cls._date_text(
                source_value(row, "payment_date"), "回款日期", errors
            )
            payment_cents = cls._money_cents(
                source_value(row, "payment_amount"), "本次回款金额", errors
            )
            payment_reference = cls._text(source_value(row, "payment_reference"))

            if not community_name:
                errors.append("小区名称为空")
            elif not community:
                errors.append(f"小区“{community_name}”不存在，请先建立小区台账")
            if not settlement_meter_no:
                errors.append("供电结算表编号为空")
            elif not settlement_meter:
                errors.append(f"供电结算表“{settlement_meter_no}”不存在")
            elif community and settlement_meter.community_id != community.id:
                errors.append("供电结算表与本行小区不一致")
            elif (settlement_meter.meter_role or "standalone") == "submeter":
                warnings.append("供电结算表当前标记为下级表，小区总供电成本不会重复计入")
            if not customer_code or not customer_name:
                errors.append("用户编码和用户名称不能为空")
            if not record_month:
                errors.append("费用所属月份为空或无法解析")

            customer = customers.get((community.id, customer_code)) if community else None
            customer_action = "reuse" if customer else "create"
            if customer:
                if customer.customer_name != customer_name:
                    errors.append(
                        f"用户编码“{customer_code}”已对应“{customer.customer_name}”，名称不一致"
                    )
                if settlement_meter and customer.settlement_meter_id != settlement_meter.id:
                    errors.append("既有用户关联的供电结算表与本行不一致")
                if customer.customer_type != customer_type:
                    warnings.append(
                        f"既有用户类型为“{customer.customer_type}”，导入不会静默修改"
                    )

            internal_meter = (
                internal_meters.get((community.id, internal_meter_no))
                if community and internal_meter_no
                else None
            )
            internal_meter_action = "none"
            if internal_meter_no:
                internal_meter_action = "reuse" if internal_meter else "create"
                if internal_meter and customer and internal_meter.customer_id != customer.id:
                    errors.append("内部电表已属于同小区其他用户")
                elif internal_meter and not customer:
                    errors.append("内部电表已存在，但本行用户编码尚未建档且归属不一致")
                if internal_meter and abs(float(internal_meter.multiplier or 1) - multiplier) > 1e-9:
                    warnings.append("本月倍率与内部表台账倍率不同，将按本行倍率保存月度事实")

            reading_requested = any(
                value is not None
                for value in (previous_reading, current_reading, supplied_reading_consumption)
            ) or bool(reading_date)
            reading_consumption = supplied_reading_consumption
            reading_quality_status = "valid"
            reading_notes = []
            if reading_requested and not internal_meter_no:
                errors.append("填写抄表数据时必须填写内部电表编号")
            if previous_reading is not None or current_reading is not None:
                if previous_reading is None or current_reading is None:
                    if supplied_reading_consumption is None:
                        errors.append("起止示数不完整时必须填写内部分表电量")
                    reading_quality_status = "manual_review"
                    reading_notes.append("起止示数不完整，使用人工填报电量")
                elif current_reading < previous_reading:
                    errors.append("本期示数不能小于上期示数；换表需先分段处理")
                else:
                    calculated = (current_reading - previous_reading) * multiplier
                    if reading_consumption is None:
                        reading_consumption = calculated
                    elif abs(calculated - reading_consumption) > max(0.01, abs(calculated) * 0.005):
                        reading_quality_status = "manual_review"
                        reading_notes.append(
                            f"示数计算电量 {calculated:.2f} 与填报电量 {reading_consumption:.2f} 不一致"
                        )
            elif reading_requested and reading_consumption is None:
                errors.append("需填写完整示数或内部分表电量")
            if reading_requested and not reading_date:
                reading_quality_status = "manual_review"
                reading_notes.append("未填写抄表日期")

            if payment_cents is not None and payment_cents > 0:
                if not payment_date:
                    errors.append("填写回款金额时必须填写回款日期")
                if not payment_reference:
                    errors.append("填写回款金额时必须填写唯一流水号或内部收据号")
                elif community and (community.id, payment_reference) in active_payment_references:
                    errors.append("该小区已存在相同的有效回款流水/单据号")
            elif payment_date or payment_reference:
                errors.append("填写回款日期或流水号时必须同时填写本次回款金额")

            records.append({
                "row_num": row_number,
                "source_sheet": str(selected_sheet),
                "community_name": community_name,
                "community_id": community.id if community else None,
                "settlement_meter_no": settlement_meter_no,
                "settlement_meter_id": settlement_meter.id if settlement_meter else None,
                "customer_code": customer_code,
                "customer_name": customer_name,
                "customer_type": customer_type,
                "customer_action": customer_action,
                "internal_meter_no": internal_meter_no,
                "internal_meter_location": cls._text(
                    source_value(row, "internal_meter_location")
                ),
                "internal_meter_action": internal_meter_action,
                "record_month": record_month,
                "reading_requested": reading_requested,
                "reading_date": reading_date,
                "previous_reading": previous_reading,
                "current_reading": current_reading,
                "multiplier": multiplier,
                "reading_consumption": reading_consumption,
                "reading_quality_status": reading_quality_status,
                "reading_notes": "；".join(reading_notes) or None,
                "create_reading": reading_requested,
                "billing_consumption": billing_consumption,
                "unit_price": unit_price,
                "receivable_amount_cents": receivable_cents,
                "receivable_amount": receivable_cents / 100 if receivable_cents is not None else None,
                "due_date": due_date,
                "receivable_reference": cls._text(
                    source_value(row, "receivable_reference")
                ),
                "payment_date": payment_date,
                "payment_amount_cents": payment_cents,
                "payment_amount": payment_cents / 100 if payment_cents is not None else None,
                "payment_reference": payment_reference,
                "payment_method": cls._text(source_value(row, "payment_method")),
                "notes": cls._text(source_value(row, "notes")),
                "valid": not errors,
                "errors": errors,
                "warnings": warnings,
                "raw": row.to_dict(),
            })

        cls._validate_groups(records)
        return records

    @classmethod
    def _validate_groups(cls, records):
        groups = defaultdict(list)
        for record in records:
            groups[cls._group_key(record)].append(record)

        payment_references = defaultdict(list)
        for record in records:
            if record.get("payment_amount_cents") and record.get("payment_reference"):
                payment_references[
                    (record.get("community_name"), record["payment_reference"])
                ].append(record)
        for duplicate_rows in payment_references.values():
            if len(duplicate_rows) > 1:
                for record in duplicate_rows:
                    cls._append_unique(record["errors"], "文件内回款流水/单据号重复")

        for group_rows in groups.values():
            def distinct(field):
                return {row.get(field) for row in group_rows if row.get(field) not in (None, "")}

            for field, label in (
                ("settlement_meter_no", "供电结算表"),
                ("customer_name", "用户名称"),
                ("customer_type", "用户类型"),
                ("receivable_amount_cents", "应收金额"),
                ("unit_price", "计费单价"),
                ("billing_consumption", "本期计费电量"),
                ("due_date", "到期日"),
                ("receivable_reference", "应收单号"),
            ):
                if len(distinct(field)) > 1:
                    for row in group_rows:
                        cls._append_unique(
                            row["errors"], f"同一用户同一账期的{label}不一致"
                        )

            readings = {}
            for row in group_rows:
                if not row.get("reading_requested") or not row.get("internal_meter_no"):
                    row["create_reading"] = False
                    continue
                key = row["internal_meter_no"]
                signature = (
                    row.get("reading_date"),
                    row.get("previous_reading"),
                    row.get("current_reading"),
                    row.get("multiplier"),
                    row.get("reading_consumption"),
                )
                if key not in readings:
                    readings[key] = (signature, row)
                    row["create_reading"] = True
                elif readings[key][0] != signature:
                    for affected in (readings[key][1], row):
                        cls._append_unique(
                            affected["errors"], "同一内部表同一月份的抄表数据不一致"
                        )
                    row["create_reading"] = False
                else:
                    row["create_reading"] = False
                    cls._append_unique(row["warnings"], "重复抄表信息将只导入一次")

            explicit_billing = distinct("billing_consumption")
            if len(explicit_billing) == 1:
                group_consumption = next(iter(explicit_billing))
            else:
                reading_values = [
                    signature[0][4]
                    for signature in readings.values()
                    if signature[0][4] is not None
                ]
                group_consumption = sum(reading_values) if reading_values else None

            receivable_values = distinct("receivable_amount_cents")
            unit_prices = distinct("unit_price")
            receivable_cents = next(iter(receivable_values)) if len(receivable_values) == 1 else None
            unit_price = next(iter(unit_prices)) if len(unit_prices) == 1 else None
            if receivable_cents is None and len(receivable_values) <= 1:
                if unit_price is None or group_consumption is None:
                    for row in group_rows:
                        cls._append_unique(
                            row["errors"],
                            "需填写应收金额，或同时提供计费单价和可汇总的计费/分表电量",
                        )
                else:
                    receivable_cents = int(
                        (
                            Decimal(str(group_consumption))
                            * Decimal(str(unit_price))
                            * 100
                        ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                    )

            if (
                receivable_cents is not None
                and unit_price is not None
                and group_consumption is not None
            ):
                calculated_cents = int(
                    (
                        Decimal(str(group_consumption))
                        * Decimal(str(unit_price))
                        * 100
                    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                )
                if abs(calculated_cents - receivable_cents) > max(
                    100, int(abs(receivable_cents) * 0.02)
                ):
                    for row in group_rows:
                        cls._append_unique(
                            row["warnings"], "计费电量×单价与应收金额相差超过2%"
                        )

            payment_total_cents = sum(
                row.get("payment_amount_cents") or 0 for row in group_rows
            )
            if receivable_cents is not None and payment_total_cents > receivable_cents:
                for row in group_rows:
                    cls._append_unique(row["errors"], "该用户本账期累计回款超过应收金额")

            for row in group_rows:
                row["group_billing_consumption"] = group_consumption
                row["group_receivable_amount_cents"] = receivable_cents
                row["group_receivable_amount"] = (
                    receivable_cents / 100 if receivable_cents is not None else None
                )
                row["group_payment_total_cents"] = payment_total_cents
                row["group_payment_total"] = payment_total_cents / 100

                if row.get("valid") and row.get("customer_action") == "reuse":
                    customer = RecoveryCustomer.query.filter_by(
                        community_id=row.get("community_id"),
                        customer_code=row.get("customer_code"),
                    ).first()
                    if customer and CustomerReceivable.query.filter_by(
                        customer_id=customer.id,
                        record_month=datetime.strptime(
                            row["record_month"], "%Y-%m-%d"
                        ).date(),
                    ).first():
                        cls._append_unique(
                            row["errors"], "该用户本账期已有应收记录，请走更正流程"
                        )
                    if (
                        customer
                        and row.get("internal_meter_no")
                        and row.get("reading_requested")
                    ):
                        meter = CustomerMeter.query.filter_by(
                            customer_id=customer.id,
                            meter_no=row["internal_meter_no"],
                        ).first()
                        if meter and CustomerMeterReading.query.filter_by(
                            customer_meter_id=meter.id,
                            record_month=datetime.strptime(
                                row["record_month"], "%Y-%m-%d"
                            ).date(),
                        ).first():
                            cls._append_unique(
                                row["errors"], "该内部表本账期已有抄表记录，请走更正流程"
                            )
                row["valid"] = not row["errors"]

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
                import_type=cls.IMPORT_TYPE,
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
                batch.error_message = "需要确认字段映射后重新上传预览"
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
                source
                for source in effective_mapping.values()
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
            valid_groups = {
                cls._group_key(item) for item in records if item["valid"]
            }
            return {
                "success": True,
                "data": {
                    "batch_id": batch.id,
                    "file_sha256": batch.file_sha256,
                    "total": batch.total_rows,
                    "valid": batch.valid_rows,
                    "invalid": batch.invalid_rows,
                    "customer_month_groups": len(valid_groups),
                    "planned_new_customers": len({
                        (item["community_name"], item["customer_code"])
                        for item in records
                        if item["valid"] and item["customer_action"] == "create"
                    }),
                    "planned_new_internal_meters": len({
                        (item["community_name"], item["internal_meter_no"])
                        for item in records
                        if item["valid"] and item["internal_meter_action"] == "create"
                        and item["internal_meter_no"]
                    }),
                    "planned_readings": sum(
                        1 for item in records if item["valid"] and item["create_reading"]
                    ),
                    "planned_payments": sum(
                        1
                        for item in records
                        if item["valid"] and (item.get("payment_amount_cents") or 0) > 0
                    ),
                    "records": [
                        {key: value for key, value in item.items() if key != "raw"}
                        for item in records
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
            current_app.logger.exception("Normalized recovery preview failed")
            return {"success": False, "message": "用户抄表与回款文件处理失败，请检查格式"}, 500
        finally:
            if staged_path:
                try:
                    ImportBatchService.discard_staged_file(staged_path, upload_folder)
                except Exception:
                    current_app.logger.exception("Failed to remove normalized recovery upload")

    @classmethod
    def confirm(cls, batch_id):
        batch, error = ImportBatchService.get_confirmable_batch(
            batch_id, import_type=cls.IMPORT_TYPE
        )
        if error:
            status = 404 if error == "导入批次不存在" else (409 if "状态" in error or "过期" in error else 400)
            return {"success": False, "message": error}, status
        if batch.invalid_rows:
            return {
                "success": False,
                "message": "批次仍有无效行；规范化台账必须整批通过后才能确认",
                "invalid_rows": batch.invalid_rows,
            }, 409
        rows = ImportBatchService.valid_rows(batch)
        if not rows:
            return {"success": False, "message": "该批次没有可导入的有效行"}, 400

        normalized_rows = [(row, row.normalized()) for row in rows]
        groups = defaultdict(list)
        for row, normalized in normalized_rows:
            groups[cls._group_key(normalized)].append((row, normalized))
        actor = AccessControlService.actor_name()
        counters = {
            "customers_created": 0,
            "internal_meters_created": 0,
            "readings_created": 0,
            "receivables_created": 0,
            "payments_created": 0,
        }
        try:
            for group_items in groups.values():
                first_row, first = group_items[0]
                community = Community.query.filter_by(name=first["community_name"]).one_or_none()
                if not community:
                    raise ValueError("确认时小区已不存在")
                settlement_meter = Meter.query.filter_by(
                    meter_no=first["settlement_meter_no"]
                ).one_or_none()
                if not settlement_meter or settlement_meter.community_id != community.id:
                    raise ValueError("确认时供电结算表不存在或归属已变化")

                customer = RecoveryCustomer.query.filter_by(
                    community_id=community.id,
                    customer_code=first["customer_code"],
                ).one_or_none()
                if customer:
                    if (
                        customer.customer_name != first["customer_name"]
                        or customer.settlement_meter_id != settlement_meter.id
                    ):
                        raise ValueError("确认时用户名称或结算表归属发生冲突")
                else:
                    customer = RecoveryCustomer(
                        community_id=community.id,
                        settlement_meter_id=settlement_meter.id,
                        customer_code=first["customer_code"],
                        customer_name=first["customer_name"],
                        customer_type=first.get("customer_type") or "其他",
                        source_batch_id=batch.id,
                        source_row_id=first_row.id,
                    )
                    db.session.add(customer)
                    db.session.flush()
                    counters["customers_created"] += 1

                meter_by_no = {}
                for import_row, normalized in group_items:
                    meter_no = normalized.get("internal_meter_no")
                    if not meter_no or meter_no in meter_by_no:
                        continue
                    meter = CustomerMeter.query.join(RecoveryCustomer).filter(
                        RecoveryCustomer.community_id == community.id,
                        CustomerMeter.meter_no == meter_no,
                    ).one_or_none()
                    if meter and meter.customer_id != customer.id:
                        raise ValueError("确认时内部电表已归属其他用户")
                    if not meter:
                        meter = CustomerMeter(
                            customer_id=customer.id,
                            meter_no=meter_no,
                            location=normalized.get("internal_meter_location") or None,
                            multiplier=float(normalized.get("multiplier") or 1),
                            source_batch_id=batch.id,
                            source_row_id=import_row.id,
                        )
                        db.session.add(meter)
                        db.session.flush()
                        counters["internal_meters_created"] += 1
                    meter_by_no[meter_no] = meter

                month = datetime.strptime(first["record_month"], "%Y-%m-%d").date()
                seen_readings = set()
                for import_row, normalized in group_items:
                    meter_no = normalized.get("internal_meter_no")
                    if not normalized.get("create_reading") or not meter_no:
                        continue
                    if meter_no in seen_readings:
                        continue
                    meter = meter_by_no[meter_no]
                    if CustomerMeterReading.query.filter_by(
                        customer_meter_id=meter.id, record_month=month
                    ).first():
                        raise ValueError("确认时发现内部表本账期已有抄表记录")
                    reading = CustomerMeterReading(
                        customer_meter_id=meter.id,
                        record_month=month,
                        reading_date=(
                            datetime.strptime(normalized["reading_date"], "%Y-%m-%d").date()
                            if normalized.get("reading_date") else None
                        ),
                        previous_reading=normalized.get("previous_reading"),
                        current_reading=normalized.get("current_reading"),
                        multiplier=float(normalized.get("multiplier") or 1),
                        consumption=float(normalized.get("reading_consumption") or 0),
                        quality_status=normalized.get("reading_quality_status") or "valid",
                        notes=normalized.get("reading_notes") or normalized.get("notes") or None,
                        actor=actor,
                        source_batch_id=batch.id,
                        source_row_id=import_row.id,
                    )
                    db.session.add(reading)
                    seen_readings.add(meter_no)
                    counters["readings_created"] += 1

                if CustomerReceivable.query.filter_by(
                    customer_id=customer.id, record_month=month
                ).first():
                    raise ValueError("确认时发现用户本账期已有应收记录")
                amount_cents = int(first["group_receivable_amount_cents"])
                receivable = CustomerReceivable(
                    customer_id=customer.id,
                    record_month=month,
                    consumption=first.get("group_billing_consumption"),
                    unit_price=first.get("unit_price"),
                    amount=amount_cents / 100,
                    amount_cents=amount_cents,
                    due_date=(
                        datetime.strptime(first["due_date"], "%Y-%m-%d").date()
                        if first.get("due_date") else None
                    ),
                    reference=first.get("receivable_reference") or None,
                    notes=first.get("notes") or "从规范化用户抄表与回款表导入",
                    created_by=actor,
                    source_batch_id=batch.id,
                    source_row_id=first_row.id,
                )
                db.session.add(receivable)
                db.session.flush()
                counters["receivables_created"] += 1

                for import_row, normalized in group_items:
                    payment_cents = int(normalized.get("payment_amount_cents") or 0)
                    if payment_cents <= 0:
                        continue
                    reference = normalized.get("payment_reference")
                    duplicate = ReceivablePayment.query.join(CustomerReceivable).join(
                        RecoveryCustomer
                    ).filter(
                        RecoveryCustomer.community_id == community.id,
                        ReceivablePayment.reference == reference,
                        ReceivablePayment.reversed_at.is_(None),
                    ).first()
                    if duplicate:
                        raise ValueError("确认时发现重复的有效回款流水/单据号")
                    payment = ReceivablePayment(
                        receivable_id=receivable.id,
                        payment_date=datetime.strptime(
                            normalized["payment_date"], "%Y-%m-%d"
                        ).date(),
                        amount=payment_cents / 100,
                        amount_cents=payment_cents,
                        reference=reference,
                        payment_method=normalized.get("payment_method") or None,
                        notes=normalized.get("notes") or None,
                        recorded_by=actor,
                        source_batch_id=batch.id,
                        source_row_id=import_row.id,
                    )
                    db.session.add(payment)
                    counters["payments_created"] += 1
                    import_row.status = "imported"
                    import_row.target_type = "customer_receivable"
                    import_row.target_id = receivable.id

                for import_row, _ in group_items:
                    if import_row.status != "imported":
                        import_row.status = "imported"
                        import_row.target_type = "customer_receivable"
                        import_row.target_id = receivable.id

            batch.status = "confirmed"
            batch.imported_rows = len(rows)
            batch.confirmed_at = datetime.now()
            batch.error_message = None
            db.session.commit()
            return {
                "success": True,
                "batch_id": batch.id,
                "message": f"已确认 {len(groups)} 个用户账期、{counters['payments_created']} 笔回款",
                "results": {**counters, "source_rows": len(rows)},
            }, 200
        except (ValueError, IntegrityError) as error:
            db.session.rollback()
            conflict_batch = db.session.get(ImportBatch, batch_id)
            if conflict_batch:
                conflict_batch.status = "conflict"
                conflict_batch.conflict_rows = len(rows)
                conflict_batch.error_message = str(error)
                db.session.commit()
            return {
                "success": False,
                "message": f"确认时发现冲突，整批未导入：{error}",
            }, 409
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Normalized recovery confirmation failed")
            return {"success": False, "message": "确认导入失败，数据库未写入"}, 500

    @staticmethod
    def export_template_to_bytes():
        rows = pd.DataFrame({
            "小区名称": ["示例小区", "示例小区", "示例小区"],
            "供电结算表编号": ["SETTLEMENT-001", "SETTLEMENT-001", "SETTLEMENT-001"],
            "用户编码": ["C-001", "C-001", "C-002"],
            "用户名称": ["便利店", "便利店", "洗衣房"],
            "用户类型": ["商户", "商户", "商户"],
            "内部电表编号": ["INTERNAL-001", "", "INTERNAL-002"],
            "内部表位置": ["便利店配电箱", "", "洗衣房配电箱"],
            "费用所属月份": ["2026-08-01", "2026-08-01", "2026-08-01"],
            "抄表日期": ["2026-08-31", "", "2026-08-31"],
            "上期示数": [1000, "", 2000],
            "本期示数": [1600, "", 2700],
            "倍率": [1, "", 1],
            "内部分表电量(kWh)": [600, "", 700],
            "本期计费电量(kWh)": [600, 600, 700],
            "单价(元/kWh)": [0.7, 0.7, 0.7],
            "应收金额": [420, 420, 490],
            "应收截止日": ["2026-09-10", "2026-09-10", "2026-09-10"],
            "应收单号": ["AR-202608-C001", "AR-202608-C001", "AR-202608-C002"],
            "回款日期": ["2026-08-20", "2026-08-25", "2026-08-25"],
            "本次回款金额": [200, 100, 490],
            "回款流水号": ["PAY-001", "PAY-002", "PAY-003"],
            "回款方式": ["转账", "转账", "转账"],
            "备注": ["第一笔部分回款", "第二笔部分回款", "全额回款"],
        })
        instructions = pd.DataFrame({
            "主题": [
                "一行含义",
                "多笔回款",
                "多个内部表",
                "主数据",
                "回款流水号",
                "禁止覆盖",
            ],
            "说明": [
                "每行最多登记一块内部表的月度读数和一笔实际回款",
                "同一用户同一账期可重复多行；应收、计费电量、单价等字段必须保持一致",
                "每块内部表各占一行；只有发生回款的行填写回款字段，避免重复",
                "供电结算表必须已在主电表台账；缺少的用户和内部表会在预览确认后创建",
                "有回款金额时必填，使用银行流水或物业内部唯一收据号，用于防重复",
                "既有应收或抄表不会覆盖；发现冲突时整批停止，需走更正/冲销流程",
            ],
        })
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            rows.to_excel(writer, index=False, sheet_name="用户月度抄表与回款")
            instructions.to_excel(writer, index=False, sheet_name="填写说明")
        output.seek(0)
        return output.getvalue()

    @classmethod
    def batch_status(cls, batch_id):
        batch = db.session.get(ImportBatch, batch_id)
        if not batch or batch.import_type != cls.IMPORT_TYPE:
            return {"success": False, "message": "导入批次不存在"}, 404
        return {
            "success": True,
            "data": batch.to_dict(include_rows=False),
            "privacy_boundary": "批次状态不返回上传原始行或用户回款正文",
        }, 200
