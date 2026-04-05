import sys, json
sys.stdout.reconfigure(line_buffering=True)
import app as application
from database.models import init_db
init_db()
client = application.app.test_client()

r = client.get('/api/spending-behavior')
d = json.loads(r.data)
print('status:', r.status_code)
print('message:', d.get('message'))

# Also test service directly
from services.spending_behavior import analyze_behavior
try:
    result = analyze_behavior(1)
    print('direct call OK, has_data:', result.get('has_data'))
except Exception as e:
    import traceback
    traceback.print_exc()
