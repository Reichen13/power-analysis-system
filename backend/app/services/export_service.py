"""
数据导出服务

支持导出格式：
- Excel (.xlsx): 异常清单、健康度报表、标准化指标对比
- PDF (.pdf): 月度报告、年度总结

作者：Claude Code
日期：2026-02-06
"""

import os
from datetime import datetime
from io import BytesIO
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows

# PDF导出功能（待实现时取消注释，需先安装：pip install reportlab）
# from reportlab.lib import colors
# from reportlab.lib.pagesizes import A4, letter
# from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
# from reportlab.lib.units import inch
# from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
# from reportlab.pdfbase import pdfmetrics
# from reportlab.pdfbase.ttfonts import TTFont
# from reportlab.lib.enums import TA_CENTER, TA_LEFT


class ExportService:
    """数据导出服务类"""

    @staticmethod
    def export_anomaly_list_excel(anomaly_data, statistics):
        """
        导出异常电表清单（Excel格式）

        Args:
            anomaly_data: 异常电表数据列表
            statistics: 统计数据

        Returns:
            BytesIO: Excel文件的字节流
        """
        # 创建工作簿
        wb = Workbook()
        ws = wb.active
        ws.title = "异常电表清单"

        # 设置标题
        ws['A1'] = '异常电表清单'
        ws['A1'].font = Font(size=16, bold=True)
        ws['A1'].alignment = Alignment(horizontal='center')
        ws.merge_cells('A1:L1')

        # 添加统计信息
        row = 3
        stats_data = [
            ['统计信息', ''],
            ['总电表数', statistics.get('total_meters', 0)],
            ['异常电表数', statistics.get('anomaly_meters', 0)],
            ['异常率', f"{statistics.get('anomaly_rate', 0)}%"],
            ['异常用电量', f"{statistics.get('anomaly_consumption', 0)} kWh"],
            ['异常电费', f"{statistics.get('anomaly_amount', 0)} 元"],
        ]

        for data in stats_data:
            ws.cell(row, 1, data[0]).font = Font(bold=True)
            ws.cell(row, 2, data[1])
            row += 1

        row += 1  # 空行

        # 表头
        headers = ['电表编号', '电表类型', '位置', '所属小区', '异常次数', '最近异常等级',
                   '最近异常时间', '最近异常值(kWh)', 'Z-Score', '总用电量(kWh)', '总电费(元)', '主要原因']

        for col, header in enumerate(headers, 1):
            cell = ws.cell(row, col, header)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
            cell.alignment = Alignment(horizontal='center')

        row += 1

        # 数据行
        for meter in anomaly_data:
            # 获取主要原因
            primary_reason = '-'
            if meter.get('anomalies') and len(meter['anomalies']) > 0:
                latest = meter['anomalies'][-1]
                primary_reason = latest.get('primary_reason', '-')

            data = [
                meter.get('meter_no', ''),
                meter.get('meter_type', ''),
                meter.get('location', ''),
                meter.get('community_name', ''),
                meter.get('anomaly_count', 0),
                '严重' if meter.get('latest_anomaly_level') == 'severe' else '中度',
                meter.get('latest_anomaly_date', ''),
                round(meter.get('latest_anomaly_consumption', 0), 2),
                meter.get('latest_anomaly_z_score', 0),
                round(meter.get('total_consumption', 0), 2),
                round(meter.get('total_amount', 0), 2),
                primary_reason
            ]

            for col, value in enumerate(data, 1):
                ws.cell(row, col, value)
            row += 1

        # 调整列宽
        column_widths = [15, 12, 20, 12, 10, 12, 15, 15, 10, 15, 12, 20]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[chr(64 + col)].width = width

        # 添加边框
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )

        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, min_col=1, max_col=len(headers)):
            for cell in row:
                cell.border = thin_border

        # 保存到文件
        from config import Config
        os.makedirs(Config.EXPORT_DIR, exist_ok=True)
        filename = f'anomaly_list_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        file_path = os.path.join(Config.EXPORT_DIR, filename)
        wb.save(file_path)
        return file_path

    @staticmethod
    def export_health_score_excel(health_scores, statistics):
        """
        导出健康度评分报表（Excel格式）

        Args:
            health_scores: 健康度评分数据列表
            statistics: 统计数据

        Returns:
            BytesIO: Excel文件的字节流
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "健康度评分报表"

        # 标题
        ws['A1'] = '电表健康度评分报表'
        ws['A1'].font = Font(size=16, bold=True)
        ws['A1'].alignment = Alignment(horizontal='center')
        ws.merge_cells('A1:J1')

        # 统计信息
        row = 3
        stats_data = [
            ['统计信息', ''],
            ['总电表数', statistics.get('total_meters', 0)],
            ['平均分', statistics.get('avg_score', 0)],
            ['健康(80-100分)', statistics.get('healthy_count', 0)],
            ['关注(60-79分)', statistics.get('attention_count', 0)],
            ['预警(40-59分)', statistics.get('warning_count', 0)],
            ['异常(0-39分)', statistics.get('abnormal_count', 0)],
        ]

        for data in stats_data:
            ws.cell(row, 1, data[0]).font = Font(bold=True)
            ws.cell(row, 2, data[1])
            row += 1

        row += 1

        # 表头
        headers = ['排名', '电表编号', '电表类型', '综合得分', '健康等级',
                   '稳定性', '合理性', '经济性', '趋势性', '平均用电量(kWh)']

        for col, header in enumerate(headers, 1):
            cell = ws.cell(row, col, header)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill(start_color='70AD47', end_color='70AD47', fill_type='solid')
            cell.alignment = Alignment(horizontal='center')

        row += 1

        # 数据行
        for rank, score in enumerate(health_scores, 1):
            data = [
                rank,
                score.get('meter_no', ''),
                score.get('meter_type', ''),
                score.get('total_score', 0),
                score.get('health_label', ''),
                score.get('score_breakdown', {}).get('stability', {}).get('score', 0),
                score.get('score_breakdown', {}).get('rationality', {}).get('score', 0),
                score.get('score_breakdown', {}).get('economy', {}).get('score', 0),
                score.get('score_breakdown', {}).get('trend', {}).get('score', 0),
                round(score.get('statistics', {}).get('mean_consumption', 0), 2)
            ]

            for col, value in enumerate(data, 1):
                cell = ws.cell(row, col, value)
                # 根据健康等级设置颜色
                if col == 5:  # 健康等级列
                    if score.get('health_level') == 'healthy':
                        cell.fill = PatternFill(start_color='C6EFCE', end_color='C6EFCE', fill_type='solid')
                    elif score.get('health_level') == 'attention':
                        cell.fill = PatternFill(start_color='FFEB9C', end_color='FFEB9C', fill_type='solid')
                    elif score.get('health_level') == 'warning':
                        cell.fill = PatternFill(start_color='FFC7CE', end_color='FFC7CE', fill_type='solid')
            row += 1

        # 调整列宽
        column_widths = [8, 15, 12, 10, 12, 10, 10, 10, 10, 15]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[chr(64 + col)].width = width

        # 添加边框
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )

        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, min_col=1, max_col=len(headers)):
            for cell in row:
                cell.border = thin_border

        # 保存到文件
        from config import Config
        os.makedirs(Config.EXPORT_DIR, exist_ok=True)
        filename = f'health_scores_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        file_path = os.path.join(Config.EXPORT_DIR, filename)
        wb.save(file_path)
        return file_path

    @staticmethod
    def export_standardized_metrics_excel(community_metrics, overall_stats):
        """
        导出标准化指标对比报表（Excel格式）

        Args:
            community_metrics: 小区指标数据列表
            overall_stats: 整体统计数据

        Returns:
            BytesIO: Excel文件的字节流
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "标准化指标对比"

        # 标题
        ws['A1'] = '标准化指标对比报表'
        ws['A1'].font = Font(size=16, bold=True)
        ws['A1'].alignment = Alignment(horizontal='center')
        ws.merge_cells('A1:J1')

        # 整体统计
        row = 3
        stats_data = [
            ['整体统计', ''],
            ['小区总数', overall_stats.get('total_communities', 0)],
            ['总管理面积', f"{overall_stats.get('total_area', 0)} ㎡"],
            ['总用电量', f"{overall_stats.get('total_consumption', 0)} kWh"],
            ['总电费', f"{overall_stats.get('total_amount', 0)} 元"],
            ['平均单位面积用电', f"{overall_stats.get('avg_consumption_per_sqm', 0)} kWh/㎡"],
            ['平均单位面积电费', f"{overall_stats.get('avg_amount_per_sqm', 0)} 元/㎡"],
        ]

        for data in stats_data:
            ws.cell(row, 1, data[0]).font = Font(bold=True)
            ws.cell(row, 2, data[1])
            row += 1

        row += 1

        # 表头
        headers = ['排名', '小区名称', '建筑类型', '管理面积(㎡)', '电表数量',
                   '总用电量(kWh)', '总电费(元)', '单位面积用电(kWh/㎡)',
                   '单位面积电费(元/㎡)', '平均单价(元/kWh)']

        for col, header in enumerate(headers, 1):
            cell = ws.cell(row, col, header)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill(start_color='5B9BD5', end_color='5B9BD5', fill_type='solid')
            cell.alignment = Alignment(horizontal='center')

        row += 1

        # 数据行
        for metric in community_metrics:
            data = [
                metric.get('rank_by_amount_per_sqm', 0),
                metric.get('community_name', ''),
                metric.get('building_type', ''),
                round(metric.get('area', 0), 2),
                metric.get('meter_count', 0),
                round(metric.get('total_consumption', 0), 2),
                round(metric.get('total_amount', 0), 2),
                round(metric.get('consumption_per_sqm', 0), 2),
                round(metric.get('amount_per_sqm', 0), 2),
                round(metric.get('avg_unit_price', 0), 4)
            ]

            for col, value in enumerate(data, 1):
                cell = ws.cell(row, col, value)
                # 标记前三名
                if col == 1 and value <= 3:
                    if value == 1:
                        cell.fill = PatternFill(start_color='FFC000', end_color='FFC000', fill_type='solid')
                    elif value == 2:
                        cell.fill = PatternFill(start_color='C0C0C0', end_color='C0C0C0', fill_type='solid')
                    elif value == 3:
                        cell.fill = PatternFill(start_color='CD7F32', end_color='CD7F32', fill_type='solid')
            row += 1

        # 调整列宽
        column_widths = [8, 15, 12, 12, 10, 15, 12, 18, 18, 15]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[chr(64 + col)].width = width

        # 添加边框
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )

        for row in ws.iter_rows(min_row=3, max_row=ws.max_row, min_col=1, max_col=len(headers)):
            for cell in row:
                cell.border = thin_border

        # 保存到文件
        from config import Config
        os.makedirs(Config.EXPORT_DIR, exist_ok=True)
        filename = f'standardized_metrics_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        file_path = os.path.join(Config.EXPORT_DIR, filename)
        wb.save(file_path)
        return file_path

    @staticmethod
    def export_community_monthly_excel(report_data):
        """
        导出小区月度费用汇总表（Excel格式）

        Args:
            report_data: get_community_monthly_report 返回的数据字典

        Returns:
            str: 生成文件的路径
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "月度电费汇总"

        community_name = report_data.get('community_name', '未知小区')
        months = report_data.get('months', [])
        rows = report_data.get('rows', [])

        from openpyxl.utils import get_column_letter

        # 1. 标题
        ws['A1'] = f'{community_name} 电费月度汇总表'
        ws['A1'].font = Font(size=16, bold=True)
        ws['A1'].alignment = Alignment(horizontal='center')
        # 合并单元格：基础列(3) + 月份列 + 合计列(1)
        last_col_idx = 3 + len(months) + 1
        last_col_letter = get_column_letter(last_col_idx)
        ws.merge_cells(f'A1:{last_col_letter}1')

        # 2. 表头
        headers = ['电表编号', '用电地址/项目', '电表类型'] + months + ['合计']
        current_row = 3
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(current_row, col, header)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
            cell.alignment = Alignment(horizontal='center', vertical='center')
            
        current_row += 1

        # 3. 数据行
        for data_row in rows:
            # 基础数据
            ws.cell(current_row, 1, data_row['meter_no'])
            ws.cell(current_row, 2, data_row['location'])
            ws.cell(current_row, 3, data_row['meter_type'])
            
            # 月份月份数据
            col_idx = 4
            for m in months:
                amount = data_row['monthly_amounts'].get(m, 0)
                ws.cell(current_row, col_idx, round(amount, 2))
                col_idx += 1
            
            # 合计
            ws.cell(current_row, col_idx, round(data_row['total_amount'], 2))
            current_row += 1

        # 4. 底部合计行
        ws.cell(current_row, 1, '合计')
        ws.merge_cells(f'A{current_row}:C{current_row}')
        ws.cell(current_row, 1).font = Font(bold=True)
        ws.cell(current_row, 1).alignment = Alignment(horizontal='right')

        col_idx = 4
        for m in months:
            total_m = sum(r['monthly_amounts'].get(m, 0) for r in rows)
            ws.cell(current_row, col_idx, round(total_m, 2)).font = Font(bold=True)
            col_idx += 1
        
        grand_total = sum(r['total_amount'] for r in rows)
        ws.cell(current_row, col_idx, round(grand_total, 2)).font = Font(bold=True)

        # 5. 样式调整
        # 调整列宽
        ws.column_dimensions['A'].width = 25 # 编号
        ws.column_dimensions['B'].width = 35 # 地址
        ws.column_dimensions['C'].width = 15 # 类型
        
        # 月份列宽
        for i in range(len(months) + 1):
            col_letter = get_column_letter(4 + i)
            ws.column_dimensions[col_letter].width = 12

        # 边框
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )

        for r in range(3, current_row + 1):
            for c in range(1, last_col_idx + 1):
                ws.cell(r, c).border = thin_border

        # 6. 保存
        from config import Config
        os.makedirs(Config.EXPORT_DIR, exist_ok=True)
        filename = f'community_monthly_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        file_path = os.path.join(Config.EXPORT_DIR, filename)
        wb.save(file_path)
        return file_path
