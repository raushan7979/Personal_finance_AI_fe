import json
from datetime import datetime, timedelta
from database.models import get_connection
from services.ai_service import ask_ai

DEMO_USER_ID = 1


def _get_current_month_transactions():
    conn = get_connection()
    cur = conn.cursor()
    month = datetime.now().strftime("%Y-%m")
    cur.execute("""
        SELECT category, amount, type, date FROM transactions
        WHERE user_id = ? AND date LIKE ? ORDER BY date DESC
    """, (DEMO_USER_ID, f"{month}%"))
    rows = cur.fetchall()
    conn.close()
    return rows


def _get_last_n_months_totals(n=3):
    """Returns list of (month, total_expense) for last n months."""
    conn = get_connection()
    cur = conn.cursor()
    results = []
    for i in range(n, 0, -1):
        d = datetime.now() - timedelta(days=30 * i)
        month = d.strftime("%Y-%m")
        cur.execute("""
            SELECT COALESCE(SUM(amount), 0) FROM transactions
            WHERE user_id = ? AND type='expense' AND date LIKE ?
        """, (DEMO_USER_ID, f"{month}%"))
        total = cur.fetchone()[0]
        results.append({"month": d.strftime("%B %Y"), "total": total})
    conn.close()
    return results


def predict_salary_exceed(income: float) -> dict:
    """Predict if user will exceed salary based on current month spending pace."""
    rows = _get_current_month_transactions()
    today = datetime.now()
    days_passed = today.day
    days_in_month = 30

    total_spent = sum(r[1] for r in rows if r[2] == "expense")
    daily_rate = total_spent / days_passed if days_passed > 0 else 0
    projected = daily_rate * days_in_month

    will_exceed = projected > income
    overshoot = max(0, projected - income)
    pct = round((projected / income * 100) if income > 0 else 0, 1)

    # Category breakdown
    cat_totals = {}
    for r in rows:
        if r[2] == "expense":
            cat_totals[r[0]] = cat_totals.get(r[0], 0) + r[1]
    top_cats = sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)[:3]

    return {
        "income": income,
        "spent_so_far": round(total_spent, 2),
        "days_passed": days_passed,
        "daily_rate": round(daily_rate, 2),
        "projected_monthly": round(projected, 2),
        "will_exceed": will_exceed,
        "overshoot": round(overshoot, 2),
        "projected_pct_of_income": pct,
        "top_spending_categories": [{"category": c, "amount": round(a, 2)} for c, a in top_cats],
        "status": "danger" if will_exceed else ("warning" if pct > 80 else "safe")
    }


def suggest_budget_improvements(income: float) -> dict:
    """Use AI to suggest budget improvements based on current spending."""
    rows = _get_current_month_transactions()
    cat_totals = {}
    for r in rows:
        if r[2] == "expense":
            cat_totals[r[0]] = cat_totals.get(r[0], 0) + r[1]

    total_expense = sum(cat_totals.values())
    savings = income - total_expense

    prompt = (
        f"My monthly income is ₹{income}. "
        f"My current spending this month: {json.dumps(cat_totals)}. "
        f"Total expenses: ₹{total_expense}, Savings: ₹{savings}. "
        "Give me 5 specific, actionable budget improvement suggestions. "
        "Format as numbered list. Be concise and practical."
    )
    suggestions = ask_ai(prompt)

    return {
        "income": income,
        "total_expense": round(total_expense, 2),
        "savings": round(savings, 2),
        "savings_rate": round((savings / income * 100) if income > 0 else 0, 1),
        "category_breakdown": cat_totals,
        "ai_suggestions": suggestions
    }


def detect_unusual_spending() -> dict:
    """Detect anomalies by comparing current month to 3-month average."""
    conn = get_connection()
    cur = conn.cursor()
    month = datetime.now().strftime("%Y-%m")

    # Current month by category
    cur.execute("""
        SELECT category, SUM(amount) FROM transactions
        WHERE user_id=? AND type='expense' AND date LIKE ?
        GROUP BY category
    """, (DEMO_USER_ID, f"{month}%"))
    current = dict(cur.fetchall())

    # 3-month average by category
    averages = {}
    for i in range(1, 4):
        d = datetime.now() - timedelta(days=30 * i)
        m = d.strftime("%Y-%m")
        cur.execute("""
            SELECT category, SUM(amount) FROM transactions
            WHERE user_id=? AND type='expense' AND date LIKE ?
            GROUP BY category
        """, (DEMO_USER_ID, f"{m}%"))
        for cat, amt in cur.fetchall():
            averages[cat] = averages.get(cat, 0) + amt

    conn.close()

    # Divide by 3 for average
    for cat in averages:
        averages[cat] = averages[cat] / 3

    anomalies = []
    for cat, amt in current.items():
        avg = averages.get(cat, 0)
        if avg > 0:
            pct_change = ((amt - avg) / avg) * 100
            if pct_change > 50:  # 50% above average = unusual
                anomalies.append({
                    "category": cat,
                    "current": round(amt, 2),
                    "avg_3month": round(avg, 2),
                    "pct_increase": round(pct_change, 1),
                    "severity": "high" if pct_change > 100 else "medium"
                })
        elif amt > 500:  # New category with significant spend
            anomalies.append({
                "category": cat,
                "current": round(amt, 2),
                "avg_3month": 0,
                "pct_increase": 100,
                "severity": "low"
            })

    anomalies.sort(key=lambda x: x["pct_increase"], reverse=True)

    ai_comment = ""
    if anomalies:
        prompt = (
            f"I detected unusual spending patterns: {json.dumps(anomalies[:3])}. "
            "In 2-3 sentences, explain what this means and give one quick tip."
        )
        ai_comment = ask_ai(prompt)

    return {
        "anomalies": anomalies,
        "total_anomalies": len(anomalies),
        "ai_comment": ai_comment,
        "month": datetime.now().strftime("%B %Y")
    }


def get_full_ai_insights(income: float) -> dict:
    """Run all AI analyses and return combined result."""
    prediction = predict_salary_exceed(income)
    budget = suggest_budget_improvements(income)
    anomalies = detect_unusual_spending()
    trends = _get_last_n_months_totals(3)

    return {
        "prediction": prediction,
        "budget": budget,
        "anomalies": anomalies,
        "trends": trends
    }
