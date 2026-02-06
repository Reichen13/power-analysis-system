from app import create_app, db
from app.models import Community, Meter, PowerRecord, IncomeRecord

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
    app.run(host='0.0.0.0', port=5000, debug=True)
