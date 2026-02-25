import pandas as pd
from datetime import datetime
from app import db
from app.models import PowerRecord, Meter, Community
import uuid
import io


class ExcelImportService:
    """Excel导入服务"""

    @staticmethod
    def allowed_file(filename):
        """检查文件扩展名"""
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in {'xlsx', 'xls'}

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
            # 检查是否需要读取所有Sheet
            with pd.ExcelFile(file_path) as xl:
                # 如果sheet_name是'all'或者文件有多个sheet且格式像供电局格式，则读取所有
                if sheet_name == 'all' or ExcelImportService._is_multi_sheet_power_bureau_format(xl):
                    return ExcelImportService._parse_multi_sheet_excel(file_path, community_name)

            # 单Sheet读取
            df = pd.read_excel(file_path, sheet_name=sheet_name)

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
                    '电表编号': df['用户编号'].astype(str),
                    '小区名称': community_name if community_name else '未指定小区',
                    '电表位置': df['用电地址'],
                    '上月示数': df.get('上月示数', 0),
                    '本月示数': df.get('本月示数', 0),
                    '用电量': df['电量'],
                    '记录日期': pd.to_datetime(df['应收年月'].apply(parse_year_month)),
                    '电费金额': df['应收金额']
                })
                # 过滤掉日期解析失败的行
                df_unified = df_unified.dropna(subset=['记录日期'])
                df = df_unified
            elif is_new_format:
                # 转换为统一格式
                df_unified = pd.DataFrame({
                    '电表编号': df['用户编号'].astype(str),
                    '小区名称': df['项目名称'],
                    '电表位置': df['用电地址'],
                    '上月示数': df.get('上月示数', 0),
                    '本月示数': df.get('本月示数', 0),
                    '用电量': df['电量'],
                    '记录日期': pd.to_datetime(df['费用所属月份']),
                    '电费金额': df['应收金额']
                })
                df = df_unified
            elif is_old_format:
                # 旧格式保持不变
                pass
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
                'is_new_format': is_new_format
            }

            return {'success': True, 'data': df, 'preview': preview}

        except Exception as e:
            return {'success': False, 'message': f'解析Excel失败: {str(e)}'}

    @staticmethod
    def import_power_records(df, community_id=None, validate_only=False, auto_create_meters=True):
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
                'errors': []
            }

            batch_id = str(uuid.uuid4())[:8]

            # 预处理：识别和合并主备表数据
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
                    # 获取电表编号
                    meter_no = str(row.get('电表编号', row.get('用户编号', ''))).strip()
                    if not meter_no:
                        results['failed'] += 1
                        results['errors'].append(f'第{index+2}行: 电表编号为空')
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
                            results['errors'].append(f'第{index+2}行: 无法确定小区')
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
                        results['errors'].append(f'第{index+2}行: 电表编号 {meter_no} 不存在')
                        continue

                    # 解析日期
                    record_date_raw = row.get('记录日期', row.get('费用所属月份'))
                    record_date = pd.to_datetime(record_date_raw)

                    # 检查是否已存在
                    if not validate_only:
                        existing = PowerRecord.query.filter_by(
                            meter_id=meter.id,
                            record_date=record_date.date()
                        ).first()

                        if existing:
                            results['skipped'] += 1
                            continue

                    # 验证数值
                    consumption = float(row.get('用电量', row.get('电量', 0)) or 0)
                    amount = float(row.get('电费金额', row.get('应收金额', 0)) or 0)

                    if consumption < 0 or amount < 0:
                        results['failed'] += 1
                        results['errors'].append(f'第{index+2}行: 用电量或金额不能为负数')
                        continue

                    # 如果只是验证，跳过实际导入
                    if validate_only:
                        results['success'] += 1
                        continue

                    # 创建记录
                    record = PowerRecord(
                        meter_id=meter.id,
                        record_date=record_date.date(),
                        consumption=consumption,
                        amount=amount,
                        peak_consumption=float(row.get('峰期用电量', 0) or 0),
                        valley_consumption=float(row.get('谷期用电量', 0) or 0),
                        import_batch=batch_id
                    )

                    db.session.add(record)
                    results['success'] += 1

                except Exception as e:
                    results['failed'] += 1
                    results['errors'].append(f'第{index+2}行: {str(e)}')

            # 提交事务
            if not validate_only:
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
            # 至少有3个sheet
            if len(excel_file.sheet_names) < 3:
                return False

            # 检查第一个sheet的列名
            first_sheet = pd.read_excel(excel_file, sheet_name=0, nrows=1)
            power_bureau_indicators = ['供电单位', '应收年月', '用户名称']

            # 如果包含这些特征列，认为是供电局格式
            has_indicators = sum(1 for col in power_bureau_indicators if col in first_sheet.columns)
            return has_indicators >= 2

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
                            '电表编号': df_sheet['用户编号'].astype(str),
                            '小区名称': sheet_community,
                            '电表位置': df_sheet['用电地址'],
                            '上月示数': df_sheet.get('上月示数', 0),
                            '本月示数': df_sheet.get('本月示数', 0),
                            '用电量': df_sheet['电量'],
                            '记录日期': pd.to_datetime(df_sheet['应收年月'].apply(parse_year_month)),
                            '电费金额': df_sheet['应收金额']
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
            '用户编号': ['3203006241468', '3203006241468', '3203006241472', '3203006241473'],
            '项目名称': ['示例小区', '示例小区', '示例小区', '示例小区'],
            '用电地址': ['1号楼配电间(电梯主)', '1号楼配电间(电梯备)', '2号楼配电间(照明)', '3号楼水泵房(主供)'],
            '上月示数': [5487.34, 0, 830.91, 2156.78],
            '本月示数': [5576.24, 0, 851.99, 2198.45],
            '电量': [88.90, 0, 21.08, 41.67],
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
                '字段名': ['用户编号', '项目名称', '用电地址', '上月示数', '本月示数', '电量', '费用所属月份', '应收金额'],
                '说明': [
                    '电表编号（必填）',
                    '小区名称（必填，系统会自动创建不存在的小区）',
                    '电表安装位置（必填，系统会根据位置自动推断电表类型）',
                    '上月电表读数（选填）',
                    '本月电表读数（选填）',
                    '本月用电量，单位kWh（必填）',
                    '费用所属月份，格式：2024-01-01（必填）',
                    '电费金额，单位元（必填）'
                ],
                '示例': [
                    '3203006241468',
                    '新翔家园',
                    '1号负一层配电间(电梯主)',
                    '5487.34',
                    '5576.24',
                    '88.90',
                    '2024-01-01',
                    '48.73'
                ]
            })
            instructions.to_excel(writer, index=False, sheet_name='填写说明')

            # 添加主备表说明sheet
            primary_backup_info = pd.DataFrame({
                '功能': ['主备表自动合并'],
                '说明': ['系统会自动识别相同电表编号但地址中包含主/备字样的记录，并将用电量和电费进行合并'],
                '识别关键词': ['主表关键词：主、主表、主供、主线\n备表关键词：备、备表、备供、备用、备线'],
                '合并规则': ['1. 相同电表编号 + 相同记录日期\n2. 地址中包含主/备关键词\n3. 用电量和电费自动求和\n4. 位置信息合并并标注"(主备合并)"'],
                '示例': ['电表编号：3203006241468\n地址1：1号楼配电间(电梯主) 用电量：88.90\n地址2：1号楼配电间(电梯备) 用电量：0\n合并后：1号楼配电间(电梯主备合并) 用电量：88.90']
            })
            primary_backup_info.to_excel(writer, index=False, sheet_name='主备表说明')

        output.seek(0)
        return output.getvalue()

