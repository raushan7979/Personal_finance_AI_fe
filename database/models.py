import sqlite3
from datetime import datetime

def get_connection():
    return sqlite3.connect("finance.db")

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Ensure receipt_path column exists (migration)
    try:
        cursor.execute("ALTER TABLE transactions ADD COLUMN receipt_path TEXT")
    except Exception:
        pass

    # Ensure credit_cards table migration for existing DBs
    try:
        cursor.execute("ALTER TABLE credit_cards ADD COLUMN interest_rate REAL DEFAULT 0")
    except Exception:
        pass

    # Users table for multi-user support
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Transactions table with user reference
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        description TEXT,
        amount REAL NOT NULL,
        category TEXT NOT NULL,
        type TEXT DEFAULT 'expense',
        recurring INTEGER DEFAULT 0,
        recurring_frequency TEXT,
        receipt_path TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # Budget table for budget planning
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS budgets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        category TEXT NOT NULL,
        limit_amount REAL NOT NULL,
        month TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # Bills/Reminders table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS bill_reminders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        bill_name TEXT NOT NULL,
        amount REAL NOT NULL,
        due_date TEXT NOT NULL,
        category TEXT NOT NULL,
        status TEXT DEFAULT 'pending',
        recurring INTEGER DEFAULT 1,
        notify_days_before INTEGER DEFAULT 3,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # Spending alerts table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS spending_alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        alert_type TEXT NOT NULL,
        category TEXT,
        threshold REAL,
        status TEXT DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # Financial goals table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS financial_goals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        goal_name TEXT NOT NULL,
        target_amount REAL NOT NULL,
        current_amount REAL DEFAULT 0,
        target_date TEXT NOT NULL,
        goal_type TEXT,
        status TEXT DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # Credit cards table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS credit_cards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        card_name TEXT NOT NULL,
        bank_name TEXT NOT NULL,
        last4 TEXT,
        credit_limit REAL NOT NULL,
        used_amount REAL DEFAULT 0,
        due_date TEXT,
        min_payment REAL DEFAULT 0,
        interest_rate REAL DEFAULT 0,
        status TEXT DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # Monthly analytics cache
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS monthly_analytics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        month TEXT NOT NULL,
        total_income REAL DEFAULT 0,
        total_expense REAL DEFAULT 0,
        savings REAL DEFAULT 0,
        savings_rate REAL DEFAULT 0,
        financial_score REAL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # Accounts table (Bank, UPI, Wallet, Cash)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        account_type TEXT NOT NULL,
        balance REAL DEFAULT 0,
        institution TEXT DEFAULT '',
        account_number TEXT DEFAULT '',
        color TEXT DEFAULT '#00ffd5',
        is_default INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # Account transactions table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS account_transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        account_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        description TEXT DEFAULT '',
        amount REAL NOT NULL,
        type TEXT NOT NULL,
        category TEXT DEFAULT 'Other',
        to_account_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(account_id) REFERENCES accounts(id)
    )
    """)

    # Subscriptions table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS subscriptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        amount REAL NOT NULL,
        frequency TEXT DEFAULT 'monthly',
        category TEXT DEFAULT 'Subscription',
        status TEXT DEFAULT 'active',
        last_charged TEXT,
        auto_detected INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # Ensure demo user exists (id=1) for single-user mode
    cursor.execute("""
        INSERT OR IGNORE INTO users (id, username, email, password)
        VALUES (1, 'demo', 'demo@financeai.com', 'demo')
    """)

    conn.commit()
    conn.close()


# User functions
def create_user(username, email, password):
    """Create a new user"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO users (username, email, password) 
            VALUES (?, ?, ?)
        """, (username, email, password))
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def get_user_by_username(username):
    """Get user by username"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, email FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    conn.close()
    return user


# Transaction functions
def add_transaction(user_id, date, description, amount, category, trans_type='expense', recurring=0, recurring_frequency=None):
    """Add a new transaction"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO transactions (user_id, date, description, amount, category, type, recurring, recurring_frequency)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, date, description, amount, category, trans_type, recurring, recurring_frequency))
    conn.commit()
    trans_id = cursor.lastrowid
    conn.close()
    return trans_id


def get_user_transactions(user_id, limit=50):
    """Get user's transactions"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, date, description, amount, category, type, recurring_frequency, receipt_path
        FROM transactions
        WHERE user_id = ?
        ORDER BY date DESC
        LIMIT ?
    """, (user_id, limit))
    transactions = cursor.fetchall()
    conn.close()
    return transactions


def get_transaction_by_id(transaction_id):
    """Get a single transaction by ID"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, date, description, amount, category, type, recurring_frequency, receipt_path
        FROM transactions WHERE id = ?
    """, (transaction_id,))
    row = cursor.fetchone()
    conn.close()
    return row


def delete_transaction(transaction_id):
    """Delete a transaction"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))
    conn.commit()
    conn.close()


def update_transaction(transaction_id, date, description, amount, category, trans_type='expense'):
    """Update a transaction"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE transactions
        SET date = ?, description = ?, amount = ?, category = ?, type = ?
        WHERE id = ?
    """, (date, description, amount, category, trans_type, transaction_id))
    conn.commit()
    conn.close()


def update_transaction_receipt(transaction_id, receipt_path):
    """Update receipt path for a transaction"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE transactions SET receipt_path = ? WHERE id = ?", (receipt_path, transaction_id))
    conn.commit()
    conn.close()


# Budget functions
def create_budget(user_id, category, limit_amount, month):
    """Create a budget limit for a category"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO budgets (user_id, category, limit_amount, month)
        VALUES (?, ?, ?, ?)
    """, (user_id, category, limit_amount, month))
    conn.commit()
    conn.close()


def get_user_budgets(user_id, month):
    """Get user's budgets for a month"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, category, limit_amount
        FROM budgets
        WHERE user_id = ? AND month = ?
    """, (user_id, month))
    budgets = cursor.fetchall()
    conn.close()
    return budgets


# Bill reminder functions
def create_bill_reminder(user_id, bill_name, amount, due_date, category, recurring=1):
    """Create a bill reminder"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO bill_reminders (user_id, bill_name, amount, due_date, category, recurring)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, bill_name, amount, due_date, category, recurring))
    conn.commit()
    bill_id = cursor.lastrowid
    conn.close()
    return bill_id


def get_user_bill_reminders(user_id):
    """Get user's bill reminders"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, bill_name, amount, due_date, category, status, recurring
        FROM bill_reminders
        WHERE user_id = ?
        ORDER BY due_date ASC
    """, (user_id,))
    bills = cursor.fetchall()
    conn.close()
    return bills


def update_bill_status(bill_id, status):
    """Update bill reminder status"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE bill_reminders SET status = ? WHERE id = ?", (status, bill_id))
    conn.commit()
    conn.close()


# Financial goal functions
def create_financial_goal(user_id, goal_name, target_amount, target_date, goal_type='general'):
    """Create a financial goal"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO financial_goals (user_id, goal_name, target_amount, target_date, goal_type)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, goal_name, target_amount, target_date, goal_type))
    conn.commit()
    goal_id = cursor.lastrowid
    conn.close()
    return goal_id


def get_user_financial_goals(user_id):
    """Get user's financial goals"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, goal_name, target_amount, current_amount, target_date, goal_type, status
        FROM financial_goals
        WHERE user_id = ?
        ORDER BY target_date ASC
    """, (user_id,))
    goals = cursor.fetchall()
    conn.close()
    return goals


def update_goal_progress(goal_id, current_amount):
    """Update goal progress"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE financial_goals SET current_amount = ? WHERE id = ?", (current_amount, goal_id))
    conn.commit()
    conn.close()


# Credit card functions
def add_credit_card(user_id, card_name, bank_name, last4, credit_limit, due_date, min_payment, interest_rate):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO credit_cards (user_id, card_name, bank_name, last4, credit_limit, due_date, min_payment, interest_rate)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, card_name, bank_name, last4, credit_limit, due_date, min_payment, interest_rate))
    conn.commit()
    cid = cursor.lastrowid
    conn.close()
    return cid


def get_user_credit_cards(user_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, card_name, bank_name, last4, credit_limit, used_amount, due_date, min_payment, interest_rate, status
        FROM credit_cards WHERE user_id = ? ORDER BY created_at DESC
    """, (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_credit_card_by_id(card_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, card_name, bank_name, last4, credit_limit, used_amount, due_date, min_payment, interest_rate, status
        FROM credit_cards WHERE id = ?
    """, (card_id,))
    row = cursor.fetchone()
    conn.close()
    return row


def update_credit_card(card_id, card_name, bank_name, last4, credit_limit, due_date, min_payment, interest_rate):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE credit_cards SET card_name=?, bank_name=?, last4=?, credit_limit=?,
        due_date=?, min_payment=?, interest_rate=? WHERE id=?
    """, (card_name, bank_name, last4, credit_limit, due_date, min_payment, interest_rate, card_id))
    conn.commit()
    conn.close()


def update_card_used_amount(card_id, amount_delta):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE credit_cards SET used_amount = used_amount + ? WHERE id = ?", (amount_delta, card_id))
    conn.commit()
    conn.close()


def delete_credit_card(card_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM credit_cards WHERE id = ?", (card_id,))
    conn.commit()
    conn.close()

