import sys, os
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
from flask import Flask
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from routes.main_routes import main
from database.models import init_db
from services.data_service import load_data

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'receipts')
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5MB
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
app.register_blueprint(main)

if __name__ == "__main__":
    init_db()
    load_data()  # Load sample CSV data
    app.run(debug=True)

expenses = {
    "Food": 0,
    "Rent": 0,
    "Transport": 0,
    "Shopping": 0,
    "Others": 0
}

