from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from config import Config

db = SQLAlchemy()

def create_app(config_class=Config):
    """应用工厂函数"""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # 初始化扩展
    db.init_app(app)
    CORS(app)

    # 注册蓝图
    from app.routes import main, meter, community, analysis, income, treatment, cost_analysis, report, data_management
    app.register_blueprint(main.bp)
    app.register_blueprint(meter.bp, url_prefix='/api/meter')
    app.register_blueprint(community.bp, url_prefix='/api/community')
    app.register_blueprint(analysis.bp, url_prefix='/api/analysis')
    app.register_blueprint(income.bp, url_prefix='/api/income')
    app.register_blueprint(treatment.bp)
    app.register_blueprint(treatment.templates_bp)
    app.register_blueprint(cost_analysis.bp)
    app.register_blueprint(report.bp)
    app.register_blueprint(data_management.bp)

    # 创建数据库表
    with app.app_context():
        db.create_all()

    return app
