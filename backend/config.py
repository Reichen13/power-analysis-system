import os
from pathlib import Path
from datetime import timedelta

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / 'data'
UPLOAD_DIR = DATA_DIR / 'uploads'
EXPORT_DIR = DATA_DIR / 'exports'

# 确保目录存在
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

class Config:
    """应用配置"""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    APP_ENV = os.environ.get('APP_ENV', 'development').lower()
    APP_HOST = os.environ.get('APP_HOST', '127.0.0.1').strip()
    AUTH_REQUIRED = os.environ.get('AUTH_REQUIRED', 'false').lower() == 'true'
    ALLOW_DESTRUCTIVE_OPERATIONS = os.environ.get(
        'ALLOW_DESTRUCTIVE_OPERATIONS', 'false'
    ).lower() == 'true'
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', 'false').lower() == 'true'
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    RETURN_ERROR_DETAILS = os.environ.get('RETURN_ERROR_DETAILS', 'false').lower() == 'true'
    PUBLIC_DEMO_MODE = os.environ.get('PUBLIC_DEMO_MODE', 'false').lower() == 'true'
    CORS_ORIGINS = [
        origin.strip() for origin in os.environ.get(
            'CORS_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173'
        ).split(',') if origin.strip()
    ]
    AUTO_CREATE_SCHEMA = os.environ.get(
        'AUTO_CREATE_SCHEMA', 'true' if APP_ENV != 'production' else 'false'
    ).lower() == 'true'

    # 数据库配置（支持SQLite和PostgreSQL）
    DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # sqlite 或 postgresql
    DATABASE_URL = os.environ.get('DATABASE_URL', '').strip()

    if DATABASE_URL:
        SQLALCHEMY_DATABASE_URI = DATABASE_URL
        SQLALCHEMY_POOL_SIZE = 5
        SQLALCHEMY_MAX_OVERFLOW = 10
    elif DB_TYPE == 'postgresql':
        # PostgreSQL配置
        DB_USER = os.environ.get('DB_USER', 'postgres')
        DB_PASSWORD = os.environ.get('DB_PASSWORD', 'password')
        DB_HOST = os.environ.get('DB_HOST', 'localhost')
        DB_PORT = os.environ.get('DB_PORT', '5432')
        DB_NAME = os.environ.get('DB_NAME', 'power_analysis')

        SQLALCHEMY_DATABASE_URI = (
            f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
        )

        # PostgreSQL连接池配置（针对2核6GB服务器优化）
        SQLALCHEMY_POOL_SIZE = 10  # 常驻连接数
        SQLALCHEMY_MAX_OVERFLOW = 20  # 最大溢出连接数
        SQLALCHEMY_POOL_TIMEOUT = 30  # 连接超时（秒）
        SQLALCHEMY_POOL_RECYCLE = 3600  # 连接回收时间（1小时）
    else:
        # SQLite配置（开发环境）
        SQLALCHEMY_DATABASE_URI = f'sqlite:///{BASE_DIR / "power_analysis.db"}'
        SQLALCHEMY_POOL_SIZE = 5
        SQLALCHEMY_MAX_OVERFLOW = 10

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False  # 生产环境关闭SQL日志，开发时可设为True

    # 文件上传配置
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
    UPLOAD_FOLDER = str(UPLOAD_DIR)
    EXPORT_DIR = str(EXPORT_DIR)  # 导出文件目录
    ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv'}

    # 异常检测配置
    ANOMALY_THRESHOLD = 2.0  # 默认标准差倍数
    CHANGE_RATE_WARNING = 0.20  # 20%变化率预警

    # 电表类型差异化阈值配置
    # 不同类型电表有不同的用电特征，需要差异化的检测灵敏度
    METER_TYPE_THRESHOLDS = {
        '公共照明': 2.5,      # 季节性强，容错度大
        '电梯': 1.5,          # 极其稳定，异常更敏感
        '水泵': 2.0,          # 周期性波动
        '充电桩': 3.0,        # 随机性强，容错度大
        '空调': 3.0,          # 季节性极强
        '消防设备': 1.5,      # 应该稳定
        '配电设备': 2.0,      # 一般稳定
        '其他': 2.0           # 默认值
    }

    # 季节性分组配置（按月份分组计算基准）
    SEASONAL_GROUPS = {
        'winter': [12, 1, 2],      # 冬季
        'spring': [3, 4, 5],       # 春季
        'summer': [6, 7, 8],       # 夏季
        'autumn': [9, 10, 11]      # 秋季
    }

    # 业务规则校验阈值（单位：kWh/月）
    BUSINESS_RULES = {
        '公共照明': {'min': 50, 'max': 5000, 'per_sqm_max': 2.0},
        '电梯': {'min': 100, 'max': 10000, 'per_sqm_max': 3.0},
        '水泵': {'min': 50, 'max': 8000, 'per_sqm_max': 2.5},
        '充电桩': {'min': 0, 'max': 50000, 'per_sqm_max': 10.0},
        '空调': {'min': 0, 'max': 20000, 'per_sqm_max': 5.0},
        '消防设备': {'min': 10, 'max': 500, 'per_sqm_max': 0.5},
        '配电设备': {'min': 100, 'max': 50000, 'per_sqm_max': 15.0},
        '其他': {'min': 0, 'max': 100000, 'per_sqm_max': 20.0}
    }

    # 分页配置
    DEFAULT_PAGE_SIZE = 50  # 默认每页记录数
    MAX_PAGE_SIZE = 200  # 最大每页记录数

    # JWT认证配置（预留）
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or SECRET_KEY
    JWT_ACCESS_TOKEN_EXPIRES = 86400  # 24小时（秒）
