import sys
sys.stdout.reconfigure(line_buffering=True)
with open('templates/dashboard.html', encoding='utf-8') as f:
    lines = f.readlines()
for i in range(648, 665):
    print(i+1, repr(lines[i].rstrip()[:130]))
