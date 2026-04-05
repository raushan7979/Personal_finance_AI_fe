"""
Spending Behavior Analysis Service
Detects patterns: weekend overspending, night-time spending, day-of-week trends,
category time patterns, and generates AI insights.
"""
import json
from collections import defaultdict
from datetime import datetime, timedelta
from database.models import get_connection
from services.ai_service import ask_ai

DEMO_USER_ID = 1

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _get_transactions(user_id, days=90):
    conn = get_connection()
    cur = conn.cursor()
    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    cur.execute("""
        SELECT date, amount, category, description, created_at
        FROM transactions
        WHERE user_id=? AND type='expense' AND date >= ?
        ORDER BY date
    """, (user_id, since))
    rows = cur.fetchall()
    conn.close()
    return rows


def analyze_behavior(user_id):
    rows = _get_transactions(user_id, days=90)
    if not rows:
        return {
            "has_data": False,
            "message": "No transactions found in the last 90 days. Add transactions to see behavior patterns.",
            "patterns": [], "insights": [], "ai_summary": ""
        }

    # ── Build per-transaction metadata ───────────────────────────────────
    weekday_totals = defaultdict(float)   # 0=Mon … 6=Sun
    weekday_counts = defaultdict(int)
    weekend_total = 0.0
    weekday_total = 0.0
    weekend_count = 0
    weekday_count = 0

    # Night = 21:00-05:59, Morning = 06:00-11:59, Afternoon = 12:00-17:59, Evening = 18:00-20:59
    time_buckets = {"Night (9pm-6am)": 0.0, "Morning (6am-12pm)": 0.0,
                    "Afternoon (12pm-6pm)": 0.0, "Evening (6pm-9pm)": 0.0}
    time_counts = {k: 0 for k in time_buckets}

    cat_by_day = defaultdict(lambda: defaultdict(float))  # category -> weekday -> total
    monthly_totals = defaultdict(float)

    for date_str, amount, category, desc, created_at in rows:
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
        except Exception:
            continue
        wd = dt.weekday()  # 0=Mon, 6=Sun
        weekday_totals[wd] += amount
        weekday_counts[wd] += 1
        cat_by_day[category][wd] += amount
        monthly_totals[date_str[:7]] += amount

        if wd >= 5:  # Sat/Sun
            weekend_total += amount
            weekend_count += 1
        else:
            weekday_total += amount
            weekday_count += 1

        # Time of day from created_at
        try:
            ct = datetime.strptime(created_at[:19], "%Y-%m-%d %H:%M:%S")
            h = ct.hour
            if h >= 21 or h < 6:
                time_buckets["Night (9pm-6am)"] += amount
                time_counts["Night (9pm-6am)"] += 1
            elif h < 12:
                time_buckets["Morning (6am-12pm)"] += amount
                time_counts["Morning (6am-12pm)"] += 1
            elif h < 18:
                time_buckets["Afternoon (12pm-6pm)"] += amount
                time_counts["Afternoon (12pm-6pm)"] += 1
            else:
                time_buckets["Evening (6pm-9pm)"] += amount
                time_counts["Evening (6pm-9pm)"] += 1
        except Exception:
            pass

    total_spent = sum(weekday_totals.values())

    # ── Pattern detection ─────────────────────────────────────────────────
    patterns = []

    # 1. Weekend vs weekday
    avg_weekend_day = round(weekend_total / max(weekend_count, 1), 2)
    avg_weekday_day = round(weekday_total / max(weekday_count, 1), 2)
    weekend_pct = round((weekend_total / total_spent * 100) if total_spent > 0 else 0, 1)

    if avg_weekday_day > 0 and avg_weekend_day > avg_weekday_day * 1.3:
        diff_pct = round((avg_weekend_day - avg_weekday_day) / avg_weekday_day * 100, 1)
        patterns.append({
            "type": "weekend_overspending",
            "title": "Weekend Overspending",
            "icon": "&#128197;",
            "severity": "high" if diff_pct > 60 else "medium",
            "insight": f"You spend {diff_pct}% more per day on weekends (Rs.{avg_weekend_day:,.0f}/day) vs weekdays (Rs.{avg_weekday_day:,.0f}/day).",
            "weekend_avg": avg_weekend_day,
            "weekday_avg": avg_weekday_day,
            "weekend_pct_of_total": weekend_pct,
        })

    # 2. Night-time spending
    night_total = time_buckets["Night (9pm-6am)"]
    night_pct = round((night_total / total_spent * 100) if total_spent > 0 else 0, 1)
    if night_pct > 15:
        patterns.append({
            "type": "night_spending",
            "title": "Night-time Spending",
            "icon": "&#127769;",
            "severity": "medium",
            "insight": f"{night_pct}% of your spending (Rs.{night_total:,.0f}) happens at night (9pm–6am). This often indicates impulse purchases.",
            "night_pct": night_pct,
            "night_total": round(night_total, 2),
        })

    # 3. Heaviest spending day
    if weekday_totals:
        peak_day_idx = max(weekday_totals, key=weekday_totals.get)
        peak_day_name = DAYS[peak_day_idx]
        peak_day_total = round(weekday_totals[peak_day_idx], 2)
        peak_pct = round((peak_day_total / total_spent * 100) if total_spent > 0 else 0, 1)
        if peak_pct > 20:
            patterns.append({
                "type": "peak_day",
                "title": f"{peak_day_name} is Your Heaviest Spending Day",
                "icon": "&#128200;",
                "severity": "low",
                "insight": f"You spend the most on {peak_day_name}s — Rs.{peak_day_total:,.0f} ({peak_pct}% of total).",
                "peak_day": peak_day_name,
                "peak_total": peak_day_total,
                "peak_pct": peak_pct,
            })

    # 4. Month-over-month trend
    months = sorted(monthly_totals.keys())
    if len(months) >= 2:
        last = monthly_totals[months[-1]]
        prev = monthly_totals[months[-2]]
        if prev > 0 and last > 0:
            mom_change = round((last - prev) / prev * 100, 1)
            if abs(mom_change) > 15:
                direction = "increased" if mom_change > 0 else "decreased"
                patterns.append({
                    "type": "mom_trend",
                    "title": f"Spending {direction.title()} This Month",
                    "icon": "&#128200;" if mom_change > 0 else "&#128201;",
                    "severity": "high" if mom_change > 30 else "medium",
                    "insight": f"Your spending {direction} by {abs(mom_change)}% vs last month (Rs.{last:,.0f} vs Rs.{prev:,.0f}).",
                    "change_pct": mom_change,
                })

    # ── Day-of-week breakdown ─────────────────────────────────────────────
    dow_breakdown = [
        {"day": DAYS[i], "total": round(weekday_totals.get(i, 0), 2),
         "count": weekday_counts.get(i, 0),
         "pct": round((weekday_totals.get(i, 0) / total_spent * 100) if total_spent > 0 else 0, 1)}
        for i in range(7)
    ]

    # ── Time-of-day breakdown ─────────────────────────────────────────────
    tod_breakdown = [
        {"period": k, "total": round(v, 2), "count": time_counts[k],
         "pct": round((v / total_spent * 100) if total_spent > 0 else 0, 1)}
        for k, v in time_buckets.items()
    ]

    # ── AI summary ────────────────────────────────────────────────────────
    top_patterns = [p["insight"] for p in patterns[:3]]
    prompt = (
        f"Spending behavior analysis for last 90 days. Total spent: Rs.{total_spent:,.0f}. "
        f"Key patterns found: {json.dumps(top_patterns) if top_patterns else 'No strong patterns detected'}. "
        f"Weekend avg: Rs.{avg_weekend_day:,.0f}/day, Weekday avg: Rs.{avg_weekday_day:,.0f}/day. "
        "In 2-3 sentences, summarise the spending behavior and give one specific improvement tip. Be concise."
    )
    ai_summary = ask_ai(prompt)

    return {
        "has_data": True,
        "total_spent": round(total_spent, 2),
        "transactions_analysed": len(rows),
        "patterns": patterns,
        "dow_breakdown": dow_breakdown,
        "tod_breakdown": tod_breakdown,
        "ai_summary": ai_summary,
        "period_days": 90,
    }
