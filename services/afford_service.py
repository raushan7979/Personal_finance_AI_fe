"""
"Can I Afford This?" AI Feature
Checks salary, current spending, savings → YES/NO verdict + impact + suggested safe budget.
"""
from datetime import datetime
from database.models import get_connection
from services.ai_service import ask_ai

DEMO_USER_ID = 1


def _get_financials(user_id, session_income=0, session_expenses=0, session_savings=0):
    conn = get_connection()
    cur = conn.cursor()
    month = datetime.now().strftime("%Y-%m")
    cur.execute(
        "SELECT type, COALESCE(SUM(amount),0) FROM transactions "
        "WHERE user_id=? AND date LIKE ? GROUP BY type",
        (user_id, f"{month}%")
    )
    month_rows = dict(cur.fetchall())
    cur.execute(
        "SELECT type, COALESCE(SUM(amount),0) FROM transactions "
        "WHERE user_id=? GROUP BY type", (user_id,)
    )
    alltime = dict(cur.fetchall())
    conn.close()

    income = month_rows.get("income", 0) or session_income
    expenses = month_rows.get("expense", 0) or session_expenses
    savings = max(0, income - expenses)
    balance = round(alltime.get("income", 0) - alltime.get("expense", 0), 2)
    if balance == 0:
        balance = session_savings
    savings_rate = round((savings / income * 100) if income > 0 else 0, 1)
    return {"income": income, "expenses": expenses, "savings": savings,
            "savings_rate": savings_rate, "balance": balance}


def can_afford(user_id, item_name, item_cost, purchase_type="one-time",
               session_income=0, session_expenses=0, session_savings=0):
    fin = _get_financials(user_id, session_income, session_expenses, session_savings)
    income = fin["income"]
    expenses = fin["expenses"]
    savings = fin["savings"]
    balance = fin["balance"]
    savings_rate = fin["savings_rate"]

    if purchase_type == "monthly":
        new_expenses = expenses + item_cost
        new_savings = max(0, income - new_expenses)
        new_rate = round((new_savings / income * 100) if income > 0 else 0, 1)
        affordable = income > 0 and new_rate >= 10
        impact_monthly = item_cost
        impact_annual = round(item_cost * 12, 2)
        # Safe budget = what keeps savings rate at 20%
        safe_budget = max(0, round(income * 0.80 - expenses, 2))
    else:
        new_rate = savings_rate
        affordable = income > 0 and balance >= item_cost
        impact_monthly = 0
        impact_annual = item_cost
        # Safe one-time = 50% of monthly savings
        safe_budget = round(savings * 0.5, 2)

    cost_pct = round((item_cost / income * 100) if income > 0 else 0, 1)

    if income == 0:
        verdict = "UNKNOWN"
        reason = "No income data found. Enter your income on the dashboard first."
    elif affordable:
        verdict = "YES"
        reason = (
            f"Your balance of Rs.{balance:,.0f} covers this."
            if purchase_type == "one-time"
            else f"Adding Rs.{item_cost:,.0f}/month keeps your savings rate at {new_rate}%."
        )
    else:
        verdict = "NO"
        if purchase_type == "one-time" and balance < item_cost:
            reason = f"You need Rs.{item_cost - balance:,.0f} more. Current balance: Rs.{balance:,.0f}."
        else:
            reason = f"This drops your savings rate to {new_rate}%, below the 10% safe minimum."

    prompt = (
        f"User wants to buy '{item_name}' for Rs.{item_cost:,.0f} ({purchase_type}). "
        f"Income: Rs.{income:,.0f}/mo, Expenses: Rs.{expenses:,.0f}/mo, "
        f"Savings: Rs.{savings:,.0f}/mo ({savings_rate}%), Balance: Rs.{balance:,.0f}. "
        f"Verdict: {verdict}. "
        "Give exactly 3 numbered points: 1) Financial impact, 2) Risk or benefit, 3) One actionable tip. "
        "Use Rs. amounts. Be concise."
    )
    ai_advice = ask_ai(prompt)

    return {
        "item_name": item_name,
        "item_cost": item_cost,
        "purchase_type": purchase_type,
        "verdict": verdict,
        "reason": reason,
        "financials": {
            "income": income, "expenses": expenses,
            "savings": savings, "savings_rate": savings_rate,
            "balance": balance, "new_savings_rate": new_rate,
            "cost_pct_of_income": cost_pct,
        },
        "impact": {"monthly": impact_monthly, "annual": impact_annual},
        "suggested_safe_budget": safe_budget,
        "ai_advice": ai_advice,
    }
