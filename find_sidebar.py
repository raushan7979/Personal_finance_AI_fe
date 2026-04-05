import sys
sys.stdout.reconfigure(line_buffering=True)
with open('templates/dashboard.html', encoding='utf-8') as f:
    lines = f.readlines()
print('total lines:', len(lines))
for i, l in enumerate(lines):
    s = l.encode('ascii','replace').decode('ascii').rstrip()
    if 'sidebar' in s.lower() or 'feature-btn' in s or 'href=' in s or 'fraud' in s or 'langgraph' in s or 'afford' in s or 'spending' in s:
        print(i+1, s[:120])
