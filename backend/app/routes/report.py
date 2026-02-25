"""
报表导出API路由
"""

from flask import Blueprint, request, jsonify, send_file
from app.services.report_service import ReportService
import io
import traceback

bp = Blueprint('report', __name__, url_prefix='/api/report')


@bp.route('/summary', methods=['GET'])
def get_summary_report():
    """获取综合汇总报表数据"""
    try:
        community_id = request.args.get('community_id', type=int)
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')

        print(f"[Report API] 请求参数: community_id={community_id}, start_date={start_date}, end_date={end_date}")

        result = ReportService.generate_summary_report(
            community_id=community_id,
            start_date=start_date,
            end_date=end_date
        )

        if not result['success']:
            print(f"[Report API] 生成失败: {result.get('message')}")
            return jsonify(result), 400

        print(f"[Report API] 生成成功")
        return jsonify(result)

    except Exception as e:
        error_msg = f"报表生成异常: {str(e)}"
        print(f"[Report API] {error_msg}")
        traceback.print_exc()
        return jsonify({'success': False, 'message': error_msg}), 500


@bp.route('/export/excel', methods=['GET'])
def export_excel():
    """导出Excel报表"""
    community_id = request.args.get('community_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    # 生成报表数据
    result = ReportService.generate_summary_report(
        community_id=community_id,
        start_date=start_date,
        end_date=end_date
    )

    if not result['success']:
        return jsonify(result), 400

    try:
        # 导出为Excel
        excel_content = ReportService.export_to_excel(result['data'])

        # 生成文件名
        from datetime import datetime
        filename = f"电耗分析报表_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

        return send_file(
            io.BytesIO(excel_content),
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
