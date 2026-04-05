import smtplib
import json
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime

ALERT_EMAIL = "panditraushan84@gmail.com"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587

# Sender = same Gmail account. Set via env vars OR entered in the UI.
# Get App Password: myaccount.google.com → Security → 2-Step Verification → App Passwords
SMTP_USER = os.getenv("SMTP_USER", "panditraushan84@gmail.com")
SMTP_PASS = os.getenv("SMTP_PASS", "bvfnytcjmwlmkxmk")

_push_subscriptions = []
_dismissed_alerts = set()
_overspend_email_count = 0   # Track how many overspend emails sent
MAX_OVERSPEND_EMAILS = 3     # 1 initial + 2 reminders


def _send_email(subject: str, html_body: str) -> bool:
    if not SMTP_USER or not SMTP_PASS:
        print("[Email] SMTP_PASS not set.")
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = SMTP_USER
        msg["To"] = ALERT_EMAIL
        msg.attach(MIMEText(html_body, "html"))
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(SMTP_USER, ALERT_EMAIL, msg.as_string())
        print(f"[Email] OK Sent to {ALERT_EMAIL}: {subject}")
        return True
    except Exception as e:
        print(f"[Email] FAILED: {e}")
        return False


def _build_alert_email(income, total_expense, savings, savings_rate, overshoot, expenses,
                       reminder_num=1, remaining=2):
    status_color = "#ff4444" if overshoot > 0 else ("#ffcc00" if savings_rate < 20 else "#00ffd5")
    status_text = "🚨 OVER BUDGET" if overshoot > 0 else ("⚠️ LOW SAVINGS" if savings_rate < 20 else "✅ ON TRACK")
    top_cats = sorted(expenses.items(), key=lambda x: x[1], reverse=True)[:5] if expenses else []
    rows = "".join(
        f"<tr><td style='padding:8px 12px;border-bottom:1px solid #1a3a3a;'>{c}</td>"
        f"<td style='padding:8px 12px;border-bottom:1px solid #1a3a3a;color:#ff9999;font-weight:bold;'>₹{a:,.0f}</td>"
        f"<td style='padding:8px 12px;border-bottom:1px solid #1a3a3a;color:#b0b0b0;'>{round(a/income*100,1) if income>0 else 0}%</td></tr>"
        for c, a in top_cats
    )
    overshoot_row = f"""
        <tr style='background:rgba(255,68,68,0.15);'>
            <td style='padding:10px 12px;color:#ff4444;font-weight:bold;'>⚠️ Overspent By</td>
            <td style='padding:10px 12px;color:#ff4444;font-weight:bold;'>₹{overshoot:,.0f}</td>
        </tr>""" if overshoot > 0 else ""

    return f"""
    <!DOCTYPE html>
    <html><body style="margin:0;padding:0;background:#0a1628;font-family:Arial,sans-serif;">
    <div style="max-width:600px;margin:20px auto;background:#0f2027;border-radius:16px;overflow:hidden;border:1px solid #00ffd5;">

      <!-- Header -->
      <div style="background:linear-gradient(135deg,#0f2027,#203a43);padding:30px;text-align:center;border-bottom:2px solid #00ffd5;">
        <h1 style="color:#00ffd5;margin:0;font-size:28px;">💰 FinanceAI</h1>
        <p style="color:#b0b0b0;margin:8px 0 0;">Financial Alert — {datetime.now().strftime('%B %d, %Y %H:%M')}</p>
        <div style="margin-top:15px;padding:10px 20px;background:{status_color}22;border:2px solid {status_color};border-radius:8px;display:inline-block;">
          <span style="color:{status_color};font-size:18px;font-weight:bold;">{status_text}</span>
        </div>
        <div style="margin-top:10px;color:#ffcccc;font-size:0.88em;">
          {'<span style="background:rgba(255,255,255,0.15);padding:4px 12px;border-radius:20px;">&#128276; Reminder ' + str(reminder_num) + ' of ' + str(MAX_OVERSPEND_EMAILS) + ' &nbsp;&bull;&nbsp; ' + (str(remaining) + ' reminder(s) remaining' if remaining > 0 else 'Final reminder &mdash; no more alerts will be sent') + '</span>' if reminder_num > 0 else ''}
        </div>
      </div>

      <!-- Summary Cards -->
      <div style="padding:25px;">
        <table style="width:100%;border-collapse:collapse;margin-bottom:20px;">
          <tr>
            <td style="padding:15px;background:rgba(0,255,200,0.08);border-radius:10px;text-align:center;width:33%;">
              <div style="color:#b0b0b0;font-size:12px;margin-bottom:5px;">INCOME</div>
              <div style="color:#00ffd5;font-size:22px;font-weight:bold;">₹{income:,.0f}</div>
            </td>
            <td style="width:2%;"></td>
            <td style="padding:15px;background:rgba(255,100,100,0.08);border-radius:10px;text-align:center;width:33%;">
              <div style="color:#b0b0b0;font-size:12px;margin-bottom:5px;">EXPENSES</div>
              <div style="color:#ff9999;font-size:22px;font-weight:bold;">₹{total_expense:,.0f}</div>
            </td>
            <td style="width:2%;"></td>
            <td style="padding:15px;background:rgba(0,255,200,0.08);border-radius:10px;text-align:center;width:33%;">
              <div style="color:#b0b0b0;font-size:12px;margin-bottom:5px;">SAVINGS</div>
              <div style="color:#00ffd5;font-size:22px;font-weight:bold;">₹{savings:,.0f}</div>
              <div style="color:#b0b0b0;font-size:11px;">{savings_rate}% rate</div>
            </td>
          </tr>
        </table>

        {f'<div style="background:rgba(255,68,68,0.15);border:1px solid #ff4444;border-radius:10px;padding:15px;margin-bottom:20px;text-align:center;"><span style="color:#ff4444;font-size:16px;font-weight:bold;">🚨 You have overspent by ₹{overshoot:,.0f} this month!</span></div>' if overshoot > 0 else ''}

        <!-- Spending Breakdown -->
        {'<h3 style="color:#00ffd5;margin:0 0 12px;">📊 Spending Breakdown</h3><table style="width:100%;border-collapse:collapse;background:rgba(255,255,255,0.03);border-radius:10px;overflow:hidden;"><tr style="background:rgba(0,255,200,0.15);"><th style="padding:10px 12px;text-align:left;color:#00ffd5;">Category</th><th style="padding:10px 12px;text-align:left;color:#00ffd5;">Amount</th><th style="padding:10px 12px;text-align:left;color:#00ffd5;">% of Income</th></tr>' + rows + '</table>' if rows else ''}

        <!-- CTA -->
        <div style="text-align:center;margin-top:25px;">
          <a href="http://localhost:5000/features" style="background:#00ffd5;color:#0f2027;padding:12px 30px;border-radius:8px;text-decoration:none;font-weight:bold;font-size:15px;">📈 View Full Dashboard</a>
        </div>
      </div>

      <!-- Footer -->
      <div style="padding:15px;text-align:center;border-top:1px solid #1a3a3a;">
        <p style="color:#555;font-size:12px;margin:0;">FinanceAI Alert System • panditraushan84@gmail.com</p>
      </div>
    </div>
    </body></html>
    """


def _send_overspend_email(income, total_expense, savings, savings_rate, overshoot, expenses) -> dict:
    """Send overspend alert email — max 3 times (1 initial + 2 reminders). Returns status dict."""
    global _overspend_email_count

    if _overspend_email_count >= MAX_OVERSPEND_EMAILS:
        remaining = 0
        return {"sent": False, "reason": "limit_reached", "count": _overspend_email_count, "remaining": 0}

    _overspend_email_count += 1
    remaining = MAX_OVERSPEND_EMAILS - _overspend_email_count

    if _overspend_email_count == 1:
        subject = "\U0001f6a8 FinanceAI ALERT: You have exceeded your salary!"
    elif _overspend_email_count == 2:
        subject = "\u26a0\ufe0f FinanceAI REMINDER 1/2: Still overspending your salary!"
    else:
        subject = "\U0001f534 FinanceAI FINAL REMINDER 2/2: Overspending continues - Take action now!"

    html = _build_alert_email(income, total_expense, savings, savings_rate, overshoot, expenses,
                              reminder_num=_overspend_email_count, remaining=remaining)
    sent = _send_email(subject, html)
    return {"sent": sent, "count": _overspend_email_count, "remaining": remaining}


def reset_overspend_counter():
    """Reset counter when user fixes their spending (expenses back under income)."""
    global _overspend_email_count
    _overspend_email_count = 0


def _send_push(title: str, body: str, url: str = "http://localhost:5000") -> dict:
    if not _push_subscriptions:
        return {"sent": 0, "reason": "No push subscribers"}
    try:
        from pywebpush import webpush, WebPushException
        vapid_private = os.getenv("VAPID_PRIVATE_KEY", "")
        vapid_email = f"mailto:{ALERT_EMAIL}"
        if not vapid_private:
            return {"sent": 0, "reason": "VAPID_PRIVATE_KEY not set"}

        sent = 0
        payload = json.dumps({"title": title, "body": body, "url": url})
        for sub in list(_push_subscriptions):
            try:
                webpush(
                    subscription_info=sub,
                    data=payload,
                    vapid_private_key=vapid_private,
                    vapid_claims={"sub": vapid_email}
                )
                sent += 1
            except WebPushException as e:
                if "410" in str(e) or "404" in str(e):
                    _push_subscriptions.remove(sub)
        return {"sent": sent}
    except ImportError:
        return {"sent": 0, "reason": "pywebpush not installed"}
    except Exception as e:
        return {"sent": 0, "reason": str(e)}


def add_push_subscription(subscription: dict):
    if subscription not in _push_subscriptions:
        _push_subscriptions.append(subscription)


def check_and_send_alerts(income: float, expenses: dict, session_summary: dict) -> list:
    """
    Run all alert checks. Send email + push for triggered alerts.
    Returns list of alert dicts.
    """
    alerts = []
    total_expense = sum(expenses.values()) if expenses else session_summary.get("total_expense", 0)
    savings = income - total_expense

    # 1. Expenses > Income
    if income > 0 and total_expense > income:
        overshoot = total_expense - income
        alert = {
            "id": "expense_exceed_income",
            "type": "expense_exceed_income",
            "severity": "critical",
            "message": f"\U0001f6a8 Expenses (\u20b9{total_expense:,.0f}) exceed income (\u20b9{income:,.0f}) by \u20b9{overshoot:,.0f}!",
            "data": {"income": income, "expense": total_expense, "overshoot": overshoot}
        }
        alerts.append(alert)
        if alert["id"] not in _dismissed_alerts:
            _send_email(
                "\U0001f6a8 FinanceAI Alert: Expenses Exceed Income",
                _expense_exceed_email(income, total_expense, overshoot)
            )
            _send_push(
                "\U0001f6a8 Expenses Exceed Income!",
                f"Your expenses \u20b9{total_expense:,.0f} exceed income \u20b9{income:,.0f} by \u20b9{overshoot:,.0f}"
            )

    # If expenses are back under income, reset the counter for next time
    if income > 0 and total_expense <= income:
        reset_overspend_counter()

    # 2. Savings rate < 10%
    elif income > 0:
        savings_rate = (savings / income) * 100
        if savings_rate < 10:
            alert = {
                "id": "low_savings",
                "type": "low_savings",
                "severity": "high",
                "message": f"⚠️ Low savings rate: {savings_rate:.1f}%. Target at least 20%.",
                "data": {"savings_rate": round(savings_rate, 1), "savings": savings}
            }
            alerts.append(alert)
            if alert["id"] not in _dismissed_alerts:
                _send_push("⚠️ Low Savings Alert", f"Savings rate is only {savings_rate:.1f}%")

    # 3. Individual category > 40% of income
    for cat, amt in expenses.items():
        if income > 0 and amt > income * 0.4:
            pct = round(amt / income * 100, 1)
            alert = {
                "id": f"high_category_{cat}",
                "type": "high_category_spend",
                "severity": "medium",
                "message": f"📊 {cat} spending (₹{amt:,.0f}) is {pct}% of your income.",
                "data": {"category": cat, "amount": amt, "pct": pct}
            }
            alerts.append(alert)

    return alerts


def send_weekly_summary(income: float, expenses: dict, transactions_count: int, savings: float) -> bool:
    """Send weekly financial summary email."""
    total_expense = sum(expenses.values())
    savings_rate = round((savings / income * 100) if income > 0 else 0, 1)
    top_cats = sorted(expenses.items(), key=lambda x: x[1], reverse=True)[:3]

    rows = "".join(
        f"<tr><td style='padding:8px;border-bottom:1px solid #333;'>{c}</td>"
        f"<td style='padding:8px;border-bottom:1px solid #333;color:#ff9999;'>₹{a:,.0f}</td></tr>"
        for c, a in top_cats
    )

    html = f"""
    <div style="font-family:Arial;background:#0f2027;color:white;padding:30px;border-radius:12px;max-width:600px;">
        <h2 style="color:#00ffd5;">📊 Weekly Financial Summary</h2>
        <p style="color:#b0b0b0;">{datetime.now().strftime('%B %d, %Y')}</p>
        <table style="width:100%;margin:20px 0;">
            <tr><td style="padding:10px;background:rgba(0,255,200,0.1);border-radius:8px;">
                <strong style="color:#00ffd5;">Income</strong><br>
                <span style="font-size:1.5em;">₹{income:,.0f}</span>
            </td></tr>
            <tr><td style="padding:10px;background:rgba(255,100,100,0.1);border-radius:8px;margin-top:10px;">
                <strong style="color:#ff9999;">Total Expenses</strong><br>
                <span style="font-size:1.5em;">₹{total_expense:,.0f}</span>
            </td></tr>
            <tr><td style="padding:10px;background:rgba(0,255,200,0.1);border-radius:8px;">
                <strong style="color:#00ffd5;">Savings</strong><br>
                <span style="font-size:1.5em;">₹{savings:,.0f} ({savings_rate}%)</span>
            </td></tr>
        </table>
        <h3 style="color:#00ffd5;">Top Spending Categories</h3>
        <table style="width:100%;border-collapse:collapse;">
            <tr style="background:rgba(0,255,200,0.2);">
                <th style="padding:8px;text-align:left;">Category</th>
                <th style="padding:8px;text-align:left;">Amount</th>
            </tr>
            {rows}
        </table>
        <p style="color:#b0b0b0;margin-top:20px;">Transactions this period: {transactions_count}</p>
        <a href="http://localhost:5000/features" style="background:#00ffd5;color:#0f2027;padding:10px 20px;border-radius:8px;text-decoration:none;font-weight:bold;">View Dashboard</a>
    </div>
    """
    return _send_email("📊 FinanceAI Weekly Summary", html)


def dismiss_alert(alert_id: str):
    _dismissed_alerts.add(alert_id)


def _expense_exceed_email(income, expense, overshoot):
    return f"""
    <div style="font-family:Arial;background:#0f2027;color:white;padding:30px;border-radius:12px;max-width:600px;">
        <h2 style="color:#ff4444;">🚨 Expenses Exceed Income!</h2>
        <p>Your spending has exceeded your income this month.</p>
        <table style="width:100%;margin:20px 0;">
            <tr><td style="padding:10px;color:#00ffd5;">Income</td><td style="color:#00ffd5;">₹{income:,.0f}</td></tr>
            <tr><td style="padding:10px;color:#ff9999;">Total Expenses</td><td style="color:#ff9999;">₹{expense:,.0f}</td></tr>
            <tr><td style="padding:10px;color:#ff4444;font-weight:bold;">Overshoot</td><td style="color:#ff4444;font-weight:bold;">₹{overshoot:,.0f}</td></tr>
        </table>
        <p style="color:#b0b0b0;">Please review your spending and cut non-essential expenses immediately.</p>
        <a href="http://localhost:5000/features" style="background:#00ffd5;color:#0f2027;padding:10px 20px;border-radius:8px;text-decoration:none;font-weight:bold;">Review Now</a>
    </div>
    """
