import sys
sys.stdout.reconfigure(line_buffering=True)

with open('routes/main_routes.py', encoding='utf-8') as f:
    content = f.read()

NEW_ROUTES = '''
@main.route("/afford", methods=["GET"])
def afford_page():
    return render_template("afford.html")


@main.route("/api/afford", methods=["POST"])
def api_afford():
    try:
        from services.afford_service import can_afford
        d = request.get_json() or {}
        item_name = (d.get("item_name") or "").strip()
        item_cost = float(d.get("item_cost", 0))
        purchase_type = d.get("purchase_type", "one-time")
        if not item_name or item_cost <= 0:
            return jsonify({"success": False, "message": "Item name and cost required."}), 400
        if purchase_type not in ("one-time", "monthly"):
            return jsonify({"success": False, "message": "purchase_type must be one-time or monthly."}), 400
        result = can_afford(
            DEMO_USER_ID, item_name, item_cost, purchase_type,
            session_income=current_session.get("income", 0),
            session_expenses=current_session.get("summary", {}).get("total_expense", 0),
            session_savings=current_session.get("summary", {}).get("savings", 0),
        )
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/spending-behavior", methods=["GET"])
def spending_behavior_page():
    return render_template("spending_behavior.html")


@main.route("/api/spending-behavior", methods=["GET"])
def api_spending_behavior():
    try:
        from services.spending_behavior import analyze_behavior
        result = analyze_behavior(DEMO_USER_ID)
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


'''

MARKER = '# ============= LANGGRAPH AGENT ============='
if MARKER in content:
    new_content = content.replace(MARKER, NEW_ROUTES + MARKER)
    with open('routes/main_routes.py', 'w', encoding='utf-8') as f:
        f.write(new_content)
    print("Routes inserted OK")
else:
    print("ERROR: marker not found")
