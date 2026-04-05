"""
Multi-Account Support Service
Handles Bank, UPI, Wallet, and Cash accounts with balance tracking and transfers.
"""
from datetime import datetime
from database.models import get_connection

DEMO_USER_ID = 1

ACCOUNT_TYPES = ["Bank", "UPI", "Wallet", "Cash"]
TYPE_ICONS = {"Bank": "🏦", "UPI": "📱", "Wallet": "👛", "Cash": "💵"}
TYPE_COLORS = {"Bank": "#36a2eb", "UPI": "#9966ff", "Wallet": "#ffce56", "Cash": "#00ffd5"}


def get_accounts(user_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, name, account_type, balance, institution, account_number, color, is_default
        FROM accounts WHERE user_id=? ORDER BY account_type, name
    """, (user_id,))
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "name": r[1], "account_type": r[2], "balance": round(r[3], 2),
             "institution": r[4], "account_number": r[5], "color": r[6],
             "is_default": bool(r[7]),
             "icon": TYPE_ICONS.get(r[2], "💰")} for r in rows]


def add_account(user_id, name, account_type, balance, institution="", account_number=""):
    if account_type not in ACCOUNT_TYPES:
        raise ValueError(f"Invalid account type. Must be one of: {ACCOUNT_TYPES}")
    color = TYPE_COLORS.get(account_type, "#00ffd5")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO accounts (user_id, name, account_type, balance, institution, account_number, color)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, name, account_type, balance, institution, account_number, color))
    conn.commit()
    aid = cur.lastrowid
    # Log opening balance as income transaction
    if balance > 0:
        cur.execute("""
            INSERT INTO account_transactions (user_id, account_id, date, description, amount, type, category)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, aid, datetime.now().strftime("%Y-%m-%d"),
              "Opening balance", balance, "income", "Opening Balance"))
        conn.commit()
    conn.close()
    return aid


def update_account(user_id, account_id, name, institution, account_number):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE accounts SET name=?, institution=?, account_number=?
        WHERE id=? AND user_id=?
    """, (name, institution, account_number, account_id, user_id))
    conn.commit()
    affected = cur.rowcount
    conn.close()
    return affected > 0


def delete_account(user_id, account_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM account_transactions WHERE account_id=? AND user_id=?", (account_id, user_id))
    cur.execute("DELETE FROM accounts WHERE id=? AND user_id=?", (account_id, user_id))
    conn.commit()
    affected = cur.rowcount
    conn.close()
    return affected > 0


def add_account_transaction(user_id, account_id, date, description, amount, trans_type, category="Other"):
    """Add income or expense to an account and update its balance."""
    conn = get_connection()
    cur = conn.cursor()
    # Verify account belongs to user
    cur.execute("SELECT balance FROM accounts WHERE id=? AND user_id=?", (account_id, user_id))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise ValueError("Account not found.")
    delta = amount if trans_type == "income" else -amount
    cur.execute("UPDATE accounts SET balance = balance + ? WHERE id=?", (delta, account_id))
    cur.execute("""
        INSERT INTO account_transactions (user_id, account_id, date, description, amount, type, category)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, account_id, date, description, amount, trans_type, category))
    conn.commit()
    tid = cur.lastrowid
    conn.close()
    return tid


def transfer_between_accounts(user_id, from_id, to_id, amount, description="Transfer", date=None):
    """Transfer money between two accounts."""
    if from_id == to_id:
        raise ValueError("Cannot transfer to the same account.")
    if amount <= 0:
        raise ValueError("Transfer amount must be positive.")
    date = date or datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    cur = conn.cursor()
    # Verify both accounts belong to user
    cur.execute("SELECT id, balance FROM accounts WHERE id IN (?,?) AND user_id=?", (from_id, to_id, user_id))
    rows = {r[0]: r[1] for r in cur.fetchall()}
    if from_id not in rows or to_id not in rows:
        conn.close()
        raise ValueError("One or both accounts not found.")
    if rows[from_id] < amount:
        conn.close()
        raise ValueError(f"Insufficient balance. Available: Rs.{rows[from_id]:.2f}")
    # Debit from source
    cur.execute("UPDATE accounts SET balance = balance - ? WHERE id=?", (amount, from_id))
    cur.execute("""
        INSERT INTO account_transactions (user_id, account_id, date, description, amount, type, category, to_account_id)
        VALUES (?, ?, ?, ?, ?, 'transfer_out', 'Transfer', ?)
    """, (user_id, from_id, date, description, amount, to_id))
    # Credit to destination
    cur.execute("UPDATE accounts SET balance = balance + ? WHERE id=?", (amount, to_id))
    cur.execute("""
        INSERT INTO account_transactions (user_id, account_id, date, description, amount, type, category, to_account_id)
        VALUES (?, ?, ?, ?, ?, 'transfer_in', 'Transfer', ?)
    """, (user_id, to_id, date, description, amount, from_id))
    conn.commit()
    conn.close()
    return True


def get_account_transactions(user_id, account_id, limit=30):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT at.id, at.date, at.description, at.amount, at.type, at.category,
               a2.name as to_account_name
        FROM account_transactions at
        LEFT JOIN accounts a2 ON at.to_account_id = a2.id
        WHERE at.account_id=? AND at.user_id=?
        ORDER BY at.date DESC, at.id DESC LIMIT ?
    """, (account_id, user_id, limit))
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "date": r[1], "description": r[2], "amount": r[3],
             "type": r[4], "category": r[5], "to_account": r[6]} for r in rows]


def get_accounts_summary(user_id):
    """Return total balance grouped by account type."""
    accounts = get_accounts(user_id)
    summary = {"Bank": 0, "UPI": 0, "Wallet": 0, "Cash": 0}
    for a in accounts:
        summary[a["account_type"]] = round(summary.get(a["account_type"], 0) + a["balance"], 2)
    total = round(sum(summary.values()), 2)
    return {"by_type": summary, "total_balance": total, "accounts": accounts}
