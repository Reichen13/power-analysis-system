"""Shared helpers for explicit Excel/CSV field mapping."""

import re
from pathlib import Path

import pandas as pd


class TabularDataService:
    @staticmethod
    def _normalized_column(value):
        return re.sub(r"[\s_\-（）()\[\]/\\]+", "", str(value or "")).lower()

    @staticmethod
    def read_table(file_path, sheet_name=None):
        path = Path(file_path)
        suffix = path.suffix.lower()
        if suffix == ".csv":
            last_error = None
            for encoding in ("utf-8-sig", "gb18030"):
                try:
                    return pd.read_csv(path, encoding=encoding), "CSV", ["CSV"]
                except UnicodeDecodeError as error:
                    last_error = error
            raise ValueError(f"CSV编码无法识别: {last_error}")
        if suffix not in {".xlsx", ".xls"}:
            raise ValueError("仅支持 .xlsx、.xls 或 .csv 文件")

        with pd.ExcelFile(path) as workbook:
            available = workbook.sheet_names
            selected = sheet_name if sheet_name in available else available[0]
            return workbook.parse(selected), str(selected), available

    @classmethod
    def suggest_mapping(cls, columns, aliases):
        normalized_sources = {
            cls._normalized_column(column): str(column)
            for column in columns
        }
        suggestions = {}
        for field_name, candidates in aliases.items():
            for candidate in candidates:
                matched = normalized_sources.get(cls._normalized_column(candidate))
                if matched:
                    suggestions[field_name] = matched
                    break
        return suggestions

    @classmethod
    def inspect(cls, file_path, aliases, sheet_name=None):
        dataframe, selected_sheet, available_sheets = cls.read_table(file_path, sheet_name)
        columns = [str(column) for column in dataframe.columns]
        return {
            "columns": columns,
            "suggested_mapping": cls.suggest_mapping(columns, aliases),
            "selected_sheet": selected_sheet,
            "available_sheets": available_sheets,
            "sample_rows": dataframe.head(5).where(pd.notna(dataframe), None).to_dict("records"),
        }
