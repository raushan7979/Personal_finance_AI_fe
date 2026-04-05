from database.models import get_user_transactions, get_user_budgets
from datetime import datetime, timedelta
import sqlite3

def calculate_summary(income, expenses):
    total_expense = sum(expenses.values())
    raw_savings = income - total_expense
    # Savings should never go negative - losses are tracked separately
    savings = max(0, raw_savings)
    # Calculate loss separately (when expenses exceed income)
    loss = max(0, total_expense - income)

    if income > 0 and savings > 0:
        savings_rate = (savings / income) * 100
    else:
        savings_rate = 0

    # Score logic
    if savings_rate > 30:
        score = 85
    elif savings_rate > 20:
        score = 70
    elif savings_rate > 10:
        score = 60
    else:
        score = 40

    return {
        "total_expense": total_expense,
        "savings": savings,  # Never negative
        "loss": loss,  # Separate loss tracking
        "savings_rate": round(savings_rate, 2),
        "score": score
    }

def get_user_balance(user_id):
    """Get current balance for a user"""
    transactions = get_user_transactions(user_id)
    income = sum(t[4] for t in transactions if t[6] == 'income')  # amount if type income
    expenses = sum(t[4] for t in transactions if t[6] == 'expense')
    return income - expenses

def get_expenses_by_category(user_id, start_date=None, end_date=None):
    """Get expenses grouped by category"""
    conn = sqlite3.connect("finance.db")
    cursor = conn.cursor()
    
    query = """
    SELECT category, SUM(amount) as total
    FROM transactions
    WHERE user_id = ? AND type = 'expense'
    """
    params = [user_id]
    
    if start_date:
        query += " AND date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND date <= ?"
        params.append(end_date)
    
    query += " GROUP BY category"
    
    cursor.execute(query, params)
    results = cursor.fetchall()
    conn.close()
    
    return {row[0]: row[1] for row in results}

def get_transactions_in_date_range(user_id, start_date, end_date):
    """Get transactions in a date range"""
    conn = sqlite3.connect("finance.db")
    cursor = conn.cursor()
    
    cursor.execute("""
    SELECT date, description, amount, category, type
    FROM transactions
    WHERE user_id = ? AND date BETWEEN ? AND ?
    ORDER BY date
    """, (user_id, start_date, end_date))
    
    results = cursor.fetchall()
    conn.close()
    
    if not results:
        return "No transactions found in the specified date range."
    
    return results

def calculate_savings_rate(user_id, start_date=None, end_date=None):
    """Calculate savings rate for a period"""
    expenses = get_expenses_by_category(user_id, start_date, end_date)
    total_expenses = sum(expenses.values())
    
    # Assume income is monthly or need to get income transactions
    # For simplicity, let's get income from transactions
    conn = sqlite3.connect("finance.db")
    cursor = conn.cursor()
    
    query = "SELECT SUM(amount) FROM transactions WHERE user_id = ? AND type = 'income'"
    params = [user_id]
    if start_date:
        query += " AND date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND date <= ?"
        params.append(end_date)
    
    cursor.execute(query, params)
    income_result = cursor.fetchone()
    income = income_result[0] if income_result[0] else 0
    conn.close()
    
    if income == 0:
        return "No income data available for the period."
    
    savings = income - total_expenses
    savings_rate = (savings / income) * 100
    return round(savings_rate, 2)

def compare_to_benchmark(savings_rate):
    """Compare savings rate to benchmarks"""
    benchmarks = {
        "excellent": 30,
        "good": 20,
        "average": 10,
        "poor": 0
    }
    
    if savings_rate >= benchmarks["excellent"]:
        return "Excellent savings rate. You're on track for financial health."
    elif savings_rate >= benchmarks["good"]:
        return "Good savings rate. Consider increasing savings for better security."
    elif savings_rate >= benchmarks["average"]:
        return "Average savings rate. Review expenses to improve."
    else:
        return "Poor savings rate. Focus on reducing expenses and increasing income."

def get_budget_status(user_id, month):
    """Check budget status for a month"""
    budgets = get_user_budgets(user_id, month)
    expenses = get_expenses_by_category(user_id)
    
    status = {}
    for budget in budgets:
        category, limit = budget[2], budget[3]
        spent = expenses.get(category, 0)
        status[category] = {
            "limit": limit,
            "spent": spent,
            "remaining": limit - spent,
            "over_budget": spent > limit
        }
    
    return status

def can_afford_purchase(user_id, amount, category=None):
    """Check if user can afford a purchase"""
    balance = get_user_balance(user_id)
    if balance < amount:
        return False, f"Insufficient balance. Current balance: {balance}, Purchase amount: {amount}"
    
    if category:
        # Check budget
        current_month = datetime.now().strftime("%Y-%m")
        budget_status = get_budget_status(user_id, current_month)
        if category in budget_status:
            remaining = budget_status[category]["remaining"]
            if remaining < amount:
                return False, f"Over budget for {category}. Remaining budget: {remaining}"
    
    return True, "Purchase is affordable."
