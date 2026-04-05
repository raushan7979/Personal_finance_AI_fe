"""
Fraud / Unusual Spending Detection Service
- Detects abnormal transactions using statistical analysis
- Flags large single transactions, duplicates, unusual categories, velocity spikes
- Generates instant AI alerts
"""
import json
import statistics
from collections import defaultdict
from datetime import datetime, timedelta
from database.models import get_connection
from services.ai_service import ask_ai

DEMO_USER_ID = 1


def _get_all_transactions(user_id, days=90):
    """Fetch last N days of expense transactions."""
    conn = get_connection()
    cur = conn.cursor()
    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    cur.execute("""
        SELECT id, date, description, amount, category
        FROM transactions
        WHERE user_id=? AND type='expense' AND date >= ?
        ORDER BY date DESC
    """, (user_id, since))
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "date": r[1], "description": r[2] or "",
             "amount": r[3], "category": r[4]} for r in rows]


def detect_anomalies(user_id):
    """
    Run all anomaly detection checks and return flagged transactions with reasons.
    Checks:
      1. Large amount — transaction > mean + 2.5*stdev of its category
      2. Duplicate — same description+amount within 3 days
      3. Velocity spike — more than 5 transactions in a single day
      4. New category — category never seen before last 30 days
      5. Round-number large amounts — e.g. exactly 10000, 50000 (common in fraud)
    """
    txs = _get_all_transactions(user_id, days=90)
    if not txs:
        return {"anomalies": [], "total_checked": 0, "alert_count": 0,
                "ai_summary": "No transactions found in the last 90 days."}

    anomalies = []
    flagged_ids = set()

    # ── 1. Large amount per category (Z-score) ──────────────────────────────
    cat_amounts = defaultdict(list)
    for t in txs:
        cat_amounts[t["category"]].append(t["amount"])

    for t in txs:
        cat = t["category"]
        amounts = cat_amounts[cat]
        if len(amounts) >= 3:
            mean = statistics.mean(amounts)
            stdev = statistics.stdev(amounts)
            if stdev > 0:
                z = (t["amount"] - mean) / stdev
                if z > 2.5 and t["id"] not in flagged_ids:
                    anomalies.append({
                        "id": t["id"], "date": t["date"],
                        "description": t["description"],
                        "amount": t["amount"], "category": t["category"],
                        "reason": f"Unusually large for {cat} (Rs.{mean:.0f} avg, z={z:.1f})",
                        "severity": "high" if z > 3.5 else "medium"
                    })
                    flagged_ids.add(t["id"])

    # ── 2. Duplicate transactions ────────────────────────────────────────────
    seen = {}
    for t in txs:
        key = (t["description"].lower().strip(), round(t["amount"], 2))
        if key in seen:
            prev = seen[key]
            days_diff = abs((datetime.strptime(t["date"], "%Y-%m-%d") -
                             datetime.strptime(prev["date"], "%Y-%m-%d")).days)
            if days_diff <= 3 and t["id"] not in flagged_ids:
                anomalies.append({
                    "id": t["id"], "date": t["date"],
                    "description": t["description"],
                    "amount": t["amount"], "category": t["category"],
                    "reason": f"Possible duplicate of transaction on {prev['date']}",
                    "severity": "high"
                })
                flagged_ids.add(t["id"])
        else:
            seen[key] = t

    # ── 3. Velocity spike — many transactions in one day ────────────────────
    day_counts = defaultdict(list)
    for t in txs:
        day_counts[t["date"]].append(t)

    for date, day_txs in day_counts.items():
        if len(day_txs) > 5:
            for t in day_txs:
                if t["id"] not in flagged_ids:
                    anomalies.append({
                        "id": t["id"], "date": t["date"],
                        "description": t["description"],
                        "amount": t["amount"], "category": t["category"],
                        "reason": f"Velocity spike: {len(day_txs)} transactions on {date}",
                        "severity": "medium"
                    })
                    flagged_ids.add(t["id"])

    # ── 4. New category (not seen in prior 60 days, appeared in last 30) ────
    cutoff_new = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    cutoff_old = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")
    old_cats = {t["category"] for t in txs if t["date"] < cutoff_new}
    for t in txs:
        if t["date"] >= cutoff_new and t["category"] not in old_cats:
            if t["id"] not in flagged_ids:
                anomalies.append({
                    "id": t["id"], "date": t["date"],
                    "description": t["description"],
                    "amount": t["amount"], "category": t["category"],
                    "reason": f"New spending category '{t['category']}' not seen before",
                    "severity": "low"
                })
                flagged_ids.add(t["id"])

    # ── 5. Suspiciously round large amounts ─────────────────────────────────
    round_thresholds = [5000, 10000, 25000, 50000, 100000]
    for t in txs:
        if t["amount"] in round_thresholds and t["id"] not in flagged_ids:
            anomalies.append({
                "id": t["id"], "date": t["date"],
                "description": t["description"],
                "amount": t["amount"], "category": t["category"],
                "reason": f"Suspiciously round large amount (Rs.{int(t['amount']):,})",
                "severity": "medium"
            })
            flagged_ids.add(t["id"])

    # Sort: high severity first, then by date
    severity_order = {"high": 0, "medium": 1, "low": 2}
    anomalies.sort(key=lambda x: (severity_order.get(x["severity"], 3), x["date"]), reverse=False)
    anomalies.sort(key=lambda x: severity_order.get(x["severity"], 3))

    # AI summary
    ai_summary = ""
    if anomalies:
        top = anomalies[:5]
        prompt = (
            f"I detected {len(anomalies)} unusual transactions out of {len(txs)} checked. "
            f"Top anomalies: {json.dumps([{'amount': a['amount'], 'reason': a['reason'], 'category': a['category']} for a in top])}. "
            "In 2-3 sentences, summarise the risk and give one immediate action. Be concise."
        )
        ai_summary = ask_ai(prompt)
    else:
        ai_summary = "No unusual transactions detected. Your spending patterns look normal."

    high = sum(1 for a in anomalies if a["severity"] == "high")
    medium = sum(1 for a in anomalies if a["severity"] == "medium")

    return {
        "anomalies": anomalies,
        "total_checked": len(txs),
        "alert_count": len(anomalies),
        "high_severity": high,
        "medium_severity": medium,
        "low_severity": len(anomalies) - high - medium,
        "ai_summary": ai_summary,
        "scanned_days": 90
    }
