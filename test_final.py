import sys, json
sys.stdout.reconfigure(line_buffering=True)
import app as application
from database.models import init_db
init_db()
client = application.app.test_client()

# Set session data
client.post('/dashboard', data={
    'income':'60000','rent':'15000','food':'8000','transport':'3000',
    'shopping':'2000','entertainment':'1000','emi':'5000',
    'utilities':'2000','healthcare':'1000','others':'500'
})

print("=== Can I Afford This? ===")
r = client.get('/afford')
print('GET /afford page:', r.status_code)

r2 = client.post('/api/afford', json={'item_name':'iPhone 15','item_cost':80000,'purchase_type':'one-time'})
d2 = json.loads(r2.data)
print('POST /api/afford:', r2.status_code, 'success:', d2.get('success'))
if d2.get('data'):
    dd = d2['data']
    print('  verdict:', dd.get('verdict'))
    print('  reason:', dd.get('reason','')[:80])
    print('  safe_budget:', dd.get('suggested_safe_budget'))

r3 = client.post('/api/afford', json={'item_name':'Netflix','item_cost':649,'purchase_type':'monthly'})
d3 = json.loads(r3.data)
print('POST /api/afford (monthly):', r3.status_code, 'verdict:', d3.get('data',{}).get('verdict'))

print("\n=== Spending Behavior ===")
r4 = client.get('/spending-behavior')
print('GET /spending-behavior page:', r4.status_code)

r5 = client.get('/api/spending-behavior')
d5 = json.loads(r5.data)
print('GET /api/spending-behavior:', r5.status_code, 'success:', d5.get('success'))
if d5.get('data'):
    dd5 = d5['data']
    print('  has_data:', dd5.get('has_data'))
    print('  patterns:', len(dd5.get('patterns',[])))
    print('  dow_breakdown days:', len(dd5.get('dow_breakdown',[])))

print("\n=== Dashboard sidebar ===")
with open('templates/dashboard.html', encoding='utf-8') as f:
    dash = f.read()
print('afford button:', '/afford' in dash)
print('spending-behavior button:', '/spending-behavior' in dash)
print('afford below fraud:', dash.index('/afford') > dash.index('/fraud-detection'))
print('spending below afford:', dash.index('/spending-behavior') > dash.index('/afford'))

print("\nDONE")
