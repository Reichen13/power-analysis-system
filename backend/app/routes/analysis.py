from flask import Blueprint, request, jsonify, send_file
from werkzeug.utils import secure_filename
import os
from datetime import datetime
from app.services.import_service import ExcelImportService
from app.services.analysis_service import AnalysisService
from app.services.net_burden_service import NetBurdenAnalysisService
from app.services.export_service import ExportService
from app.services.anomaly_detection_service import AnomalyDetectionService
from config import Config

bp = Blueprint('analysis', __name__)


@bp.route('/import/template', methods=['GET'])
def download_template():
    """下载导入模板"""
    try:
        # 使用新的模板导出方法
        template_bytes = ExcelImportService.export_template_to_bytes()

        from io import BytesIO
        return send_file(
            BytesIO(template_bytes),
            as_attachment=True,
            download_name='用电数据导入模板.xlsx',
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/import/preview', methods=['POST'])
def preview_import():
    """预览导入数据"""
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': '没有上传文件'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'success': False, 'message': '文件名为空'}), 400

    if not ExcelImportService.allowed_file(file.filename):
        return jsonify({'success': False, 'message': '不支持的文件格式'}), 400

    try:
        # 获取可选的小区名称参数（用于供电局格式）
        community_name = request.form.get('community_name', None)

        # 保存临时文件
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp}_{filename}"
        filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
        file.save(filepath)

        # 解析文件（传递小区名称）
        result = ExcelImportService.parse_excel(filepath, sheet_name='all', community_name=community_name)

        if not result['success']:
            os.remove(filepath)
            return jsonify(result), 400

        df = result['data']
        preview = result['preview']
        is_new_format = preview.get('is_new_format', False)

        # 预处理：主备表合并预览
        merge_results = {'merged_records': 0, 'errors': []}
        df_merged = ExcelImportService._merge_primary_backup_meters(df.copy(), merge_results)

        # 构建预览记录列表
        records = []
        new_communities = set()
        new_meters = []

        # 加载现有小区和电表
        from app.models import Community, Meter
        existing_communities = {c.name: c.id for c in Community.query.all()}
        existing_meters = {str(m.meter_no): m for m in Meter.query.all()}

        for index, row in df_merged.iterrows():
            record = {
                'row_num': index + 2,  # Excel行号从2开始（1是表头）
                'meter_no': str(row.get('电表编号', '')),
                'community_name': str(row.get('小区名称', '')) if is_new_format else '',
                'location': str(row.get('电表位置', '')) if is_new_format else '',
                'consumption': float(row.get('用电量', 0) or 0),
                'amount': float(row.get('电费金额', 0) or 0),
                'valid': True,
                'errors': []
            }

            # 处理日期
            record_date = row.get('记录日期')
            if hasattr(record_date, 'strftime'):
                record['record_date'] = record_date.strftime('%Y-%m-%d')
            else:
                record['record_date'] = str(record_date)[:10] if record_date else ''

            # 验证
            if not record['meter_no']:
                record['valid'] = False
                record['errors'].append('电表编号为空')

            if record['consumption'] < 0:
                record['valid'] = False
                record['errors'].append('用电量不能为负数')

            if record['amount'] < 0:
                record['valid'] = False
                record['errors'].append('金额不能为负数')

            # 检查是否需要创建新小区/电表
            if is_new_format and record['valid']:
                comm_name = record['community_name']
                meter_no = record['meter_no']

                if comm_name and comm_name not in existing_communities:
                    new_communities.add(comm_name)

                if meter_no not in existing_meters:
                    location = record['location']
                    meter_type = ExcelImportService._infer_meter_type(location)
                    # 检查是否已添加到新电表列表
                    if not any(m['meter_no'] == meter_no for m in new_meters):
                        new_meters.append({
                            'meter_no': meter_no,
                            'community': comm_name,
                            'location': location,
                            'type': meter_type
                        })

            records.append(record)

        valid_count = sum(1 for r in records if r['valid'])
        invalid_count = len(records) - valid_count

        # 构建返回数据
        response_data = {
            'total': len(records),
            'valid': valid_count,
            'invalid': invalid_count,
            'new_communities': list(new_communities),
            'new_meters': new_meters,
            'records': records,
            'temp_file': filename,
            'merge_info': {
                'merged_records': merge_results['merged_records'],
                'merge_errors': merge_results['errors'],
                'original_total': len(df),
                'after_merge_total': len(df_merged)
            }
        }

        # 如果是多Sheet格式，添加额外信息
        if preview.get('is_multi_sheet', False):
            response_data['multi_sheet_info'] = {
                'is_multi_sheet': True,
                'sheet_count': preview.get('sheet_count', 0),
                'total_sheets': preview.get('total_sheets', 0),
                'error_sheets': preview.get('error_sheets', []),
                'community_name': preview.get('community_name', '')
            }

        return jsonify({
            'success': True,
            'data': response_data
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/import/confirm', methods=['POST'])
def confirm_import():
    """确认导入数据"""
    data = request.get_json()
    records = data.get('records', [])

    if not records:
        return jsonify({'success': False, 'message': '没有有效数据'}), 400

    try:
        # 从第一条记录获取temp_file（如果有的话）
        temp_file = None
        community_name = data.get('community_name', None)  # 获取小区名称

        if records and 'temp_file' in data:
            temp_file = data.get('temp_file')
        elif records and len(records) > 0:
            # 尝试从预览数据中获取
            temp_file = records[0].get('temp_file') if isinstance(records[0], dict) else None

        # 如果有临时文件，使用文件导入
        if temp_file:
            filepath = os.path.join(Config.UPLOAD_FOLDER, temp_file)
            if os.path.exists(filepath):
                parse_result = ExcelImportService.parse_excel(filepath, sheet_name='all', community_name=community_name)
                if parse_result['success']:
                    import_result = ExcelImportService.import_power_records(
                        parse_result['data'],
                        validate_only=False,
                        auto_create_meters=True
                    )
                    os.remove(filepath)
                    return jsonify({
                        'success': True,
                        'results': import_result.get('results', {})
                    })

        # 否则，从records直接导入
        from app.models import Community, Meter, PowerRecord
        from app import db
        import uuid

        results = {
            'success': 0,
            'failed': 0,
            'meters_created': 0,
            'communities_created': 0,
            'errors': []
        }

        batch_id = str(uuid.uuid4())[:8]

        # 缓存
        community_cache = {c.name: c.id for c in Community.query.all()}
        meter_cache = {str(m.meter_no): m for m in Meter.query.all()}

        for record in records:
            if not record.get('valid', True):
                continue

            try:
                meter_no = str(record.get('meter_no', '')).strip()
                if not meter_no:
                    results['failed'] += 1
                    results['errors'].append(f"行{record.get('row_num', '?')}: 电表编号为空")
                    continue

                meter = meter_cache.get(meter_no)

                # 如果电表不存在，创建新电表
                if not meter:
                    comm_name = str(record.get('community_name', '')).strip()
                    if comm_name:
                        if comm_name not in community_cache:
                            new_comm = Community(name=comm_name, area=0)  # 默认面积为0
                            db.session.add(new_comm)
                            db.session.flush()
                            community_cache[comm_name] = new_comm.id
                            results['communities_created'] += 1

                        comm_id = community_cache.get(comm_name)
                    else:
                        results['failed'] += 1
                        results['errors'].append(f"行{record.get('row_num', '?')}: 无法确定小区")
                        continue

                    location = str(record.get('location', '')).strip()
                    meter_type = ExcelImportService._infer_meter_type(location)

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

                # 解析日期
                record_date_str = record.get('record_date', '')
                if isinstance(record_date_str, str):
                    record_date = datetime.strptime(record_date_str[:10], '%Y-%m-%d').date()
                else:
                    record_date = record_date_str

                # 检查是否已存在
                existing = PowerRecord.query.filter_by(
                    meter_id=meter.id,
                    record_date=record_date
                ).first()

                if existing:
                    continue  # 跳过已存在的记录

                # 创建记录
                power_record = PowerRecord(
                    meter_id=meter.id,
                    record_date=record_date,
                    consumption=float(record.get('consumption', 0) or 0),
                    amount=float(record.get('amount', 0) or 0),
                    import_batch=batch_id
                )
                db.session.add(power_record)
                results['success'] += 1

            except Exception as e:
                results['failed'] += 1
                results['errors'].append(f"行{record.get('row_num', '?')}: {str(e)}")

        db.session.commit()

        return jsonify({
            'success': True,
            'results': results
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/meter/<int:meter_id>', methods=['GET'])
def analyze_meter(meter_id):
    """第一层分析：电表级别"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = AnalysisService.analyze_meter(meter_id, start_date, end_date)

    if not result['success']:
        return jsonify(result), 404

    return jsonify(result)


@bp.route('/community/<int:community_id>', methods=['GET'])
def analyze_community(community_id):
    """第二层分析：小区级别"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = AnalysisService.analyze_community(community_id, start_date, end_date)

    if not result['success']:
        return jsonify(result), 404

    return jsonify(result)


@bp.route('/net-burden/<int:community_id>', methods=['GET'])
def analyze_net_burden(community_id):
    """第三层分析：净负担分析"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = NetBurdenAnalysisService.analyze_net_burden(community_id, start_date, end_date)

    if not result['success']:
        return jsonify(result), 404

    return jsonify(result)


@bp.route('/net-burden/compare', methods=['GET'])
def compare_net_burden():
    """小区净负担对比"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = NetBurdenAnalysisService.compare_communities(start_date, end_date)

    if not result['success']:
        return jsonify(result), 404

    return jsonify(result)


@bp.route('/standardized-metrics', methods=['GET'])
def get_standardized_metrics():
    """第四层分析：标准化指标"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    community_ids = request.args.getlist('community_ids', type=int)  # 支持多个小区对比

    result = AnalysisService.calculate_standardized_metrics(
        start_date=start_date,
        end_date=end_date,
        community_ids=community_ids if community_ids else None
    )

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@bp.route('/anomalies/overview', methods=['GET'])
def get_anomalies_overview():
    """异常电表仪表盘：概览所有异常电表"""
    community_id = request.args.get('community_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    anomaly_level = request.args.get('anomaly_level')  # severe, moderate

    result = AnalysisService.get_anomalies_overview(
        community_id=community_id,
        start_date=start_date,
        end_date=end_date,
        anomaly_level=anomaly_level
    )

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@bp.route('/health-score/<int:meter_id>', methods=['GET'])
def get_meter_health_score(meter_id):
    """获取单个电表的健康度评分"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = AnalysisService.calculate_meter_health_score(
        meter_id=meter_id,
        start_date=start_date,
        end_date=end_date
    )

    if not result['success']:
        return jsonify(result), 404

    return jsonify(result)


@bp.route('/health-scores', methods=['GET'])
def get_all_health_scores():
    """获取所有电表的健康度评分"""
    community_id = request.args.get('community_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = AnalysisService.get_all_meters_health_scores(
        community_id=community_id,
        start_date=start_date,
        end_date=end_date
    )

    if not result['success']:
        return jsonify(result), 400

    return jsonify(result)


@bp.route('/export/anomaly-list', methods=['GET'])
def export_anomaly_list():
    """导出异常电表清单（Excel）"""
    try:
        community_id = request.args.get('community_id', type=int)
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        anomaly_level = request.args.get('anomaly_level')

        # 先获取数据
        result = AnalysisService.get_anomalies_overview(
            community_id=community_id,
            start_date=start_date,
            end_date=end_date,
            anomaly_level=anomaly_level
        )

        if not result['success']:
            return jsonify(result), 400

        # 生成Excel文件
        file_path = ExportService.export_anomaly_list_excel(
            anomaly_data=result['anomaly_meters'],
            statistics=result['statistics']
        )

        return send_file(
            file_path,
            as_attachment=True,
            download_name=f'异常电表清单_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        )

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/export/health-scores', methods=['GET'])
def export_health_scores():
    """导出健康度评分报表（Excel）"""
    try:
        community_id = request.args.get('community_id', type=int)
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')

        # 先获取数据
        result = AnalysisService.get_all_meters_health_scores(
            community_id=community_id,
            start_date=start_date,
            end_date=end_date
        )

        if not result['success']:
            return jsonify(result), 400

        # 生成Excel文件
        file_path = ExportService.export_health_score_excel(
            health_scores=result['health_scores'],
            statistics=result['statistics']
        )

        return send_file(
            file_path,
            as_attachment=True,
            download_name=f'电表健康度评分_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        )

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/export/standardized-metrics', methods=['GET'])
def export_standardized_metrics():
    """导出标准化指标对比（Excel）"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        community_ids = request.args.getlist('community_ids', type=int)

        # 先获取数据
        result = AnalysisService.calculate_standardized_metrics(
            start_date=start_date,
            end_date=end_date,
            community_ids=community_ids if community_ids else None
        )

        if not result['success']:
            return jsonify(result), 400

        # 生成Excel文件
        file_path = ExportService.export_standardized_metrics_excel(
            community_metrics=result['community_metrics'],
            overall_stats=result.get('overall_stats', {})
        )

        return send_file(
            file_path,
            as_attachment=True,
            download_name=f'标准化指标对比_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        )

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/export/community-monthly-report', methods=['GET'])
def export_community_monthly_report():
    """导出小区所有电表月度电费汇总表"""
    try:
        community_id = request.args.get('community_id', type=int)
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')

        if not community_id:
            return jsonify({'success': False, 'message': '缺少必要参数: community_id'}), 400

        # 获取报表数据
        result = AnalysisService.get_community_monthly_report(
            community_id=community_id,
            start_date=start_date,
            end_date=end_date
        )

        if not result['success']:
            return jsonify(result), 400

        # 生成Excel文件
        file_path = ExportService.export_community_monthly_excel(result)

        filename = f"{result['community_name']}_月度电费汇总_{datetime.now().strftime('%Y%m%d')}.xlsx"

        return send_file(
            file_path,
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        return jsonify({'success': False, 'message': f'导出失败: {str(e)}'}), 500


@bp.route('/anomaly-config', methods=['GET'])
def get_anomaly_config():
    """获取异常检测配置信息（阈值、原因分类等）"""
    return jsonify({
        'success': True,
        'config': {
            'default_threshold': Config.ANOMALY_THRESHOLD,
            'meter_type_thresholds': Config.METER_TYPE_THRESHOLDS,
            'seasonal_groups': Config.SEASONAL_GROUPS,
            'business_rules': Config.BUSINESS_RULES,
            'root_cause_categories': AnomalyDetectionService.ROOT_CAUSE_CATEGORIES
        }
    })


@bp.route('/anomaly-config/thresholds', methods=['PUT'])
def update_anomaly_thresholds():
    """更新电表类型阈值配置（运行时修改，重启后恢复默认）"""
    data = request.get_json()
    meter_type = data.get('meter_type')
    threshold = data.get('threshold')

    if not meter_type or threshold is None:
        return jsonify({'success': False, 'message': '缺少必要参数'}), 400

    if not isinstance(threshold, (int, float)) or threshold <= 0:
        return jsonify({'success': False, 'message': '阈值必须为正数'}), 400

    # 运行时更新配置
    Config.METER_TYPE_THRESHOLDS[meter_type] = float(threshold)

    return jsonify({
        'success': True,
        'message': f'已更新 {meter_type} 的阈值为 {threshold}',
        'current_thresholds': Config.METER_TYPE_THRESHOLDS
    })
