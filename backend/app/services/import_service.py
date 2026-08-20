import pandas as pd
from datetime import datetime
from app import db
from app.models import PowerRecord, Meter, Community
import uuid
import io
import math
from app.services.tabular_data_service import TabularDataService


class ExcelImportService:
    """Excel导入服务"""

    STANDARD_DATA_COLUMNS = {
        '用户编号', '项目名称', '用电地址', '电量', '费用所属月份', '应收金额'
    }
    LEGACY_DATA_COLUMNS = {'电表编号', '记录日期', '用电量', '电费金额'}
    POWER_BUREAU_COLUMNS = {'用户编号', '用电地址', '电量', '应收年月', '应收金额'}
    CUSTOM_FIELD_ALIASES = {
        'meter_no': ['用户编号', '电表编号', '户号', '用电户号'],
        'community_name': ['项目名称', '小区名称', '小区', '项目'],
        'location': ['用电地址', '电表位置', '安装位置', '地址'],
        'record_month': ['费用所属月份', '应收年月', '记录日期', '月份', '账期'],
        'consumption': ['电量', '用电量', '本月用电', '结算电量'],
        'amount': ['应收金额', '电费金额', '金额', '电费'],
        'previous_reading': ['上月示数', '上期示数', '起码'],
        'current_reading': ['本月示数', '本期示数', '止码'],
        'multiplier': ['倍率', '计量倍率'],
        'billing_start': ['计费开始日期', '账期开始', '开始日期'],
        'billing_end': ['计费结束日期', '账期结束', '结束日期'],
        'peak_consumption': ['峰期电量', '峰电量', '峰期用电量'],
        'valley_consumption': ['谷期电量', '谷电量', '谷期用电量'],
    }

    @staticmethod
    def allowed_file(filename):
        """检查文件扩展名"""
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in {'xlsx', 'xls'}

    @staticmethod
    def normalize_meter_no(value):
        """Keep meter numbers as text while removing spreadsheet numeric artifacts."""
        if value is None or pd.isna(value):
            return ''
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return str(int(value))
        text = str(value).strip()
        return '' if text.lower() in {'nan', 'none', 'null'} else text

    @staticmethod
    def normalize_month(value):
        """Normalize supported month/date values to the first day of the month."""
        if value is None or pd.isna(value):
            return pd.NaT
        try:
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                numeric_text = str(int(value))
                if len(numeric_text) == 6:
                    parsed = datetime.strptime(numeric_text, '%Y%m')
                    return pd.Timestamp(parsed.year, parsed.month, 1)
            text = str(value).strip()
            if len(text) == 6 and text.isdigit():
                parsed = datetime.strptime(text, '%Y%m')
            else:
                parsed = pd.to_datetime(value)
            return pd.Timestamp(parsed.year, parsed.month, 1)
        except (TypeError, ValueError, OverflowError):
            return pd.NaT

    @staticmethod
    def safe_row_number(value, fallback):
        """Return a stable positive source row even when spreadsheets contain NaN."""
        try:
            if value is None or pd.isna(value):
                return int(fallback)
            row_number = int(value)
            return row_number if row_number > 0 else int(fallback)
        except (TypeError, ValueError, OverflowError):
            return int(fallback)

    @staticmethod
    def normalize_date(value):
        """Normalize an optional exact date without turning a missing value into NaT."""
        if value is None:
            return None
        try:
            if pd.isna(value):
                return None
            return pd.to_datetime(value).date()
        except (TypeError, ValueError, OverflowError):
            return None

    @staticmethod
    def optional_int(value):
        try:
            if value is None or pd.isna(value):
                return None
            return int(value)
        except (TypeError, ValueError, OverflowError):
            return None

    @staticmethod
    def _find_data_sheet(excel_file):
        """Return the first recognized data sheet and ignore instruction sheets."""
        for candidate in excel_file.sheet_names:
            try:
                columns = set(pd.read_excel(excel_file, sheet_name=candidate, nrows=2).columns)
            except Exception:
                continue
            if (
                ExcelImportService.STANDARD_DATA_COLUMNS.issubset(columns)
                or ExcelImportService.LEGACY_DATA_COLUMNS.issubset(columns)
                or ExcelImportService.POWER_BUREAU_COLUMNS.issubset(columns)
            ):
                return candidate
        return None

    @staticmethod
    def inspect_custom_table(file_path, sheet_name=None):
        return TabularDataService.inspect(
            file_path,
            ExcelImportService.CUSTOM_FIELD_ALIASES,
            sheet_name=sheet_name,
        )

    @staticmethod
    def parse_custom_table(file_path, mapping, community_name=None, sheet_name=None):
        """Parse an explicitly mapped supplier/custom workbook or CSV."""
        dataframe, selected_sheet, _ = TabularDataService.read_table(file_path, sheet_name)
        mapping = mapping or {}
        required = ['meter_no', 'record_month', 'consumption', 'amount']
        missing_fields = [field for field in required if not mapping.get(field)]
        if not mapping.get('community_name') and not str(community_name or '').strip():
            missing_fields.append('community_name')
        if missing_fields:
            return {
                'success': False,
                'message': f'字段映射缺少必填项: {", ".join(missing_fields)}',
                'mapping_required': True,
            }

        missing_columns = [
            source_column
            for source_column in mapping.values()
            if source_column and source_column not in dataframe.columns
        ]
        if missing_columns:
            return {
                'success': False,
                'message': f'映射列不存在: {", ".join(map(str, missing_columns))}',
                'mapping_required': True,
            }

        def values(field_name, default=None):
            source = mapping.get(field_name)
            if source:
                return dataframe[source]
            return pd.Series([default] * len(dataframe), index=dataframe.index)

        community_values = (
            values('community_name')
            if mapping.get('community_name')
            else pd.Series([community_name] * len(dataframe), index=dataframe.index)
        )
        unified = pd.DataFrame({
            '电表编号': values('meter_no').apply(ExcelImportService.normalize_meter_no),
            '小区名称': community_values,
            '电表位置': values('location', ''),
            '上月示数': values('previous_reading'),
            '本月示数': values('current_reading'),
            '倍率': values('multiplier', 1),
            '计费开始日期': values('billing_start'),
            '计费结束日期': values('billing_end'),
            '用电量': values('consumption'),
            '峰期用电量': values('peak_consumption', 0),
            '谷期用电量': values('valley_consumption', 0),
            '记录日期': values('record_month').apply(ExcelImportService.normalize_month),
            '电费金额': values('amount'),
            '源Sheet': str(selected_sheet),
            '源行号': range(2, len(dataframe) + 2),
            '源原始数据': [row.to_dict() for _, row in dataframe.iterrows()],
        })
        preview = {
            'total_rows': len(unified),
            'columns': [str(column) for column in dataframe.columns],
            'sample_data': unified.head(10).to_dict('records'),
            'is_new_format': True,
            'is_custom_mapping': True,
            'source_sheet': str(selected_sheet),
            'mapping': mapping,
        }
        return {'success': True, 'data': unified, 'preview': preview}

    @staticmethod
    def parse_excel(file_path, sheet_name=0, community_name=None):
        """
        解析Excel文件 - 支持多种格式

        支持的格式：
        格式1（新翔家园）：用户编号、项目名称、用电地址、电量、费用所属月份、应收金额
        格式2（吴锦嘉苑）：用户编号、项目名称、用电地址、电量、应收年月、应收金额
        格式3（旧格式）：电表编号、记录日期、用电量、电费金额
        格式4（供电局格式-梅里花苑）：供电单位、用户编号、用户名称、用电地址、上月示数、本月示数、电量、应收年月、应收金额
                                       - 支持多Sheet导入（每个Sheet代表一个月）
                                       - 小区名称从文件名提取或用户指定

        Args:
            file_path: Excel文件路径
            sheet_name: Sheet名称或索引，或'all'表示读取所有Sheet
            community_name: 小区名称（可选，对于没有项目名称列的格式，从此参数获取）
        """
        try:
            selected_sheet = sheet_name
            with pd.ExcelFile(file_path) as xl:
                # Only combine sheets when at least two sheets are actual power-bureau data.
                if ExcelImportService._is_multi_sheet_power_bureau_format(xl):
                    return ExcelImportService._parse_multi_sheet_excel(file_path, community_name)

                # 'all' is retained as a backwards-compatible alias for auto detection.
                if sheet_name in {'all', 'auto', None}:
                    selected_sheet = ExcelImportService._find_data_sheet(xl)
                    if selected_sheet is None:
                        return {
                            'success': False,
                            'message': '未找到可识别的数据Sheet，请使用标准模板或配置字段映射'
                        }

            # 单Sheet读取
            df = pd.read_excel(file_path, sheet_name=selected_sheet)
            source_row_numbers = pd.Series(range(2, len(df) + 2), index=df.index)
            source_raw_rows = [row.to_dict() for _, row in df.iterrows()]

            # 字段名映射：支持多种别名
            date_column_aliases = ['费用所属月份', '应收年月', '记录日期', '抄表日期', '日期']
            amount_column_aliases = ['应收金额', '电费金额', '金额', '费用']
            consumption_column_aliases = ['电量', '用电量', '本月用电']
            meter_no_aliases = ['用户编号', '电表编号', '户号']

            # 检查必需的列
            new_format_columns = ['用户编号', '项目名称', '用电地址', '电量', '费用所属月份', '应收金额']
            old_format_columns = ['电表编号', '记录日期', '用电量', '电费金额']
            power_bureau_format_columns = ['供电单位', '用户编号', '用电地址', '电量', '应收年月', '应收金额']

            # 判断是哪种格式
            is_new_format = all(col in df.columns for col in new_format_columns)
            is_old_format = all(col in df.columns for col in old_format_columns)
            is_power_bureau_format = all(col in df.columns for col in power_bureau_format_columns)

            # 如果不是标准格式，尝试使用别名匹配
            if not is_new_format and not is_old_format:
                # 查找日期列
                date_col = None
                for alias in date_column_aliases:
                    if alias in df.columns:
                        date_col = alias
                        break

                # 查找金额列
                amount_col = None
                for alias in amount_column_aliases:
                    if alias in df.columns:
                        amount_col = alias
                        break

                # 查找用电量列
                consumption_col = None
                for alias in consumption_column_aliases:
                    if alias in df.columns:
                        consumption_col = alias
                        break

                # 查找电表编号列
                meter_no_col = None
                for alias in meter_no_aliases:
                    if alias in df.columns:
                        meter_no_col = alias
                        break

                # 如果找到了所有必需的列（使用别名），则认为是新格式
                if (meter_no_col and '项目名称' in df.columns and '用电地址' in df.columns
                    and consumption_col and date_col and amount_col):
                    is_new_format = True
                    # 重命名列为标准名称
                    df = df.rename(columns={
                        meter_no_col: '用户编号',
                        consumption_col: '电量',
                        date_col: '费用所属月份',
                        amount_col: '应收金额'
                    })

            if is_power_bureau_format:
                # 供电局格式（梅里花苑等）
                # 处理应收年月字段（202501 -> 2025-01-01）
                def parse_year_month(ym):
                    try:
                        if pd.isna(ym):
                            return None
                        # Handle string date format: "2025-01-01" or "2025-01"
                        if isinstance(ym, str):
                            ym = ym.strip()
                            if len(ym) >= 10 and ym[4] == '-':
                                return ym[:10]
                            if len(ym) == 7 and ym[4] == '-':
                                return ym + '-01'
                        # Handle numeric format: 202501
                        ym_str = str(int(float(ym)))
                        if len(ym_str) == 6:
                            year = ym_str[:4]
                            month = ym_str[4:6]
                            return f'{year}-{month}-01'
                        return None
                    except:
                        return None

                # 转换为统一格式
                df_unified = pd.DataFrame({
                    '电表编号': df['用户编号'].apply(ExcelImportService.normalize_meter_no),
                    '小区名称': community_name if community_name else '未指定小区',
                    '电表位置': df['用电地址'],
                    '上月示数': df.get('上月示数', 0),
                    '本月示数': df.get('本月示数', 0),
                    '倍率': df.get('倍率', 1),
                    '计费开始日期': df.get('计费开始日期', None),
                    '计费结束日期': df.get('计费结束日期', None),
                    '用电量': df['电量'],
                    '峰期用电量': df.get('峰期电量', df.get('峰期用电量', 0)),
                    '谷期用电量': df.get('谷期电量', df.get('谷期用电量', 0)),
                    '记录日期': df['应收年月'].apply(ExcelImportService.normalize_month),
                    '电费金额': df['应收金额'],
                    '源Sheet': str(selected_sheet),
                    '源行号': source_row_numbers,
                    '源原始数据': source_raw_rows,
                })
                # 过滤掉日期解析失败的行
                df_unified = df_unified.dropna(subset=['记录日期'])
                df = df_unified
            elif is_new_format:
                # 转换为统一格式
                df_unified = pd.DataFrame({
                    '电表编号': df['用户编号'].apply(ExcelImportService.normalize_meter_no),
                    '小区名称': df['项目名称'],
                    '电表位置': df['用电地址'],
                    '上月示数': df.get('上月示数', 0),
                    '本月示数': df.get('本月示数', 0),
                    '倍率': df.get('倍率', 1),
                    '计费开始日期': df.get('计费开始日期', None),
                    '计费结束日期': df.get('计费结束日期', None),
                    '用电量': df['电量'],
                    '峰期用电量': df.get('峰期电量', df.get('峰期用电量', 0)),
                    '谷期用电量': df.get('谷期电量', df.get('谷期用电量', 0)),
                    '记录日期': df['费用所属月份'].apply(ExcelImportService.normalize_month),
                    '电费金额': df['应收金额'],
                    '源Sheet': str(selected_sheet),
                    '源行号': source_row_numbers,
                    '源原始数据': source_raw_rows,
                })
                df = df_unified
            elif is_old_format:
                df = df.copy()
                df['电表编号'] = df['电表编号'].apply(ExcelImportService.normalize_meter_no)
                df['记录日期'] = df['记录日期'].apply(ExcelImportService.normalize_month)
                df['源Sheet'] = str(selected_sheet)
                df['源行号'] = source_row_numbers
                df['源原始数据'] = source_raw_rows
            else:
                missing_new = [col for col in new_format_columns if col not in df.columns]
                missing_old = [col for col in old_format_columns if col not in df.columns]
                return {
                    'success': False,
                    'message': f'Excel格式不正确。\n新格式缺少列: {missing_new}\n旧格式缺少列: {missing_old}'
                }

            # 数据预览
            preview = {
                'total_rows': len(df),
                'columns': df.columns.tolist(),
                'sample_data': df.head(10).to_dict('records'),
                'is_new_format': is_new_format,
                'source_sheet': str(selected_sheet),
            }

            return {'success': True, 'data': df, 'preview': preview}

        except Exception as e:
            return {'success': False, 'message': f'解析Excel失败: {str(e)}'}

    @staticmethod
    def import_power_records(
        df,
        community_id=None,
        validate_only=False,
        auto_create_meters=True,
        batch_id=None,
        merge_primary_backup=False,
        commit=True,
    ):
        """
        导入用电记录（支持自动创建电表和小区，支持主备表合并）

        Args:
            df: pandas DataFrame
            community_id: 指定小区ID（可选，如果数据中有小区名称则自动匹配/创建）
            validate_only: 仅验证不导入
            auto_create_meters: 自动创建不存在的电表

        Returns:
            dict: 导入结果
        """
        try:
            results = {
                'success': 0,
                'failed': 0,
                'skipped': 0,
                'meters_created': 0,
                'communities_created': 0,
                'merged_records': 0,
                'conflicts': 0,
                'row_results': [],
                'errors': []
            }

            batch_id = batch_id or str(uuid.uuid4())

            # Automatic merging is disabled by default. Duplicate meter-month rows
            # require an explicit relationship or manual conflict resolution.
            if merge_primary_backup:
                df = ExcelImportService._merge_primary_backup_meters(df, results)

            # 预处理：收集所有小区和电表信息
            community_cache = {}  # name -> id
            meter_cache = {}  # meter_no -> meter object

            # 加载现有小区
            for comm in Community.query.all():
                community_cache[comm.name] = comm.id

            # 加载现有电表
            for meter in Meter.query.all():
                meter_cache[str(meter.meter_no)] = meter

            # 判断数据格式
            is_new_format = '小区名称' in df.columns

            for index, row in df.iterrows():
                try:
                    source_row = ExcelImportService.safe_row_number(
                        row.get('源行号'), index + 2
                    )
                    source_sheet = str(row.get('源Sheet', '') or '')
                    # 获取电表编号
                    meter_no = ExcelImportService.normalize_meter_no(
                        row.get('电表编号', row.get('用户编号', ''))
                    )
                    if not meter_no:
                        results['failed'] += 1
                        results['errors'].append(f'第{source_row}行: 电表编号为空')
                        results['row_results'].append({
                            'row_number': source_row, 'source_sheet': source_sheet, 'status': 'failed'
                        })
                        continue

                    meter = meter_cache.get(meter_no)

                    # 如果电表不存在且允许自动创建
                    if not meter and auto_create_meters and is_new_format:
                        # 获取或创建小区
                        comm_name = str(row.get('小区名称', '')).strip()
                        if comm_name:
                            if comm_name not in community_cache:
                                if not validate_only:
                                    # 创建新小区（默认面积为0，需要后续手动更新）
                                    new_comm = Community(name=comm_name, area=0)
                                    db.session.add(new_comm)
                                    db.session.flush()
                                    community_cache[comm_name] = new_comm.id
                                    results['communities_created'] += 1

                            comm_id = community_cache.get(comm_name) or community_id
                        else:
                            comm_id = community_id

                        if not comm_id:
                            results['failed'] += 1
                            results['errors'].append(f'第{source_row}行: 无法确定小区')
                            results['row_results'].append({
                                'row_number': source_row, 'source_sheet': source_sheet, 'status': 'failed'
                            })
                            continue

                        # 根据用电地址推断电表类型
                        location = str(row.get('电表位置', row.get('用电地址', ''))).strip()
                        meter_type = ExcelImportService._infer_meter_type(location)

                        if not validate_only:
                            # 创建新电表
                            meter = Meter(
                                meter_no=meter_no,
                                community_id=comm_id,
                                meter_type=meter_type,
                                location=location,
                                is_active=True
                            )
                            db.session.add(meter)
                            db.session.flush()
                            meter_cache[meter_no] = meter
                            results['meters_created'] += 1
                        else:
                            # 验证模式下模拟成功
                            results['success'] += 1
                            continue

                    elif not meter:
                        results['failed'] += 1
                        results['errors'].append(f'第{source_row}行: 电表编号 {meter_no} 不存在')
                        results['row_results'].append({
                            'row_number': source_row, 'source_sheet': source_sheet, 'status': 'failed'
                        })
                        continue

                    # 解析日期
                    record_date_raw = row.get('记录日期', row.get('费用所属月份'))
                    record_date = ExcelImportService.normalize_month(record_date_raw)
                    if pd.isna(record_date):
                        results['failed'] += 1
                        results['errors'].append(f'第{source_row}行: 月份无法解析')
                        results['row_results'].append({
                            'row_number': source_row, 'source_sheet': source_sheet, 'status': 'failed'
                        })
                        continue

                    # 检查是否已存在
                    if not validate_only:
                        existing = PowerRecord.query.filter_by(
                            meter_id=meter.id,
                            record_date=record_date.date()
                        ).first()

                        if existing:
                            results['skipped'] += 1
                            results['conflicts'] += 1
                            results['errors'].append(
                                f'第{source_row}行: {meter_no} 在 {record_date.strftime("%Y-%m")} 已有记录，需走更正流程'
                            )
                            results['row_results'].append({
                                'row_number': source_row, 'source_sheet': source_sheet, 'status': 'conflict'
                            })
                            continue

                    # 验证数值
                    consumption = float(row.get('用电量', row.get('电量', 0)) or 0)
                    amount = float(row.get('电费金额', row.get('应收金额', 0)) or 0)

                    if consumption < 0 or amount < 0:
                        results['failed'] += 1
                        results['errors'].append(f'第{source_row}行: 用电量或金额不能为负数')
                        results['row_results'].append({
                            'row_number': source_row, 'source_sheet': source_sheet, 'status': 'failed'
                        })
                        continue

                    # 如果只是验证，跳过实际导入
                    if validate_only:
                        results['success'] += 1
                        results['row_results'].append({
                            'row_number': source_row, 'source_sheet': source_sheet, 'status': 'valid'
                        })
                        continue

                    # 创建记录
                    record = PowerRecord(
                        meter_id=meter.id,
                        record_date=record_date.date(),
                        consumption=consumption,
                        amount=amount,
                        peak_consumption=float(row.get('峰期用电量', 0) or 0),
                        valley_consumption=float(row.get('谷期用电量', 0) or 0),
                        previous_reading=(
                            float(row.get('上月示数'))
                            if row.get('上月示数') is not None and not pd.isna(row.get('上月示数'))
                            else None
                        ),
                        current_reading=(
                            float(row.get('本月示数'))
                            if row.get('本月示数') is not None and not pd.isna(row.get('本月示数'))
                            else None
                        ),
                        meter_multiplier=float(row.get('倍率', 1) or 1),
                        billing_period_start=ExcelImportService.normalize_date(row.get('计费开始日期')),
                        billing_period_end=ExcelImportService.normalize_date(row.get('计费结束日期')),
                        quality_status=str(row.get('质量状态', 'valid') or 'valid'),
                        quality_notes=str(row.get('质量说明', '') or '') or None,
                        source_row_id=ExcelImportService.optional_int(row.get('源审计行ID')),
                        source_sheet=source_sheet or None,
                        source_row_number=source_row,
                        import_batch=batch_id
                    )

                    db.session.add(record)
                    db.session.flush()
                    results['success'] += 1
                    results['row_results'].append({
                        'row_number': source_row,
                        'source_sheet': source_sheet,
                        'status': 'imported',
                        'target_id': record.id,
                    })

                except Exception as e:
                    results['failed'] += 1
                    source_row = ExcelImportService.safe_row_number(
                        row.get('源行号'), index + 2
                    )
                    source_sheet = str(row.get('源Sheet', '') or '')
                    results['errors'].append(f'第{source_row}行: {str(e)}')
                    results['row_results'].append({
                        'row_number': source_row, 'source_sheet': source_sheet, 'status': 'failed'
                    })

            # 提交事务
            if not validate_only and commit:
                db.session.commit()

            return {
                'success': True,
                'batch_id': batch_id,
                'results': results
            }

        except Exception as e:
            db.session.rollback()
            return {'success': False, 'message': f'导入失败: {str(e)}'}

    @staticmethod
    def _is_multi_sheet_power_bureau_format(excel_file):
        """
        检测是否是供电局多Sheet格式
        特征：多个Sheet，Sheet名称为数字格式（如25.1, 25.2），包含供电单位、应收年月等字段
        """
        try:
            if len(excel_file.sheet_names) < 2:
                return False

            matching_sheets = 0
            for sheet_name in excel_file.sheet_names:
                columns = set(pd.read_excel(excel_file, sheet_name=sheet_name, nrows=1).columns)
                if ExcelImportService.POWER_BUREAU_COLUMNS.issubset(columns):
                    matching_sheets += 1
            return matching_sheets >= 2

        except:
            return False

    @staticmethod
    def _parse_multi_sheet_excel(file_path, community_name=None):
        """
        解析多Sheet的供电局格式Excel文件
        每个Sheet代表一个月的数据，合并所有Sheet的数据
        """
        try:
            with pd.ExcelFile(file_path) as xl:
                all_data = []
                sheet_count = 0
                error_sheets = []

                # 从文件名提取小区名称（如果未指定）
                if not community_name:
                    import os
                    import re
                    file_name = os.path.basename(file_path)
                    # 尝试从文件名中提取小区名称
                    try:
                        # 查找左右括号位置并提取内容
                        left_pos = -1
                        if '（' in file_name: left_pos = file_name.index('（')
                        elif '(' in file_name: left_pos = file_name.index('(')

                        right_pos = -1
                        if '）' in file_name: right_pos = file_name.index('）')
                        elif ')' in file_name: right_pos = file_name.index(')')

                        if left_pos >= 0 and right_pos > left_pos:
                            community_name = file_name[left_pos+1:right_pos]
                        else:
                            community_name = '未指定小区'
                    except:
                        community_name = '未指定小区'

                    # 去掉常见的区域后缀
                    if community_name and community_name != '未指定小区':
                        original_name = community_name
                        community_name = re.sub(r'[一二三四五六七八九十东西南北中]+区$', '', community_name)
                        community_name = re.sub(r'\d+区$', '', community_name)
                        if not community_name.strip(): community_name = original_name

                # 逐个读取Sheet
                for sheet_name in xl.sheet_names:
                    try:
                        df_sheet = pd.read_excel(xl, sheet_name=sheet_name)

                        # 检查列
                        required_cols = ['用户编号', '用电地址', '电量', '应收年月', '应收金额']
                        if not all(col in df_sheet.columns for col in required_cols):
                            error_sheets.append(f'{sheet_name}(缺少必要列)')
                            continue

                        def parse_year_month(ym):
                            try:
                                if pd.isna(ym): return None
                                if isinstance(ym, str):
                                    ym = ym.strip()
                                    if len(ym) >= 10 and ym[4] == '-': return ym[:10]
                                    if len(ym) == 7 and ym[4] == '-': return ym + '-01'
                                ym_str = str(int(float(ym)))
                                if len(ym_str) == 6:
                                    return f'{ym_str[:4]}-{ym_str[4:6]}-01'
                                return None
                            except: return None

                        sheet_community = community_name
                        if '项目名称' in df_sheet.columns:
                            comm_values = df_sheet['项目名称'].dropna().unique()
                            if len(comm_values) > 0:
                                sheet_community = str(comm_values[0])

                        df_unified = pd.DataFrame({
                            '电表编号': df_sheet['用户编号'].apply(ExcelImportService.normalize_meter_no),
                            '小区名称': sheet_community,
                            '电表位置': df_sheet['用电地址'],
                            '上月示数': df_sheet.get('上月示数', 0),
                            '本月示数': df_sheet.get('本月示数', 0),
                            '倍率': df_sheet.get('倍率', 1),
                            '计费开始日期': df_sheet.get('计费开始日期', None),
                            '计费结束日期': df_sheet.get('计费结束日期', None),
                            '用电量': df_sheet['电量'],
                            '峰期用电量': df_sheet.get('峰期电量', df_sheet.get('峰期用电量', 0)),
                            '谷期用电量': df_sheet.get('谷期电量', df_sheet.get('谷期用电量', 0)),
                            '记录日期': df_sheet['应收年月'].apply(ExcelImportService.normalize_month),
                            '电费金额': df_sheet['应收金额'],
                            '源Sheet': str(sheet_name),
                            '源行号': range(2, len(df_sheet) + 2),
                            '源原始数据': [row.to_dict() for _, row in df_sheet.iterrows()],
                        })
                        df_unified = df_unified.dropna(subset=['记录日期'])
                        all_data.append(df_unified)
                        sheet_count += 1
                    except Exception as e:
                        error_sheets.append(f'{sheet_name}({str(e)})')

                if not all_data:
                    return {'success': False, 'message': f'所有Sheet都解析失败。错误: {", ".join(error_sheets)}'}

                df_combined = pd.concat(all_data, ignore_index=True)
                preview = {
                    'total_rows': len(df_combined),
                    'columns': df_combined.columns.tolist(),
                    'sample_data': df_combined.head(10).to_dict('records'),
                    'is_new_format': True,
                    'is_multi_sheet': True,
                    'sheet_count': sheet_count,
                    'total_sheets': len(xl.sheet_names),
                    'error_sheets': error_sheets,
                    'community_name': community_name
                }
                return {'success': True, 'data': df_combined, 'preview': preview}
        except Exception as e:
            return {'success': False, 'message': f'解析多Sheet Excel失败: {str(e)}'}

        except Exception as e:
            return {'success': False, 'message': f'解析多Sheet Excel失败: {str(e)}'}

    @staticmethod
    def _merge_primary_backup_meters(df, results):
        """
        合并主备表数据

        识别相同电表编号但地址中包含"主"、"备"字样的记录，
        或者相同编号+相同日期但有多条记录的情况（如：不同计量编号），
        将它们的用电量和电费进行合并。

        Args:
            df: pandas DataFrame
            results: 结果统计字典

        Returns:
            pandas DataFrame: 合并后的数据
        """
        try:
            # 判断数据格式
            meter_no_col = '电表编号' if '电表编号' in df.columns else '用户编号'
            location_col = '电表位置' if '电表位置' in df.columns else '用电地址'
            consumption_col = '用电量' if '用电量' in df.columns else '电量'
            amount_col = '电费金额' if '电费金额' in df.columns else '应收金额'
            date_col = '记录日期' if '记录日期' in df.columns else '费用所属月份'

            # 创建副本避免修改原数据
            df_work = df.copy()

            # 标准化电表编号
            df_work[meter_no_col] = df_work[meter_no_col].astype(str).str.strip()

            # 识别主备表关键词
            primary_keywords = ['主', '主表', '主供', '主线']
            backup_keywords = ['备', '备表', '备供', '备用', '备线']
            primary_backup_combined = ['主备', '主备供', '主备线']  # 新增：组合关键词

            # 按电表编号和日期分组
            grouped = df_work.groupby([meter_no_col, date_col])
            merged_rows = []
            processed_groups = set()

            for (meter_no, record_date), group in grouped:
                group_key = f"{meter_no}_{record_date}"

                if group_key in processed_groups:
                    continue

                # 如果这个分组只有1条记录，直接保留
                if len(group) == 1:
                    merged_rows.append(group.iloc[0].to_dict())
                    processed_groups.add(group_key)
                    continue

                # 有多条记录，检查是否需要合并
                locations = group[location_col].tolist()
                location_str = ' '.join([str(loc) for loc in locations])

                # 情况1：地址中包含主备组合关键词（如"主备供"）
                has_combined_keyword = any(keyword in location_str for keyword in primary_backup_combined)

                # 情况2：有的地址包含"主"，有的包含"备"
                has_primary = any(any(keyword in str(loc) for keyword in primary_keywords) for loc in locations)
                has_backup = any(any(keyword in str(loc) for keyword in backup_keywords) for loc in locations)

                # 情况3：地址相同但有多条记录（可能是不同计量编号的主备表）
                unique_locations = group[location_col].nunique()
                same_location_multiple_records = (unique_locations == 1 and len(group) > 1)

                # 如果满足任一合并条件
                if has_combined_keyword or (has_primary and has_backup) or same_location_multiple_records:
                    # 合并所有记录
                    merged_row = group.iloc[0].to_dict()  # 以第一条为基础

                    # 合并用电量和电费
                    total_consumption = group[consumption_col].sum()
                    total_amount = group[amount_col].sum()

                    merged_row[consumption_col] = total_consumption
                    merged_row[amount_col] = total_amount

                    # 处理位置信息
                    unique_locs = group[location_col].unique()
                    if len(unique_locs) == 1:
                        # 地址相同，可能已包含"主备供"等词，保持原样并添加标注
                        base_location = str(unique_locs[0])
                        if '主备' in base_location:
                            # 已经包含主备信息，只添加"(已合并)"
                            if '(已合并)' not in base_location and '（已合并）' not in base_location:
                                merged_row[location_col] = base_location + '(已合并)'
                            else:
                                merged_row[location_col] = base_location
                        else:
                            merged_row[location_col] = base_location + '(主备合并)'
                    else:
                        # 地址不同，合并并标注
                        clean_locs = []
                        for loc in unique_locs:
                            clean_loc = str(loc)
                            # 移除主备关键词
                            for keyword in primary_keywords + backup_keywords:
                                clean_loc = clean_loc.replace(f'({keyword})', '').replace(f'（{keyword}）', '')
                                clean_loc = clean_loc.replace(keyword, '')
                            clean_loc = clean_loc.strip()
                            if clean_loc and clean_loc not in clean_locs:
                                clean_locs.append(clean_loc)

                        if len(clean_locs) > 1:
                            merged_row[location_col] = '/'.join(clean_locs) + '(主备合并)'
                        else:
                            merged_row[location_col] = (clean_locs[0] if clean_locs else str(unique_locs[0])) + '(主备合并)'

                    merged_rows.append(merged_row)
                    results['merged_records'] += len(group) - 1
                    processed_groups.add(group_key)

                else:
                    # 不需要合并，保持原样
                    for idx, row in group.iterrows():
                        merged_rows.append(row.to_dict())
                    processed_groups.add(group_key)

            # 转换回DataFrame
            if merged_rows:
                merged_df = pd.DataFrame(merged_rows)
                # 确保列顺序与原始数据一致
                merged_df = merged_df[df.columns]
            else:
                merged_df = df_work

            return merged_df

        except Exception as e:
            results['errors'].append(f'主备表合并处理失败: {str(e)}')
            import traceback
            traceback.print_exc()
            return df

    @staticmethod
    def _infer_meter_type(location):
        """根据用电地址推断电表类型"""
        location_lower = location.lower()

        if '电梯' in location:
            return '电梯'
        elif '水泵' in location or '排水' in location or '生活水' in location:
            return '水泵'
        elif '照明' in location or '亮化' in location:
            return '公共照明'
        elif '消防' in location or '消控' in location or '排烟' in location:
            return '消防设备'
        elif '风机' in location:
            return '配电设备'
        elif '空调' in location:
            return '空调'
        elif '充电' in location:
            return '充电桩'
        elif '商铺' in location or '商业' in location:
            return '商业用电'
        elif '物业' in location:
            return '物业用电'
        else:
            return '其他'

    @staticmethod
    def get_import_template():
        """生成导入模板（新格式，包含主备表示例）"""
        template_data = {
            '用户编号': ['3203006241468', '3203006241469', '3203006241472', '3203006241473'],
            '项目名称': ['示例小区', '示例小区', '示例小区', '示例小区'],
            '用电地址': ['1号楼配电间(电梯主)', '1号楼配电间(电梯备)', '2号楼配电间(照明)', '3号楼水泵房(主供)'],
            '上月示数': [5487.34, 0, 830.91, 2156.78],
            '本月示数': [5576.24, 0, 851.99, 2198.45],
            '倍率': [1, 1, 1, 1],
            '计费开始日期': ['2023-12-01', '2023-12-01', '2023-12-01', '2023-12-01'],
            '计费结束日期': ['2023-12-31', '2023-12-31', '2023-12-31', '2023-12-31'],
            '电量': [88.90, 0, 21.08, 41.67],
            '峰期电量': [40.0, 0, 10.0, 18.0],
            '谷期电量': [20.0, 0, 5.0, 9.0],
            '费用所属月份': ['2024-01-01', '2024-01-01', '2024-01-01', '2024-01-01'],
            '应收金额': [48.73, 0, 11.56, 22.85]
        }

        df = pd.DataFrame(template_data)
        return df

    @staticmethod
    def export_template_to_bytes():
        """导出模板为字节流"""
        df = ExcelImportService.get_import_template()
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='用电数据')

            # 添加说明sheet
            instructions = pd.DataFrame({
                '字段名': [
                    '用户编号', '项目名称', '用电地址', '上月示数', '本月示数', '倍率',
                    '计费开始日期', '计费结束日期', '电量', '峰期电量', '谷期电量',
                    '费用所属月份', '应收金额'
                ],
                '说明': [
                    '电表编号（必填）',
                    '小区名称（必填，系统会自动创建不存在的小区）',
                    '电表安装位置（必填，系统会根据位置自动推断电表类型）',
                    '上月电表读数（选填）',
                    '本月电表读数（选填）',
                    '计量倍率，默认为1（选填）',
                    '本账期开始日期（选填）',
                    '本账期结束日期（选填）',
                    '本月用电量，单位kWh（必填）',
                    '峰期用电量，单位kWh（选填）',
                    '谷期用电量，单位kWh（选填）',
                    '费用所属月份，格式：2024-01-01（必填）',
                    '电费金额，单位元（必填）'
                ],
                '示例': [
                    '3203006241468',
                    '新翔家园',
                    '1号负一层配电间(电梯主)',
                    '5487.34',
                    '5576.24',
                    '1',
                    '2023-12-01',
                    '2023-12-31',
                    '88.90',
                    '40.00',
                    '20.00',
                    '2024-01-01',
                    '48.73'
                ]
            })
            instructions.to_excel(writer, index=False, sheet_name='填写说明')

        output.seek(0)
        return output.getvalue()

