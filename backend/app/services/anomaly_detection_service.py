"""
升级版异常检测服务

核心改进：
1. 季节性基准计算 - 按月份分组统计，避免季节性误报
2. 电表类型差异化阈值 - 不同类型电表使用不同灵敏度
3. IQR四分位距辅助检测 - 增强对极端值的鲁棒性
4. 渐进式异常检测 - 识别缓慢增长的异常
5. 业务规则校验 - 基于业务逻辑的合理性检查
6. 根本原因分类 - 区分季节性、设备故障、人为因素等
"""

import numpy as np
from datetime import datetime
from dateutil.relativedelta import relativedelta
from collections import defaultdict
from config import Config


class AnomalyDetectionService:
    """升级版异常检测服务"""

    # 根本原因分类
    ROOT_CAUSE_CATEGORIES = {
        'seasonal': {
            'label': '季节性因素',
            'description': '正常的季节性波动，通常无需处理',
            'action_required': False,
            'subcategories': ['normal_seasonal', 'extreme_weather', 'holiday_effect']
        },
        'equipment': {
            'label': '设备因素',
            'description': '设备相关问题，需要检修或更换',
            'action_required': True,
            'subcategories': ['equipment_fault', 'equipment_aging', 'parameter_abnormal', 'new_equipment']
        },
        'human': {
            'label': '人为因素',
            'description': '人为操作导致的异常',
            'action_required': True,
            'subcategories': ['unauthorized_use', 'temporary_construction', 'data_entry_error']
        },
        'management': {
            'label': '管理因素',
            'description': '管理或计费相关变化',
            'action_required': False,
            'subcategories': ['billing_change', 'price_adjustment', 'meter_reading_cycle']
        },
        'unknown': {
            'label': '待确认',
            'description': '需要现场核查确认原因',
            'action_required': True,
            'subcategories': ['unknown']
        }
    }

    @staticmethod
    def detect_anomalies_enhanced(records, meter_type='其他', community_area=None):
        """
        增强版异常检测

        Args:
            records: 用电记录列表（需包含record_date, consumption, amount属性）
            meter_type: 电表类型
            community_area: 小区面积（用于业务规则校验）

        Returns:
            list: 异常记录列表，包含详细的原因分析
        """
        if len(records) < 3:
            return []

        # 获取该类型电表的阈值
        threshold = Config.METER_TYPE_THRESHOLDS.get(meter_type, Config.ANOMALY_THRESHOLD)

        consumptions = np.array([r.consumption for r in records])
        dates = [r.record_date for r in records]

        # 1. 计算季节性基准
        seasonal_stats = AnomalyDetectionService._calculate_seasonal_baseline(records)

        # 2. 计算全局统计量
        global_mean = np.mean(consumptions)
        global_std = np.std(consumptions)

        # 3. 计算IQR（四分位距）
        q1, q3 = np.percentile(consumptions, [25, 75])
        iqr = q3 - q1
        iqr_lower = q1 - 1.5 * iqr
        iqr_upper = q3 + 1.5 * iqr

        # 4. 检测渐进式趋势
        trend_info = AnomalyDetectionService._detect_gradual_trend(consumptions)

        anomalies = []

        for i, record in enumerate(records):
            consumption = record.consumption
            month = record.record_date.month
            record_date = record.record_date

            # 获取季节性基准
            season_key = AnomalyDetectionService._get_season(month)
            if season_key in seasonal_stats and seasonal_stats[season_key]['count'] >= 2:
                baseline_mean = seasonal_stats[season_key]['mean']
                baseline_std = seasonal_stats[season_key]['std']
            else:
                baseline_mean = global_mean
                baseline_std = global_std

            # 计算Z-Score（基于季节性基准）
            z_score = abs((consumption - baseline_mean) / baseline_std) if baseline_std > 0 else 0

            # 计算全局Z-Score（用于对比）
            global_z_score = abs((consumption - global_mean) / global_std) if global_std > 0 else 0

            # 判断是否异常
            is_anomaly = False
            anomaly_sources = []  # 记录触发异常的来源

            # 检测1：季节性Z-Score超阈值
            if z_score > threshold:
                is_anomaly = True
                anomaly_sources.append('seasonal_zscore')

            # 检测2：IQR异常（极端值）
            if consumption < iqr_lower or consumption > iqr_upper:
                is_anomaly = True
                anomaly_sources.append('iqr_outlier')

            # 检测3：业务规则校验
            business_violation = AnomalyDetectionService._check_business_rules(
                consumption, meter_type, community_area
            )
            if business_violation:
                is_anomaly = True
                anomaly_sources.append('business_rule')

            # 检测4：渐进式异常（趋势恶化）
            if trend_info['is_deteriorating'] and i >= len(records) - 3:
                # 最近3个月且趋势恶化
                if consumption > global_mean * 1.2:
                    is_anomaly = True
                    anomaly_sources.append('gradual_increase')

            if not is_anomaly:
                continue

            # 构建异常记录
            anomaly = {
                'date': record_date.strftime('%Y-%m'),
                'consumption': consumption,
                'amount': record.amount if hasattr(record, 'amount') else 0,
                'z_score': round(z_score, 2),
                'global_z_score': round(global_z_score, 2),
                'baseline_mean': round(baseline_mean, 2),
                'baseline_std': round(baseline_std, 2),
                'threshold_used': threshold,
                'anomaly_sources': anomaly_sources,
                'level': AnomalyDetectionService._determine_severity(z_score, threshold, anomaly_sources)
            }

            # 原因分析
            reasons = AnomalyDetectionService._analyze_reasons(
                records, i, consumption, baseline_mean, global_mean,
                z_score, global_z_score, threshold, anomaly_sources,
                seasonal_stats, trend_info
            )

            anomaly['reasons'] = reasons
            anomaly['primary_reason'] = reasons[0] if reasons else None

            # 根本原因分类建议
            root_cause = AnomalyDetectionService._suggest_root_cause(reasons, anomaly_sources)
            anomaly['suggested_root_cause'] = root_cause
            anomaly['action_required'] = AnomalyDetectionService.ROOT_CAUSE_CATEGORIES.get(
                root_cause['category'], {}
            ).get('action_required', True)

            anomalies.append(anomaly)

        return anomalies

    @staticmethod
    def _calculate_seasonal_baseline(records):
        """计算季节性基准（按季度分组）"""
        seasonal_data = defaultdict(list)

        for record in records:
            month = record.record_date.month
            season = AnomalyDetectionService._get_season(month)
            seasonal_data[season].append(record.consumption)

        seasonal_stats = {}
        for season, values in seasonal_data.items():
            if len(values) >= 1:
                seasonal_stats[season] = {
                    'mean': np.mean(values),
                    'std': np.std(values) if len(values) > 1 else np.mean(values) * 0.1,
                    'count': len(values),
                    'min': min(values),
                    'max': max(values)
                }

        return seasonal_stats

    @staticmethod
    def _get_season(month):
        """根据月份获取季节"""
        for season, months in Config.SEASONAL_GROUPS.items():
            if month in months:
                return season
        return 'unknown'

    @staticmethod
    def _detect_gradual_trend(consumptions):
        """检测渐进式趋势（缓慢增长）"""
        if len(consumptions) < 6:
            return {'is_deteriorating': False, 'trend_rate': 0}

        # 计算前半段和后半段的平均值
        mid = len(consumptions) // 2
        first_half = np.mean(consumptions[:mid])
        second_half = np.mean(consumptions[mid:])

        # 计算增长率
        if first_half > 0:
            trend_rate = (second_half - first_half) / first_half
        else:
            trend_rate = 0

        # 计算线性回归斜率
        x = np.arange(len(consumptions))
        slope = np.polyfit(x, consumptions, 1)[0]
        monthly_growth_rate = slope / np.mean(consumptions) if np.mean(consumptions) > 0 else 0

        return {
            'is_deteriorating': trend_rate > 0.15 or monthly_growth_rate > 0.03,
            'trend_rate': round(trend_rate * 100, 2),
            'monthly_growth_rate': round(monthly_growth_rate * 100, 2),
            'first_half_avg': round(first_half, 2),
            'second_half_avg': round(second_half, 2)
        }

    @staticmethod
    def _check_business_rules(consumption, meter_type, community_area=None):
        """业务规则校验"""
        rules = Config.BUSINESS_RULES.get(meter_type, Config.BUSINESS_RULES['其他'])

        violations = []

        # 检查绝对值范围
        if consumption < rules['min']:
            violations.append({
                'rule': 'min_threshold',
                'message': f'用电量{consumption}kWh低于最小阈值{rules["min"]}kWh，可能存在计量问题'
            })

        if consumption > rules['max']:
            violations.append({
                'rule': 'max_threshold',
                'message': f'用电量{consumption}kWh超过最大阈值{rules["max"]}kWh，数据可能异常'
            })

        # 检查单位面积用电量
        if community_area and community_area > 0:
            per_sqm = consumption / community_area
            if per_sqm > rules['per_sqm_max']:
                violations.append({
                    'rule': 'per_sqm_threshold',
                    'message': f'单位面积用电量{per_sqm:.2f}kWh/㎡超过阈值{rules["per_sqm_max"]}kWh/㎡'
                })

        return violations if violations else None

    @staticmethod
    def _determine_severity(z_score, threshold, anomaly_sources):
        """确定异常严重程度"""
        # 多个来源触发 = 更严重
        source_count = len(anomaly_sources)

        if z_score > threshold * 2 or source_count >= 3:
            return 'critical'  # 严重
        elif z_score > threshold * 1.5 or source_count >= 2:
            return 'severe'    # 较重
        elif z_score > threshold:
            return 'moderate'  # 中度
        else:
            return 'mild'      # 轻度

    @staticmethod
    def _analyze_reasons(records, index, consumption, baseline_mean, global_mean,
                         z_score, global_z_score, threshold, anomaly_sources,
                         seasonal_stats, trend_info):
        """分析异常原因"""
        reasons = []
        consumptions = [r.consumption for r in records]

        # 1. 季节性异常判断
        if 'seasonal_zscore' in anomaly_sources and z_score > threshold:
            # 检查是否为正常季节性波动
            month = records[index].record_date.month
            season = AnomalyDetectionService._get_season(month)

            # 如果全局Z-Score正常但季节性Z-Score异常，可能是季节性因素
            if global_z_score < threshold * 0.8:
                reasons.append({
                    'type': 'seasonal_normal',
                    'category': 'seasonal',
                    'reason': '季节性波动',
                    'description': f'当前为{season}季节，用电量在该季节的正常范围内波动',
                    'confidence': 0.8,
                    'action_suggestion': '无需处理，属于正常季节性变化'
                })
            else:
                reasons.append({
                    'type': 'seasonal_abnormal',
                    'category': 'unknown',
                    'reason': '超出季节性范围',
                    'description': f'用电量{consumption}kWh超出{season}季节正常范围（基准{baseline_mean:.0f}±{baseline_mean*0.3:.0f}kWh）',
                    'confidence': 0.7,
                    'action_suggestion': '建议核查是否有设备异常或使用变化'
                })

        # 2. 持续高耗用检测
        if index >= 2:
            recent = consumptions[max(0, index-2):index+1]
            if all(c > global_mean * 1.1 for c in recent):
                reasons.append({
                    'type': 'continuous_high',
                    'category': 'equipment',
                    'reason': '持续高耗用',
                    'description': f'连续{len(recent)}个月用电量超过平均值10%以上',
                    'confidence': 0.75,
                    'action_suggestion': '建议检查设备运行状态，可能存在设备老化或参数异常'
                })

        # 3. 突增检测
        if index > 0:
            prev = records[index-1].consumption
            if prev > 0:
                mom_change = (consumption - prev) / prev * 100
                if mom_change > 30:
                    reasons.append({
                        'type': 'sudden_increase',
                        'category': 'equipment',
                        'reason': '突增异常',
                        'description': f'环比增长{mom_change:.1f}%，远超正常波动范围',
                        'confidence': 0.85,
                        'action_suggestion': '建议立即检查设备，可能存在故障或漏电'
                    })
                elif mom_change < -30:
                    reasons.append({
                        'type': 'sudden_decrease',
                        'category': 'equipment',
                        'reason': '突降异常',
                        'description': f'环比下降{abs(mom_change):.1f}%，可能存在计量问题',
                        'confidence': 0.8,
                        'action_suggestion': '建议检查电表是否正常工作'
                    })

        # 4. 极值异常（可能是数据录入错误）
        if z_score > threshold * 2.5:
            reasons.append({
                'type': 'extreme_value',
                'category': 'human',
                'reason': '极值异常',
                'description': f'用电量{consumption}kWh远超正常范围（Z-Score={z_score:.1f}），可能是数据录入错误',
                'confidence': 0.9,
                'action_suggestion': '请核实数据准确性，如确认无误则需现场排查'
            })

        # 5. 业务规则违反
        if 'business_rule' in anomaly_sources:
            reasons.append({
                'type': 'business_rule_violation',
                'category': 'human',
                'reason': '超出业务合理范围',
                'description': '用电量超出该类型电表的业务合理范围',
                'confidence': 0.85,
                'action_suggestion': '请核实数据或检查是否有特殊用电情况'
            })

        # 6. 渐进式增长
        if 'gradual_increase' in anomaly_sources:
            reasons.append({
                'type': 'gradual_increase',
                'category': 'equipment',
                'reason': '渐进式增长',
                'description': f'用电量呈持续上升趋势，近期增长率{trend_info["trend_rate"]}%',
                'confidence': 0.7,
                'action_suggestion': '建议检查设备效率，可能存在设备老化导致能效下降'
            })

        # 7. 同比异常检测
        if index >= 12:
            last_year = records[index-12].consumption
            if last_year > 0:
                yoy_change = (consumption - last_year) / last_year * 100
                if abs(yoy_change) > 30:
                    # 检查环比是否正常
                    if index > 0 and records[index-1].consumption > 0:
                        mom_change = (consumption - records[index-1].consumption) / records[index-1].consumption * 100
                        if abs(mom_change) < 15:
                            reasons.append({
                                'type': 'yoy_abnormal_mom_normal',
                                'category': 'management',
                                'reason': '同比异常但环比正常',
                                'description': f'同比变化{yoy_change:.1f}%，但环比正常，可能是去年同期数据异常或有管理变化',
                                'confidence': 0.6,
                                'action_suggestion': '建议对比去年同期情况，确认是否有管理或设备变化'
                            })

        # 8. IQR异常
        if 'iqr_outlier' in anomaly_sources and not any(r['type'] == 'extreme_value' for r in reasons):
            reasons.append({
                'type': 'statistical_outlier',
                'category': 'unknown',
                'reason': '统计离群值',
                'description': '用电量在统计上属于离群值，偏离正常分布',
                'confidence': 0.65,
                'action_suggestion': '建议进一步排查具体原因'
            })

        # 如果没有明确原因
        if not reasons:
            reasons.append({
                'type': 'unknown',
                'category': 'unknown',
                'reason': '异常用电',
                'description': '用电量偏离正常范围，具体原因待确认',
                'confidence': 0.5,
                'action_suggestion': '建议现场核查'
            })

        # 按置信度排序
        reasons.sort(key=lambda x: x['confidence'], reverse=True)

        return reasons

    @staticmethod
    def _suggest_root_cause(reasons, anomaly_sources):
        """根据分析结果建议根本原因分类"""
        if not reasons:
            return {'category': 'unknown', 'subcategory': 'unknown', 'confidence': 0.5}

        # 统计各类别出现次数
        category_scores = defaultdict(float)
        for reason in reasons:
            category = reason.get('category', 'unknown')
            confidence = reason.get('confidence', 0.5)
            category_scores[category] += confidence

        # 选择得分最高的类别
        best_category = max(category_scores.items(), key=lambda x: x[1])

        # 获取最可能的子类别
        primary_reason = reasons[0]
        subcategory = primary_reason.get('type', 'unknown')

        return {
            'category': best_category[0],
            'category_label': AnomalyDetectionService.ROOT_CAUSE_CATEGORIES.get(
                best_category[0], {}
            ).get('label', '待确认'),
            'subcategory': subcategory,
            'confidence': round(primary_reason.get('confidence', 0.5), 2),
            'description': primary_reason.get('description', ''),
            'action_suggestion': primary_reason.get('action_suggestion', '建议现场核查')
        }

    @staticmethod
    def get_detection_summary(anomalies):
        """获取异常检测汇总"""
        if not anomalies:
            return {
                'total_anomalies': 0,
                'by_severity': {},
                'by_category': {},
                'action_required_count': 0
            }

        by_severity = defaultdict(int)
        by_category = defaultdict(int)
        action_required = 0

        for anomaly in anomalies:
            by_severity[anomaly.get('level', 'unknown')] += 1

            root_cause = anomaly.get('suggested_root_cause', {})
            category = root_cause.get('category', 'unknown')
            by_category[category] += 1

            if anomaly.get('action_required', True):
                action_required += 1

        return {
            'total_anomalies': len(anomalies),
            'by_severity': dict(by_severity),
            'by_category': dict(by_category),
            'action_required_count': action_required,
            'no_action_count': len(anomalies) - action_required
        }
