from app import create_app, db
from app.models import Community, Meter, PowerRecord, IncomeRecord
import os

app = create_app()

# 为flask shell添加上下文
@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'Community': Community,
        'Meter': Meter,
        'PowerRecord': PowerRecord,
        'IncomeRecord': IncomeRecord
    }

if __name__ == '__main__':
    # 开发服务器默认只监听本机；生产环境应由受控 WSGI 服务托管。
    debug_enabled = (
        app.config.get('APP_ENV') == 'development'
        and os.environ.get('FLASK_DEBUG', 'false').lower() == 'true'
    )
    app.run(
        host=app.config.get('APP_HOST', '127.0.0.1'),
        port=int(os.environ.get('APP_PORT', '5000')),
        debug=debug_enabled,
    )
