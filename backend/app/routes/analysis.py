from flask import Blueprint, request, jsonify, send_file
from werkzeug.utils import secure_filename
import os
from datetime import datetime
from app.services.import_service import ExcelImportService
from app.services.analysis_service import AnalysisService
from app.services.net_burden_service import NetBurdenAnalysisService
from app.services.export_service import ExportService
from config import Config

bp = Blueprint('analysis', __name__)


@bp.route('/import/template', methods=['GET'])
def download_template():
    """下载导入模板"""
    try:
        df = ExcelImportService.get_import_template()

        template_path = os.path.join(Config.EXPORT_DIR, 'import_template.xlsx')
        df.to_excel(template_path, index=False)

        return send_file(template_path, as_attachment=True, download_name='电表数据导入模板.xlsx')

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
        # 保存临时文件
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp}_{filename}"
        filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
        file.save(filepath)

        # 解析文件
        result = ExcelImportService.parse_excel(filepath)

        if not result['success']:
            os.remove(filepath)
            return jsonify(result), 400

        # 验证数据
        validation = ExcelImportService.import_power_records(result['data'], validate_only=True)

        return jsonify({
            'success': True,
            'preview': result['preview'],
            'validation': validation['results'],
            'temp_file': filename
        })

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/import/confirm', methods=['POST'])
def confirm_import():
    """确认导入数据"""
    data = request.get_json()
    temp_file = data.get('temp_file')

    if not temp_file:
        return jsonify({'success': False, 'message': '缺少临时文件名'}), 400

    filepath = os.path.join(Config.UPLOAD_FOLDER, temp_file)

    if not os.path.exists(filepath):
        return jsonify({'success': False, 'message': '临时文件不存在'}), 400

    try:
        # 解析并导入
        parse_result = ExcelImportService.parse_excel(filepath)

        if not parse_result['success']:
            return jsonify(parse_result), 400

        import_result = ExcelImportService.import_power_records(parse_result['data'])

        # 删除临时文件
        os.remove(filepath)

        return jsonify(import_result)

    except Exception as e:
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
