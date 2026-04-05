import sys
sys.stdout.reconfigure(line_buffering=True)

with open('routes/main_routes.py', encoding='utf-8') as f:
    lines = f.readlines()

# Find all occurrences of afford_page and spending_behavior_page
for i, l in enumerate(lines):
    s = l.encode('ascii','replace').decode('ascii').rstrip()
    if 'afford' in s.lower() or 'spending_behavior' in s.lower() or 'spending-behavior' in s.lower():
        print(i+1, s[:100])
