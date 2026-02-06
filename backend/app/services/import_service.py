import pandas as pd
from datetime import datetime
from app import db
from app.models import PowerRecord, Meter
import uuid


class ExcelImportService:
    """Excel导入服务"""

    @staticmethod
    def allowed_file(filename):
        """检查文件扩展名"""
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in {'xlsx', 'xls'}

    @staticmethod
    def parse_excel(file_path, sheet_name=0):
        """
        解析Excel文件

        预期格式：
        列1: 电表编号
        列2: 记录日期（yyyy-mm格式）
        列3: 用电量（kWh）
        列4: 电费金额（元）
        列5: 峰期用电量（可选）
        列6: 谷期用电量（可选）
        """
        try:
            df = pd.read_excel(file_path, sheet_name=sheet_name)

            # 检查必需的列
            required_columns = ['电表编号', '记录日期', '用电量', '电费金额']
            for col in required_columns:
                if col not in df.columns:
                    return {'success': False, 'message': f'缺少必需列: {col}'}

            # 数据预览
            preview = {
                'total_rows': len(df),
                'columns': df.columns.tolist(),
                'sample_data': df.head(5).to_dict('records')
            }

            return {'success': True, 'data': df, 'preview': preview}

        except Exception as e:
            return {'success': False, 'message': f'解析Excel失败: {str(e)}'}

    @staticmethod
    def import_power_records(df, validate_only=False):
        """
        导入用电记录

        Args:
            df: pandas DataFrame
            validate_only: 仅验证不导入

        Returns:
            dict: 导入结果
        """
        try:
            results = {
                'success': 0,
                'failed': 0,
                'skipped': 0,
                'errors': []
            }

            batch_id = str(uuid.uuid4())[:8]

            for index, row in df.iterrows():
                try:
                    # 获取电表编号
                    meter_no = str(row['电表编号']).strip()
                    meter = Meter.query.filter_by(meter_no=meter_no).first()

                    if not meter:
                        results['failed'] += 1
                        results['errors'].append(f'第{index+2}行: 电表编号 {meter_no} 不存在')
                        continue

                    # 解析日期
                    record_date = pd.to_datetime(row['记录日期'])

                    # 检查是否已存在
                    existing = PowerRecord.query.filter_by(
                        meter_id=meter.id,
                        record_date=record_date.date()
                    ).first()

                    if existing:
                        results['skipped'] += 1
                        results['errors'].append(f'第{index+2}行: 记录已存在')
                        continue

                    # 验证数值
                    consumption = float(row['用电量'])
                    amount = float(row['电费金额'])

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
    def get_import_template():
        """生成导入模板"""
        template_data = {
            '电表编号': ['M001', 'M002'],
            '记录日期': ['2024-01', '2024-01'],
            '用电量': [1000.5, 1200.8],
            '电费金额': [650.32, 780.50],
            '峰期用电量': [600.0, 700.0],
            '谷期用电量': [400.5, 500.8]
        }

        df = pd.DataFrame(template_data)
        return df
