import os
from pathlib import Path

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

    # 数据库配置（支持SQLite和PostgreSQL）
    DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # sqlite 或 postgresql

    if DB_TYPE == 'postgresql':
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
    ALLOWED_EXTENSIONS = {'xlsx', 'xls'}

    # 异常检测配置
    ANOMALY_THRESHOLD = 2.0  # 标准差倍数
    CHANGE_RATE_WARNING = 0.20  # 20%变化率预警

    # 分页配置
    DEFAULT_PAGE_SIZE = 50  # 默认每页记录数
    MAX_PAGE_SIZE = 200  # 最大每页记录数

    # JWT认证配置（预留）
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or SECRET_KEY
    JWT_ACCESS_TOKEN_EXPIRES = 86400  # 24小时（秒）
