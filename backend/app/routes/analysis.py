from flask import Blueprint, request, jsonify, current_app
from datetime import datetime
import json
from app.services.import_service import ExcelImportService
from app.services.analysis_service import AnalysisService
from app.services.net_burden_service import NetBurdenAnalysisService
from app.services.export_service import ExportService
from app.services.anomaly_detection_service import AnomalyDetectionService
from app.services.power_import_workflow import PowerImportWorkflow
from app.utils.downloads import send_xlsx
from config import Config

bp = Blueprint('analysis', __name__)


@bp.route('/import/template', methods=['GET'])
def download_template():
    """下载导入模板"""
    try:
        # 使用新的模板导出方法
        template_bytes = ExcelImportService.export_template_to_bytes()

        return send_xlsx(
            template_bytes,
            ascii_name='power-data-import-template.xlsx',
            display_name='用电数据导入模板.xlsx',
        )

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/import/preview', methods=['POST'])
def preview_import():
    """Upload, normalize and persist a server-owned preview batch."""
    file = request.files.get('file')
    if file is None:
        return jsonify({'success': False, 'message': '没有上传文件'}), 400
    if not file.filename:
        return jsonify({'success': False, 'message': '文件名为空'}), 400

    try:
        mapping = json.loads(request.form.get('mapping', '{}'))
        if not isinstance(mapping, dict):
            raise ValueError
    except (TypeError, ValueError, json.JSONDecodeError):
        return jsonify({'success': False, 'message': '字段映射格式无效'}), 400

    payload, status_code = PowerImportWorkflow.preview(
        file,
        request.form.get('community_name'),
        current_app.config['UPLOAD_FOLDER'],
        mapping=mapping or None,
        sheet_name=request.form.get('sheet_name') or None,
    )
    return jsonify(payload), status_code

@bp.route('/import/confirm', methods=['POST'])
def confirm_import():
    """Confirm an immutable server-side preview by UUID batch id."""
    data = request.get_json(silent=True) or {}
    payload, status_code = PowerImportWorkflow.confirm(data.get('batch_id'))
    return jsonify(payload), status_code

@bp.route('/import/batches/<batch_id>', methods=['GET'])
def get_import_batch(batch_id):
    """Return batch and row status without exposing raw uploaded values."""
    payload, status_code = PowerImportWorkflow.batch_status(batch_id)
    return jsonify(payload), status_code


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

        return send_xlsx(
            file_path,
            ascii_name=f'anomaly-meter-list_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx',
            display_name=f'异常电表清单_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx',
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

        return send_xlsx(
            file_path,
            ascii_name=f'meter-health-scores_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx',
            display_name=f'电表健康度评分_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx',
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

        return send_xlsx(
            file_path,
            ascii_name=f'standardized-metrics_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx',
            display_name=f'标准化指标对比_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx',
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

        return send_xlsx(
            file_path,
            ascii_name=f'community-monthly-fee-report_{datetime.now().strftime("%Y%m%d")}.xlsx',
            display_name=filename,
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
