import sys
sys.stdout.reconfigure(line_buffering=True)
with open('routes/main_routes.py', encoding='utf-8') as f:
    lines = f.readlines()
def safe(s): return s.encode('ascii','replace').decode('ascii').rstrip()
for i, l in enumerate(lines):
    s = safe(l)
    if '=====' in s:
        print(i+1, s[:100])
