import sys
sys.stdout.reconfigure(line_buffering=True)

with open('routes/main_routes.py', encoding='utf-8') as f:
    lines = f.readlines()

print('Before:', len(lines), 'lines')

# Remove lines 1283-1312 (0-indexed: 1282-1311) — the first duplicate block
# Find the exact range: from first @main.route("/afford") to just before the second one
first_afford = None
second_afford = None
for i, l in enumerate(lines):
    if '@main.route("/afford"' in l:
        if first_afford is None:
            first_afford = i
        else:
            second_afford = i
            break

print(f'First afford at line {first_afford+1}, second at line {second_afford+1}')

# Remove lines from first_afford to second_afford (exclusive)
new_lines = lines[:first_afford] + lines[second_afford:]
print('After:', len(new_lines), 'lines')

with open('routes/main_routes.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print('Duplicate removed')

# Verify
with open('routes/main_routes.py', encoding='utf-8') as f:
    content = f.read()
count = content.count('def afford_page')
print('afford_page definitions remaining:', count)
count2 = content.count('def api_afford')
print('api_afford definitions remaining:', count2)
