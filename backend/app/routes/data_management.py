from flask import Blueprint, request, jsonify
from app import db
from app.models import Community, Meter, PowerRecord, IncomeRecord, AnomalyTreatment
from sqlalchemy import func

bp = Blueprint('data_management', __name__, url_prefix='/api/data-management')


@bp.before_request
def retire_legacy_delete_endpoints():
    """Fail closed until a version-aware, fully backed-up deletion workflow exists."""
    if request.method == 'DELETE':
        return jsonify({
            'success': False,
            'message': (
                '旧版清理入口已停用：该入口不覆盖供电组合、逻辑线路、设备、'
                '用户抄表回款、版本修订及异常证据，真实试点阶段禁止使用'
            ),
            'next_step': '如确需清理，请先完成数据库备份并使用经验证的全域迁移/清理方案',
        }), 410
    return None


@bp.route('/stats', methods=['GET'])
def get_all_stats():
    """获取所有小区的数据统计"""
    try:
        communities = Community.query.order_by(Community.id).all()

        result = []
        for comm in communities:
            meter_ids = db.session.query(Meter.id).filter_by(community_id=comm.id).all()
            meter_ids = [m[0] for m in meter_ids]

            meter_count = len(meter_ids)

            record_count = db.session.query(func.count(PowerRecord.id)).filter(
                PowerRecord.meter_id.in_(meter_ids)
            ).scalar() if meter_ids else 0

            income_count = IncomeRecord.query.filter_by(community_id=comm.id).count()

            anomaly_count = db.session.query(func.count(AnomalyTreatment.id)).filter(
                AnomalyTreatment.meter_id.in_(meter_ids)
            ).scalar() if meter_ids else 0

            # 获取时间范围
            date_range = None
            if meter_ids and record_count > 0:
                min_date = db.session.query(func.min(PowerRecord.record_date)).filter(
                    PowerRecord.meter_id.in_(meter_ids)
                ).scalar()
                max_date = db.session.query(func.max(PowerRecord.record_date)).filter(
                    PowerRecord.meter_id.in_(meter_ids)
                ).scalar()
                if min_date and max_date:
                    date_range = {
                        'start': min_date.strftime('%Y-%m'),
                        'end': max_date.strftime('%Y-%m')
                    }

            # 按电表类型统计
            meter_type_counts = db.session.query(
                Meter.meter_type, func.count(Meter.id)
            ).filter_by(community_id=comm.id).group_by(Meter.meter_type).all()

            result.append({
                'id': comm.id,
                'name': comm.name,
                'area': comm.area or 0,
                'meter_count': meter_count,
                'record_count': record_count,
                'income_count': income_count,
                'anomaly_count': anomaly_count,
                'date_range': date_range,
                'meter_types': {t: c for t, c in meter_type_counts}
            })

        return jsonify({'success': True, 'data': result})

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/community/<int:community_id>/clear', methods=['DELETE'])
def clear_community_data(community_id):
    """清理指定小区的数据（保留小区本身）"""
    try:
        community = db.session.get(Community, community_id)
        if not community:
            return jsonify({'success': False, 'message': f'小区ID {community_id} 不存在'}), 404

        meter_ids = [m[0] for m in db.session.query(Meter.id).filter_by(community_id=community_id).all()]

        deleted_anomalies = 0
        deleted_records = 0
        deleted_incomes = 0
        deleted_meters = 0

        if meter_ids:
            deleted_anomalies = db.session.query(AnomalyTreatment).filter(
                AnomalyTreatment.meter_id.in_(meter_ids)
            ).delete(synchronize_session=False)

            deleted_records = db.session.query(PowerRecord).filter(
                PowerRecord.meter_id.in_(meter_ids)
            ).delete(synchronize_session=False)

        deleted_incomes = db.session.query(IncomeRecord).filter_by(
            community_id=community_id
        ).delete(synchronize_session=False)

        deleted_meters = db.session.query(Meter).filter_by(
            community_id=community_id
        ).delete(synchronize_session=False)

        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'已清理小区【{community.name}】的数据',
            'deleted': {
                'meters': deleted_meters,
                'records': deleted_records,
                'incomes': deleted_incomes,
                'anomalies': deleted_anomalies
            }
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/community/<int:community_id>', methods=['DELETE'])
def delete_community(community_id):
    """完全删除小区及其所有数据"""
    try:
        community = db.session.get(Community, community_id)
        if not community:
            return jsonify({'success': False, 'message': f'小区ID {community_id} 不存在'}), 404

        community_name = community.name
        meter_ids = [m[0] for m in db.session.query(Meter.id).filter_by(community_id=community_id).all()]

        deleted_anomalies = 0
        deleted_records = 0
        deleted_incomes = 0
        deleted_meters = 0

        if meter_ids:
            deleted_anomalies = db.session.query(AnomalyTreatment).filter(
                AnomalyTreatment.meter_id.in_(meter_ids)
            ).delete(synchronize_session=False)

            deleted_records = db.session.query(PowerRecord).filter(
                PowerRecord.meter_id.in_(meter_ids)
            ).delete(synchronize_session=False)

        deleted_incomes = db.session.query(IncomeRecord).filter_by(
            community_id=community_id
        ).delete(synchronize_session=False)

        deleted_meters = db.session.query(Meter).filter_by(
            community_id=community_id
        ).delete(synchronize_session=False)

        db.session.delete(community)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'已完全删除小区【{community_name}】及所有数据',
            'deleted': {
                'meters': deleted_meters,
                'records': deleted_records,
                'incomes': deleted_incomes,
                'anomalies': deleted_anomalies
            }
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/community/<int:community_id>/records', methods=['DELETE'])
def clear_community_records_only(community_id):
    """仅清理用电记录（保留小区和电表）"""
    try:
        community = db.session.get(Community, community_id)
        if not community:
            return jsonify({'success': False, 'message': f'小区ID {community_id} 不存在'}), 404

        meter_ids = [m[0] for m in db.session.query(Meter.id).filter_by(community_id=community_id).all()]

        deleted_records = 0
        if meter_ids:
            deleted_records = db.session.query(PowerRecord).filter(
                PowerRecord.meter_id.in_(meter_ids)
            ).delete(synchronize_session=False)

        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'已清理小区【{community.name}】的 {deleted_records} 条用电记录',
            'deleted': {'records': deleted_records}
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
