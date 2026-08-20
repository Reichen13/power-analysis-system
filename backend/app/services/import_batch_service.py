"""Server-owned staging and audit helpers for spreadsheet imports."""

import hashlib
import json
import math
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from app import db
from app.models import ImportBatch, ImportRow


class ImportBatchService:
    ALLOWED_SUFFIXES = {".xlsx", ".xls", ".csv"}

    @staticmethod
    def json_safe(value):
        if value is None:
            return None
        if isinstance(value, (datetime, date, pd.Timestamp)):
            return value.isoformat()
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return None
        if hasattr(value, "item"):
            try:
                return ImportBatchService.json_safe(value.item())
            except (TypeError, ValueError):
                pass
        if isinstance(value, dict):
            return {str(key): ImportBatchService.json_safe(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [ImportBatchService.json_safe(item) for item in value]
        return value

    @staticmethod
    def dumps(value):
        return json.dumps(
            ImportBatchService.json_safe(value),
            ensure_ascii=False,
            sort_keys=True,
        )

    @staticmethod
    def _display_filename(filename):
        text = str(filename or "upload.xlsx").replace("\\", "/").split("/")[-1]
        cleaned = "".join(character for character in text if character.isprintable()).strip()
        return (cleaned or "upload.xlsx")[:255]

    @staticmethod
    def stage_upload(file_storage, upload_folder, import_type="power", community_name=None):
        """Save under a UUID filename and create the auditable batch record."""
        original_filename = ImportBatchService._display_filename(file_storage.filename)
        suffix = Path(original_filename).suffix.lower()
        if suffix not in ImportBatchService.ALLOWED_SUFFIXES:
            raise ValueError("仅支持 .xlsx、.xls 或 .csv 文件")

        upload_root = Path(upload_folder).resolve()
        upload_root.mkdir(parents=True, exist_ok=True)
        batch_id = str(uuid.uuid4())
        staged_path = (upload_root / f"{batch_id}{suffix}").resolve()
        if staged_path.parent != upload_root:
            raise ValueError("上传路径无效")

        file_storage.save(staged_path)
        digest = hashlib.sha256(staged_path.read_bytes()).hexdigest()
        batch = ImportBatch(
            id=batch_id,
            import_type=import_type,
            original_filename=original_filename,
            file_sha256=digest,
            status="uploaded",
            requested_community=(community_name or "").strip() or None,
            expires_at=datetime.now() + timedelta(hours=24),
        )
        db.session.add(batch)
        db.session.flush()
        return batch, staged_path

    @staticmethod
    def discard_staged_file(staged_path, upload_folder):
        """Delete only the exact UUID file inside the configured upload root."""
        upload_root = Path(upload_folder).resolve()
        resolved = Path(staged_path).resolve()
        if resolved.parent != upload_root:
            raise ValueError("拒绝删除上传目录之外的文件")
        if resolved.exists():
            resolved.unlink()

    @staticmethod
    def persist_preview(batch, records, mapping=None):
        batch.mapping_json = ImportBatchService.dumps(mapping or {})
        batch.total_rows = len(records)
        batch.valid_rows = sum(1 for record in records if record.get("valid"))
        batch.invalid_rows = batch.total_rows - batch.valid_rows
        batch.status = "preview_ready"

        for record in records:
            db.session.add(ImportRow(
                batch_id=batch.id,
                row_number=int(record["row_num"]),
                sheet_name=str(record.get("source_sheet") or ""),
                status="valid" if record.get("valid") else "invalid",
                raw_json=ImportBatchService.dumps(record.get("raw") or {}),
                normalized_json=ImportBatchService.dumps(
                    {key: value for key, value in record.items() if key not in {"raw", "errors", "warnings"}}
                ),
                errors_json=ImportBatchService.dumps({
                    "errors": record.get("errors", []),
                    "warnings": record.get("warnings", []),
                }),
            ))

    @staticmethod
    def get_confirmable_batch(batch_id, import_type="power"):
        if not isinstance(batch_id, str) or len(batch_id) != 36:
            return None, "导入批次ID无效"
        try:
            uuid.UUID(batch_id)
        except ValueError:
            return None, "导入批次ID无效"

        batch = ImportBatch.query.filter_by(id=batch_id, import_type=import_type).first()
        if not batch:
            return None, "导入批次不存在"
        if batch.status != "preview_ready":
            return None, f"导入批次状态为 {batch.status}，不能重复确认"
        if batch.expires_at and batch.expires_at < datetime.now():
            batch.status = "expired"
            db.session.commit()
            return None, "导入批次已过期，请重新上传"
        return batch, None

    @staticmethod
    def valid_rows(batch):
        return batch.rows.filter_by(status="valid").order_by(ImportRow.row_number).all()
