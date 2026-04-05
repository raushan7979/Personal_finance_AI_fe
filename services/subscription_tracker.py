"""
Subscription Tracker Service
- Detect recurring payments from transaction history
- Manage active subscriptions
- AI-powered cancellation suggestions for unused ones
"""
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta
from database.models import get_connection
from services.ai_service import ask_ai

DEMO_USER_ID = 1

# Known subscription keywords for smarter detection
SUBSCRIPTION_KEYWORDS = [
    'netflix', 'spotify', 'amazon prime', 'hotstar', 'disney', 'youtube premium',
    'google one', 'icloud', 'dropbox', 'adobe', 'microsoft', 'office 365',
    'gym', 'membership', 'subscription', 'prime', 'zee5', 'sonyliv', 'jiocinema',
    'swiggy one', 'zomato pro', 'linkedin', 'coursera', 'udemy', 'notion',
    'slack', 'zoom', 'github', 'apple', 'playstation', 'xbox'
]


def _normalize(text):
    """Lowercase and strip for comparison."""
    return re.sub(r'\s+', ' ', (text or '').lower().strip())


def detect_recurring_payments(user_id):
    """
    Scan transaction history to detect recurring payments.
    A payment is recurring if the same description+amount appears in 2+ different months.
    Returns list of detected subscriptions (not yet saved).
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT description, amount, date, category
        FROM transactions
        WHERE user_id=? AND type='expense' AND description IS NOT NULL AND description != ''
        ORDER BY date DESC
    """, (user_id,))
    rows = cur.fetchall()
    conn.close()

    # Group by (normalized_description, amount) -> list of months seen
    groups = defaultdict(list)
    for desc, amount, date, category in rows:
        key = (_normalize(desc), round(amount, 2))
        month = date[:7]  # YYYY-MM
        if month not in groups[key]:
            groups[key].append(month)

    detected = []
    for (desc, amount), months in groups.items():
        if len(months) >= 2:  # appeared in 2+ months = recurring
            is_known = any(kw in desc for kw in SUBSCRIPTION_KEYWORDS)
            detected.append({
                "name": desc.title(),
                "amount": amount,
                "frequency": "monthly",
                "months_seen": sorted(months, reverse=True),
                "last_charged": sorted(months, reverse=True)[0],
                "is_known_service": is_known,
                "auto_detected": True
            })

    # Sort by amount descending
    detected.sort(key=lambda x: x["amount"], reverse=True)
    return detected


def save_subscription(user_id, name, amount, frequency, category, last_charged=None, auto_detected=0):
    """Save a subscription to the database."""
    conn = get_connection()
    cur = conn.cursor()
    # Avoid duplicates by name+amount
    cur.execute("""
        SELECT id FROM subscriptions
        WHERE user_id=? AND LOWER(name)=LOWER(?) AND amount=?
    """, (user_id, name, amount))
    if cur.fetchone():
        conn.close()
        return None  # already exists
    cur.execute("""
        INSERT INTO subscriptions (user_id, name, amount, frequency, category, last_charged, auto_detected)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, name, amount, frequency, category,
          last_charged or datetime.now().strftime("%Y-%m-%d"), auto_detected))
    conn.commit()
    sid = cur.lastrowid
    conn.close()
    return sid


def get_subscriptions(user_id):
    """Get all active subscriptions for a user."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, name, amount, frequency, category, status, last_charged, auto_detected
        FROM subscriptions WHERE user_id=? ORDER BY amount DESC
    """, (user_id,))
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "id": r[0], "name": r[1], "amount": r[2], "frequency": r[3],
            "category": r[4], "status": r[5], "last_charged": r[6],
            "auto_detected": bool(r[7])
        }
        for r in rows
    ]


def cancel_subscription(user_id, sub_id):
    """Mark a subscription as cancelled."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE subscriptions SET status='cancelled'
        WHERE id=? AND user_id=?
    """, (sub_id, user_id))
    conn.commit()
    affected = cur.rowcount
    conn.close()
    return affected > 0


def delete_subscription(user_id, sub_id):
    """Delete a subscription record."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM subscriptions WHERE id=? AND user_id=?", (sub_id, user_id))
    conn.commit()
    affected = cur.rowcount
    conn.close()
    return affected > 0


def get_cancellation_suggestions(user_id):
    """
    Use AI to suggest which subscriptions to cancel.
    Logic: subscriptions not charged in last 60 days are flagged as potentially unused.
    AI then provides a reasoned recommendation.
    """
    subs = get_subscriptions(user_id)
    active = [s for s in subs if s["status"] == "active"]
    if not active:
        return {"suggestions": [], "ai_advice": "No active subscriptions found.", "total_monthly": 0}

    cutoff = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")
    unused = [s for s in active if s["last_charged"] and s["last_charged"] < cutoff]
    total_monthly = round(sum(
        s["amount"] if s["frequency"] == "monthly"
        else s["amount"] / 12 if s["frequency"] == "yearly"
        else s["amount"] * 4 if s["frequency"] == "weekly"
        else s["amount"]
        for s in active
    ), 2)

    prompt = (
        f"I have {len(active)} active subscriptions costing Rs.{total_monthly}/month total. "
        f"Active subscriptions: {json.dumps([{'name': s['name'], 'amount': s['amount'], 'frequency': s['frequency']} for s in active])}. "
        f"Potentially unused (not charged in 60+ days): {json.dumps([s['name'] for s in unused])}. "
        "In 3-4 sentences, suggest which ones to cancel and why. Be specific and concise."
    )
    ai_advice = ask_ai(prompt)

    return {
        "suggestions": [
            {
                "id": s["id"],
                "name": s["name"],
                "amount": s["amount"],
                "frequency": s["frequency"],
                "last_charged": s["last_charged"],
                "reason": "Not charged in 60+ days — possibly unused"
            }
            for s in unused
        ],
        "ai_advice": ai_advice,
        "total_monthly": total_monthly,
        "active_count": len(active),
        "unused_count": len(unused)
    }
