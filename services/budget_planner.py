import json
from datetime import datetime, timedelta
from database.models import get_connection
from services.ai_service import ask_ai

DEMO_USER_ID = 1

DEFAULT_RULES = {
    "Rent": 0.30, "Food": 0.15, "Transport": 0.10,
    "Utilities": 0.08, "Healthcare": 0.05, "Shopping": 0.07,
    "Entertainment": 0.05, "EMI": 0.10, "Savings": 0.10
}


def _ensure_budget_learning_table():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS budget_learning (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            suggested_amount REAL NOT NULL,
            accepted INTEGER DEFAULT 0,
            user_override REAL,
            month TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def _get_learning_adjustments(user_id):
    """Return per-category delta from past user overrides (accepted rows only)."""
    _ensure_budget_learning_table()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT category,
               AVG(user_override - suggested_amount) as avg_delta
        FROM budget_learning
        WHERE user_id=? AND accepted=1 AND user_override IS NOT NULL
        GROUP BY category
    """, (user_id,))
    rows = cur.fetchall()
    conn.close()
    return {r[0]: r[1] for r in rows}


def _get_recent_spending(user_id, months=3):
    """Average spending per category over last N months from DB transactions."""
    conn = get_connection()
    cur = conn.cursor()
    results = {}
    for i in range(1, months + 1):
        d = datetime.now() - timedelta(days=30 * i)
        m = d.strftime("%Y-%m")
        cur.execute("""
            SELECT category, SUM(amount) FROM transactions
            WHERE user_id=? AND type='expense' AND date LIKE ?
            GROUP BY category
        """, (user_id, f"{m}%"))
        for cat, amt in cur.fetchall():
            results[cat] = results.get(cat, 0) + amt
    conn.close()
    return {k: round(v / months, 2) for k, v in results.items()}


def generate_monthly_budget(user_id, income):
    """
    Auto-generate a monthly budget:
    1. Default % allocation rules
    2. Blended with real 3-month avg spending (60/40)
    3. Adjusted by adaptive learning deltas from user feedback
    Budget always sums exactly to income.
    """
    _ensure_budget_learning_table()
    month = datetime.now().strftime("%Y-%m")
    recent = _get_recent_spending(user_id)
    adjustments = _get_learning_adjustments(user_id)

    raw = {}
    for cat, pct in DEFAULT_RULES.items():
        base = income * pct
        if cat in recent:
            base = base * 0.6 + recent[cat] * 0.4
        if cat in adjustments:
            base += adjustments[cat]
        raw[cat] = max(0.0, base)

    # Normalise so budget sums exactly to income
    total_raw = sum(raw.values())
    if total_raw > 0:
        budget = {cat: round(income * (amt / total_raw), 2) for cat, amt in raw.items()}
    else:
        budget = {cat: round(income * pct, 2) for cat, pct in DEFAULT_RULES.items()}

    # Fix rounding drift on the largest category
    diff = round(income - sum(budget.values()), 2)
    if diff != 0:
        largest = max(budget, key=budget.get)
        budget[largest] = round(budget[largest] + diff, 2)

    # AI rationale — use Rs. to avoid Unicode issues on Windows consoles
    prompt = (
        f"Monthly income: Rs.{income}. "
        f"Proposed budget: {json.dumps(budget)}. "
        f"Recent 3-month avg spending: {json.dumps(recent)}. "
        "In 2-3 sentences, confirm if this budget is healthy and flag any category needing adjustment. Be concise."
    )
    rationale = ask_ai(prompt)

    return {
        "month": month,
        "income": income,
        "budget": budget,
        "total_budgeted": round(sum(budget.values()), 2),
        "unallocated": round(income - sum(budget.values()), 2),
        "rationale": rationale,
        "recent_spending": recent,
        "based_on_months": 3
    }


def save_budget_feedback(user_id, month, category, suggested, accepted, user_override=None):
    """Store user accept/reject + optional override to drive adaptive learning."""
    _ensure_budget_learning_table()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO budget_learning (user_id, category, suggested_amount, accepted, user_override, month)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, category, suggested, 1 if accepted else 0,
          float(user_override) if user_override is not None else None, month))
    conn.commit()
    conn.close()


def get_budget_learning_stats(user_id):
    """Return acceptance rate and average override per category."""
    _ensure_budget_learning_table()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT category,
               SUM(accepted)  as accepted,
               COUNT(*)       as total,
               AVG(CASE WHEN user_override IS NOT NULL THEN user_override END) as avg_override
        FROM budget_learning WHERE user_id=?
        GROUP BY category
        ORDER BY category
    """, (user_id,))
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "category": r[0],
            "accepted": int(r[1] or 0),
            "total": int(r[2]),
            "avg_override": round(r[3], 2) if r[3] is not None else None
        }
        for r in rows
    ]
