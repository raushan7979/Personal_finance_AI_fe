from flask import Blueprint, render_template, request, jsonify, send_file, current_app
from services.ai_service import ask_ai
from services.finance_service import calculate_summary
from services.data_service import load_data
from database.models import (
    add_transaction, get_user_transactions, delete_transaction as db_delete_transaction,
    update_transaction, get_transaction_by_id, update_transaction_receipt,
    add_credit_card, get_user_credit_cards, get_credit_card_by_id,
    update_credit_card, update_card_used_amount, delete_credit_card
)
from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from datetime import datetime
import json
import os
import base64
from werkzeug.utils import secure_filename

main = Blueprint("main", __name__)

# Global variable to store current session data
current_session = {
    "income": 0,
    "expenses": {},
    "credit_card_expenses": 0,  # Track total credit card spending separately
    "loss": 0,  # Track losses separately from savings
    "summary": {},
    "credit_cards": {
        "card_1": {"name": "1", "limit": 0, "used": 0, "available": 0}
    }
}

def update_credit_card_availability():
    global current_session
    for card_key, card in current_session["credit_cards"].items():
        card["available"] = card.get("limit", 0) - card.get("used", 0)

@main.route("/", methods=["GET"])
def home():
    return render_template("index.html")  # Home page

@main.route("/input", methods=["GET"])
def input_page():
    return render_template("input.html")  # Financial data entry page

@main.route("/dashboard", methods=["POST"])
def dashboard():
    # Get manual entry values
    income = int(request.form.get("income", 0))
    expenses = {
        "Rent": int(request.form.get("rent", 0)),
        "Food": int(request.form.get("food", 0)),
        "Transport": int(request.form.get("transport", 0)),
        "Shopping": int(request.form.get("shopping", 0)),
        "Entertainment": int(request.form.get("entertainment", 0)),
        "EMI": int(request.form.get("emi", 0)),
        "Utilities": int(request.form.get("utilities", 0)),
        "Healthcare": int(request.form.get("healthcare", 0)),
        "Others": int(request.form.get("others", 0)),
    }

    summary = calculate_summary(income, expenses)

    # Set up credit card - always available, limit based on income
    card_1_limit = income * 2  # Credit limit is 2x income

    # AI advice - include loss information if applicable
    loss_info = f" I have a loss of ₹{summary['loss']}." if summary['loss'] > 0 else ""
    advice = ask_ai(f"My income is {income} and expenses are {expenses}. {loss_info} Give financial advice.")

    # Store in session for real-time updates
    global current_session
    current_session = {
        "income": income,
        "expenses": expenses,
        "credit_card_expenses": current_session.get("credit_card_expenses", 0),
        "loss": summary.get("loss", 0),  # Track losses separately
        "summary": summary,
        "credit_cards": {
            "card_1": {"name": "1", "limit": card_1_limit, "used": current_session.get("credit_cards", {}).get("card_1", {}).get("used", 0), "available": 0}
        }
    }
    update_credit_card_availability()

    return render_template("dashboard.html",
                           income=income,
                           expenses=expenses,
                           summary=summary,
                           advice=advice,
                           credit_cards=current_session.get("credit_cards", {}),
                           credit_card_expenses=current_session.get("credit_card_expenses", 0))


@main.route("/add-quick-expense", methods=["POST"])
def add_quick_expense():
    """Handle quick expense addition via AJAX"""
    try:
        global current_session
        
        # Initialize current_session if not set
        if not current_session:
            current_session = {
                "income": 0,
                "expenses": {},
                "credit_card_expenses": 0,
                "loss": 0,
                "summary": {},
                "credit_cards": {
                    "card_1": {"name": "1", "limit": 0, "used": 0, "available": 0}
                }
            }
        
        data = request.get_json()
        amount = data.get("amount", 0)
        category = data.get("category", "Other")
        description = data.get("description", "")
        payment_method = data.get("paymentMethod", "savings")
        
        # Validate input
        if not amount or amount <= 0:
            return jsonify({"success": False, "message": "Invalid amount"}), 400
        
        if not category:
            return jsonify({"success": False, "message": "Category is required"}), 400
        
        # Check and handle payment method
        if payment_method == "card_1":
            card = current_session["credit_cards"].get("card_1")
            if not card:
                return jsonify({"success": False, "message": "Credit card not available"}), 400

            # Allow overspending on credit cards (available can go negative)
            # Add to credit card expenses (tracked separately)
            current_session["credit_card_expenses"] += amount
            current_session["credit_cards"]["card_1"]["used"] += amount
            update_credit_card_availability()

            # For credit card payments, add to regular expenses only if we're already in deficit
            regular_expenses_total = sum(current_session["expenses"].values())
            if current_session["income"] - regular_expenses_total <= 0:
                # Only add to regular expenses if we're already in deficit
                if category in current_session["expenses"]:
                    current_session["expenses"][category] += amount
                else:
                    current_session["expenses"][category] = amount

        elif payment_method == "savings":
            if category in current_session["expenses"]:
                current_session["expenses"][category] += amount
            else:
                current_session["expenses"][category] = amount
        else:
            return jsonify({"success": False, "message": "Unknown payment method"}), 400
        
        # Recalculate summary with separate loss tracking
        current_session["summary"] = calculate_summary(
            current_session["income"], 
            current_session["expenses"]
        )
        current_session["loss"] = current_session["summary"].get("loss", 0)
        
        return jsonify({
            "success": True, 
            "message": "Expense added successfully",
            "data": {
                "amount": amount,
                "category": category,
                "description": description,
                "payment_method": payment_method
            }
        }), 200
        
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/get-dashboard-data", methods=["GET"])
def get_dashboard_data():
    """Get updated dashboard data for real-time updates"""
    global current_session
    
    # Initialize current_session if not set
    if not current_session:
        current_session = {
            "income": 0,
            "expenses": {},
            "credit_card_expenses": 0,
            "loss": 0,
            "summary": {},
            "credit_cards": {
                "card_1": {"name": "1", "limit": 0, "used": 0, "available": 0}
            }
        }
    
    update_credit_card_availability()
    return jsonify({
        "success": True,
        "income": current_session.get("income", 0),
        "total_expense": current_session.get("summary", {}).get("total_expense", 0),
        "savings": current_session.get("summary", {}).get("savings", 0),
        "loss": current_session.get("loss", 0),
        "savings_rate": current_session.get("summary", {}).get("savings_rate", 0),
        "score": current_session.get("summary", {}).get("score", 0),
        "expenses": current_session.get("expenses", {}),
        "credit_card_expenses": current_session.get("credit_card_expenses", 0),
        "credit_cards": current_session.get("credit_cards", {})
    }), 200


@main.route("/chat-ai", methods=["POST"])
def chat_ai():
    """Chat with AI about finances"""
    try:
        data = request.get_json()
        message = data.get("message", "")
        
        if not message:
            return jsonify({"reply": "Please ask me something about your finances."}), 200
        
        # Get context from session
        global current_session
        context = f"User's financial context: Income: {current_session.get('income', 'Not set')}, "
        context += f"Total Expenses: {current_session['summary'].get('total_expense', 0)}, "
        context += f"User message: {message}"
        
        # Get AI response
        reply = ask_ai(context)
        
        return jsonify({"reply": reply}), 200
        
    except Exception as e:
        return jsonify({"reply": f"Error: {str(e)}"}), 200


@main.route("/download-report", methods=["GET"])
def download_report():
    """Generate and download financial report as PDF"""
    try:
        global current_session

        income = current_session.get("income", 0)
        summary = current_session.get("summary", {})
        expenses = current_session.get("expenses", {})

        pdf_buffer = BytesIO()
        doc = SimpleDocTemplate(
            pdf_buffer, pagesize=letter,
            topMargin=0.5*inch, bottomMargin=0.5*inch,
            leftMargin=0.6*inch, rightMargin=0.6*inch
        )

        elements = []
        styles = getSampleStyleSheet()

        # ---- Styles ----
        title_style = ParagraphStyle(
            'Title', parent=styles['Heading1'],
            fontSize=22, textColor=colors.HexColor('#006666'),
            spaceAfter=6, alignment=1
        )
        sub_style = ParagraphStyle(
            'Sub', parent=styles['Normal'],
            fontSize=10, textColor=colors.HexColor('#555555'),
            spaceAfter=20, alignment=1
        )
        section_style = ParagraphStyle(
            'Section', parent=styles['Heading2'],
            fontSize=13, textColor=colors.HexColor('#006666'),
            spaceBefore=16, spaceAfter=8
        )

        tbl_header = colors.HexColor('#00b3a4')
        tbl_alt    = colors.HexColor('#e8faf8')
        tbl_white  = colors.white

        def make_table(data, col_widths):
            t = Table(data, colWidths=col_widths)
            style = [
                ('BACKGROUND',   (0,0), (-1,0),  tbl_header),
                ('TEXTCOLOR',    (0,0), (-1,0),  colors.white),
                ('FONTNAME',     (0,0), (-1,0),  'Helvetica-Bold'),
                ('FONTSIZE',     (0,0), (-1,-1), 10),
                ('ALIGN',        (0,0), (-1,-1), 'CENTER'),
                ('VALIGN',       (0,0), (-1,-1), 'MIDDLE'),
                ('ROWBACKGROUNDS',(0,1),(-1,-1), [tbl_white, tbl_alt]),
                ('GRID',         (0,0), (-1,-1), 0.5, colors.HexColor('#cccccc')),
                ('BOTTOMPADDING',(0,0), (-1,-1), 8),
                ('TOPPADDING',   (0,0), (-1,-1), 8),
            ]
            t.setStyle(TableStyle(style))
            return t

        def rs(amount):  # rupee string — avoid Unicode Rs symbol
            return f"Rs. {amount:,.0f}"

        # ---- Title ----
        elements.append(Paragraph("FinanceAI Report", title_style))
        elements.append(Paragraph(
            f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}",
            sub_style
        ))

        # ---- Financial Summary ----
        elements.append(Paragraph("Financial Summary", section_style))
        summary_data = [
            ["Metric", "Value"],
            ["Monthly Income",         rs(income)],
            ["Total Expenses",         rs(summary.get('total_expense', 0))],
            ["Savings",                rs(summary.get('savings', 0))],
            ["Loss (Overspend)",       rs(summary.get('loss', 0))],
            ["Credit Card Expenses",   rs(current_session.get('credit_card_expenses', 0))],
            ["Savings Rate",           f"{summary.get('savings_rate', 0)}%"],
            ["Financial Score",        f"{summary.get('score', 0)} / 100"],
        ]
        elements.append(make_table(summary_data, [3*inch, 3*inch]))

        # ---- Expense Breakdown ----
        active_expenses = {k: v for k, v in expenses.items() if v > 0}
        if active_expenses:
            elements.append(Spacer(1, 0.1*inch))
            elements.append(Paragraph("Expense Breakdown", section_style))
            total_exp = sum(active_expenses.values())
            exp_data = [["Category", "Amount", "% of Expenses"]]
            for cat, amt in sorted(active_expenses.items(), key=lambda x: x[1], reverse=True):
                pct = f"{amt/total_exp*100:.1f}%" if total_exp > 0 else "0%"
                exp_data.append([cat, rs(amt), pct])
            exp_data.append(["TOTAL", rs(total_exp), "100%"])
            elements.append(make_table(exp_data, [2.5*inch, 2*inch, 1.5*inch]))

        # ---- DB Transactions (last 20) ----
        try:
            rows = get_user_transactions(DEMO_USER_ID, limit=20)
            if rows:
                elements.append(Spacer(1, 0.1*inch))
                elements.append(Paragraph("Recent Transactions (Last 20)", section_style))
                tx_data = [["Date", "Description", "Category", "Type", "Amount"]]
                for r in rows:
                    tx_data.append([
                        r[1], (r[2] or "")[:30], r[4], r[5].capitalize(), rs(r[3])
                    ])
                elements.append(make_table(tx_data, [1*inch, 2.2*inch, 1.2*inch, 0.9*inch, 1.1*inch]))
        except Exception:
            pass

        # ---- Build ----
        doc.build(elements)
        pdf_buffer.seek(0)

        filename = f"FinanceAI-Report-{datetime.now().strftime('%Y-%m-%d')}.pdf"
        return send_file(
            pdf_buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@main.route("/add-expense", methods=["GET"])
def add_expense_page():
    """Detailed expense addition page"""
    return render_template("input.html")


@main.route("/features", methods=["GET"])
def features_page():
    """Advanced features dashboard"""
    return render_template("features.html")


DEMO_USER_ID = 1
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# ============= TRANSACTION MANAGEMENT (DB-backed) =============

@main.route("/transactions", methods=["GET"])
def get_transactions():
    """Get all transactions from DB"""
    try:
        rows = get_user_transactions(DEMO_USER_ID, limit=100)
        transactions = [
            {"id": r[0], "date": r[1], "description": r[2], "amount": r[3],
             "category": r[4], "type": r[5], "receipt_path": r[7]}
            for r in rows
        ]
        return jsonify({"success": True, "transactions": transactions}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/transaction/add", methods=["POST"])
def add_transaction_route():
    """Add a new transaction to DB"""
    try:
        data = request.get_json()
        date = data.get("date") or datetime.now().strftime("%Y-%m-%d")
        description = data.get("description", "")
        amount = float(data.get("amount", 0))
        category = data.get("category", "Other")
        trans_type = data.get("type", "expense")

        if amount <= 0:
            return jsonify({"success": False, "message": "Invalid amount"}), 400

        tid = add_transaction(DEMO_USER_ID, date, description, amount, category, trans_type)
        return jsonify({"success": True, "id": tid, "message": "Transaction added"}), 201
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/transaction/<int:tid>", methods=["PUT"])
def edit_transaction(tid):
    """Edit a transaction in DB"""
    try:
        data = request.get_json()
        row = get_transaction_by_id(tid)
        if not row:
            return jsonify({"success": False, "message": "Transaction not found"}), 404
        update_transaction(
            tid,
            data.get("date", row[1]),
            data.get("description", row[2]),
            float(data.get("amount", row[3])),
            data.get("category", row[4]),
            data.get("type", row[5])
        )
        return jsonify({"success": True, "message": "Transaction updated"}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/transaction/<int:tid>", methods=["DELETE"])
def delete_transaction(tid):
    """Delete a transaction from DB"""
    try:
        row = get_transaction_by_id(tid)
        if not row:
            return jsonify({"success": False, "message": "Transaction not found"}), 404
        # Delete receipt file if exists
        if row[7]:
            full_path = os.path.join(current_app.root_path, 'static', row[7].lstrip('/static/'))
            if os.path.exists(full_path):
                os.remove(full_path)
        db_delete_transaction(tid)
        return jsonify({"success": True, "message": "Transaction deleted"}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/transaction/<int:tid>/receipt", methods=["POST"])
def upload_receipt(tid):
    """Upload receipt image with optional AI OCR"""
    try:
        row = get_transaction_by_id(tid)
        if not row:
            return jsonify({"success": False, "message": "Transaction not found"}), 404

        if 'receipt' not in request.files:
            return jsonify({"success": False, "message": "No file provided"}), 400

        file = request.files['receipt']
        if not file.filename or not allowed_file(file.filename):
            return jsonify({"success": False, "message": "Invalid file type"}), 400

        filename = secure_filename(f"receipt_{tid}_{int(datetime.now().timestamp())}.{file.filename.rsplit('.', 1)[1].lower()}")
        upload_folder = current_app.config['UPLOAD_FOLDER']
        filepath = os.path.join(upload_folder, filename)
        file.save(filepath)

        receipt_url = f"/static/receipts/{filename}"
        update_transaction_receipt(tid, receipt_url)

        # Optional AI OCR: extract amount/description from image
        ocr_result = None
        try:
            ext = filename.rsplit('.', 1)[1].lower()
            if ext in ('png', 'jpg', 'jpeg'):
                with open(filepath, 'rb') as f:
                    img_b64 = base64.b64encode(f.read()).decode('utf-8')
                from services.ai_service import get_groq_client
                groq = get_groq_client()
                resp = groq.chat.completions.create(
                    model="meta-llama/llama-4-scout-17b-16e-instruct",
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Extract from this receipt: total amount, merchant name, and date. Reply in JSON: {\"amount\": number, \"merchant\": string, \"date\": string}"},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}}
                        ]
                    }],
                    max_tokens=200
                )
                raw = resp.choices[0].message.content.strip()
                # Extract JSON from response
                import re
                match = re.search(r'\{.*\}', raw, re.DOTALL)
                if match:
                    ocr_result = json.loads(match.group())
        except Exception as ocr_err:
            print(f"OCR skipped: {ocr_err}")

        return jsonify({
            "success": True,
            "receipt_url": receipt_url,
            "ocr": ocr_result
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


def add_recurring_expense():
    """Add a recurring expense"""
    try:
        data = request.get_json()
        amount = data.get("amount", 0)
        category = data.get("category", "Other")
        frequency = data.get("frequency", "monthly")  # daily, weekly, monthly, yearly
        
        if not amount or amount <= 0:
            return jsonify({"success": False, "message": "Invalid amount"}), 400
        
        # In production, save to database with recurring flag
        return jsonify({
            "success": True,
            "message": f"Recurring {frequency} expense of ₹{amount} added",
            "data": {
                "amount": amount,
                "category": category,
                "frequency": frequency
            }
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# BUDGET MANAGEMENT
@main.route("/budget/create", methods=["POST"])
def create_budget():
    """Create a budget for a category"""
    try:
        data = request.get_json()
        category = data.get("category", "")
        limit_amount = data.get("limit_amount", 0)
        month = data.get("month", datetime.now().strftime("%Y-%m"))
        
        if not category or limit_amount <= 0:
            return jsonify({"success": False, "message": "Invalid input"}), 400
        
        # In production, save to database
        return jsonify({
            "success": True,
            "message": f"Budget of ₹{limit_amount} set for {category}",
            "data": {
                "category": category,
                "limit_amount": limit_amount,
                "month": month
            }
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/budget/summary", methods=["GET"])
def get_budget_summary():
    """Get budget summary for current month"""
    try:
        global current_session
        month = request.args.get("month", datetime.now().strftime("%Y-%m"))
        
        budgets = {
            "Food": {"limit": 5000, "spent": current_session.get("expenses", {}).get("Food", 0)},
            "Transport": {"limit": 3000, "spent": current_session.get("expenses", {}).get("Transport", 0)},
            "Entertainment": {"limit": 2000, "spent": current_session.get("expenses", {}).get("Entertainment", 0)},
            "Shopping": {"limit": 5000, "spent": current_session.get("expenses", {}).get("Shopping", 0)},
            "Utilities": {"limit": 2000, "spent": current_session.get("expenses", {}).get("Utilities", 0)}
        }
        
        # Calculate percentages and alerts
        for cat, budget in budgets.items():
            budget["percentage"] = (budget["spent"] / budget["limit"] * 100) if budget["limit"] > 0 else 0
            budget["remaining"] = budget["limit"] - budget["spent"]
            budget["alert"] = budget["percentage"] > 80  # Alert if 80% spent
        
        return jsonify({
            "success": True,
            "month": month,
            "budgets": budgets
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# BILL REMINDERS
@main.route("/bills/create", methods=["POST"])
def create_bill_reminder():
    """Create a bill reminder"""
    try:
        data = request.get_json()
        bill_name = data.get("bill_name", "")
        amount = data.get("amount", 0)
        due_date = data.get("due_date", "")
        category = data.get("category", "")
        recurring = data.get("recurring", True)
        
        if not bill_name or not amount or not due_date:
            return jsonify({"success": False, "message": "Missing required fields"}), 400
        
        # In production, save to database
        return jsonify({
            "success": True,
            "message": f"Bill reminder created for {bill_name}",
            "data": {
                "bill_name": bill_name,
                "amount": amount,
                "due_date": due_date,
                "category": category,
                "recurring": recurring
            }
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/bills/upcoming", methods=["GET"])
def get_upcoming_bills():
    """Get upcoming bills"""
    try:
        upcoming_bills = [
            {
                "id": 1,
                "bill_name": "Electricity Bill",
                "amount": 1500,
                "due_date": "2026-03-31",
                "category": "Utilities",
                "days_until_due": 7,
                "status": "pending"
            },
            {
                "id": 2,
                "bill_name": "Internet Bill",
                "amount": 800,
                "due_date": "2026-03-25",
                "category": "Utilities",
                "days_until_due": 1,
                "status": "pending"
            },
            {
                "id": 3,
                "bill_name": "Mobile Bill",
                "amount": 500,
                "due_date": "2026-04-05",
                "category": "Utilities",
                "days_until_due": 12,
                "status": "pending"
            }
        ]
        
        return jsonify({
            "success": True,
            "bills": upcoming_bills,
            "total_upcoming": sum(b["amount"] for b in upcoming_bills)
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/bills/<int:bill_id>/pay", methods=["POST"])
def mark_bill_paid(bill_id):
    """Mark a bill as paid"""
    try:
        # In production, update database
        return jsonify({
            "success": True,
            "message": "Bill marked as paid"
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# FINANCIAL GOALS
@main.route("/goals/create", methods=["POST"])
def create_financial_goal():
    """Create a financial goal"""
    try:
        data = request.get_json()
        goal_name = data.get("goal_name", "")
        target_amount = data.get("target_amount", 0)
        target_date = data.get("target_date", "")
        goal_type = data.get("goal_type", "general")
        
        if not goal_name or target_amount <= 0:
            return jsonify({"success": False, "message": "Invalid input"}), 400
        
        # In production, save to database
        return jsonify({
            "success": True,
            "message": f"Goal '{goal_name}' created",
            "data": {
                "goal_name": goal_name,
                "target_amount": target_amount,
                "target_date": target_date,
                "goal_type": goal_type
            }
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/goals/list", methods=["GET"])
def get_financial_goals():
    """Get all financial goals"""
    try:
        goals = [
            {
                "id": 1,
                "goal_name": "Emergency Fund",
                "target_amount": 50000,
                "current_amount": 25000,
                "target_date": "2026-12-31",
                "goal_type": "savings",
                "progress_percentage": 50,
                "status": "active"
            },
            {
                "id": 2,
                "goal_name": "Vacation",
                "target_amount": 100000,
                "current_amount": 35000,
                "target_date": "2026-06-30",
                "goal_type": "travel",
                "progress_percentage": 35,
                "status": "active"
            },
            {
                "id": 3,
                "goal_name": "New Laptop",
                "target_amount": 80000,
                "current_amount": 45000,
                "target_date": "2026-05-15",
                "goal_type": "purchase",
                "progress_percentage": 56.25,
                "status": "active"
            }
        ]
        
        return jsonify({
            "success": True,
            "goals": goals,
            "total_goals": len(goals),
            "total_target": sum(g["target_amount"] for g in goals),
            "total_saved": sum(g["current_amount"] for g in goals)
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# ANALYTICS & SPENDING TRENDS
@main.route("/analytics/monthly", methods=["GET"])
def get_monthly_analytics():
    """Get monthly analytics and spending trends"""
    try:
        global current_session
        month = request.args.get("month", datetime.now().strftime("%Y-%m"))
        
        # Generate last 6 months data for trends
        trends = []
        for i in range(6, 0, -1):
            from datetime import timedelta
            date = datetime.now() - timedelta(days=30*i)
            trends.append({
                "month": date.strftime("%B"),
                "expenses": 5000 + (i * 500),
                "income": 10000,
                "savings": 5000 - (i * 500)
            })
        
        analytics = {
            "current_month": month,
            "total_income": current_session.get("income", 0),
            "total_expenses": current_session["summary"].get("total_expense", 0),
            "total_savings": current_session["summary"].get("savings", 0),
            "savings_rate": current_session["summary"].get("savings_rate", 0),
            "financial_score": current_session["summary"].get("score", 0),
            "spending_trends": trends,
            "top_categories": [
                {"category": "Food", "amount": 3000, "percentage": 30},
                {"category": "Rent", "amount": 2500, "percentage": 25},
                {"category": "Transport", "amount": 1500, "percentage": 15},
                {"category": "Entertainment", "amount": 1000, "percentage": 10},
                {"category": "Others", "amount": 2000, "percentage": 20}
            ]
        }
        
        return jsonify({
            "success": True,
            "analytics": analytics
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/analytics/comparison", methods=["GET"])
def compare_months():
    """Compare current month with previous month"""
    try:
        comparison = {
            "current_month": {
                "name": "March 2026",
                "income": 10000,
                "expenses": 6218,
                "savings": 3782,
                "financial_score": 75
            },
            "previous_month": {
                "name": "February 2026",
                "income": 10000,
                "expenses": 5800,
                "savings": 4200,
                "financial_score": 80
            },
            "changes": {
                "expenses_change": 418,
                "expenses_change_percentage": 7.2,
                "savings_change": -418,
                "savings_change_percentage": -9.9,
                "score_change": -5
            }
        }
        
        return jsonify({
            "success": True,
            "comparison": comparison
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# ALERTS & NOTIFICATIONS
@main.route("/alerts/check", methods=["GET"])
def check_alerts():
    """Check for active alerts"""
    try:
        alerts = [
            {
                "id": 1,
                "type": "budget_exceeded",
                "severity": "high",
                "message": "Food category spending has exceeded budget by 20%",
                "category": "Food",
                "data": {"spent": 6000, "limit": 5000}
            },
            {
                "id": 2,
                "type": "bill_due_soon",
                "severity": "medium",
                "message": "Internet bill of ₹800 is due in 1 day",
                "category": "Utilities",
                "data": {"bill": "Internet Bill", "due_date": "2026-03-25"}
            },
            {
                "id": 3,
                "type": "goal_progress",
                "severity": "low",
                "message": "You've saved ₹15,000 towards your Emergency Fund goal!",
                "category": "Goals",
                "data": {"goal": "Emergency Fund", "progress": 30}
            }
        ]
        
        return jsonify({
            "success": True,
            "alerts": alerts,
            "high_priority": len([a for a in alerts if a["severity"] == "high"]),
            "total_alerts": len(alerts)
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/alerts/<int:alert_id>/dismiss", methods=["POST"])
def dismiss_alert(alert_id):
    """Dismiss an alert"""
    try:
        return jsonify({
            "success": True,
            "message": "Alert dismissed"
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# DASHBOARD WIDGETS
@main.route("/dashboard-widgets", methods=["GET"])
def get_dashboard_widgets():
    """Get data for dashboard widgets"""
    try:
        global current_session
        
        widgets = {
            "quick_stats": {
                "this_month_spending": current_session["summary"].get("total_expense", 0),
                "this_month_savings": current_session["summary"].get("savings", 0),
                "active_budgets": 5,
                "budget_alerts": 1
            },
            "upcoming_bills": 3,
            "active_goals": 3,
            "recent_alerts": 3,
            "spending_forecast": {
                "this_week": 1200,
                "this_month_projected": 6800,
                "vs_budget": "within budget"
            }
        }
        
        return jsonify({
            "success": True,
            "widgets": widgets
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# CREDIT CARDS
@main.route("/credit-cards", methods=["GET"])
def get_credit_cards():
    try:
        rows = get_user_credit_cards(DEMO_USER_ID)
        cards = [{
            "id": r[0], "card_name": r[1], "bank_name": r[2], "last4": r[3],
            "credit_limit": r[4], "used_amount": r[5], "available": r[4] - r[5],
            "due_date": r[6], "min_payment": r[7], "interest_rate": r[8],
            "status": r[9], "utilization": round((r[5] / r[4] * 100) if r[4] > 0 else 0, 1)
        } for r in rows]
        total_limit = sum(c["credit_limit"] for c in cards)
        total_used = sum(c["used_amount"] for c in cards)
        return jsonify({"success": True, "cards": cards,
                        "total_limit": total_limit, "total_used": total_used,
                        "total_available": total_limit - total_used}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/credit-cards/add", methods=["POST"])
def add_credit_card_route():
    try:
        d = request.get_json()
        if not d.get("card_name") or not d.get("credit_limit"):
            return jsonify({"success": False, "message": "Card name and limit required"}), 400
        cid = add_credit_card(
            DEMO_USER_ID, d["card_name"], d.get("bank_name", ""),
            d.get("last4", ""), float(d["credit_limit"]),
            d.get("due_date", ""), float(d.get("min_payment", 0)),
            float(d.get("interest_rate", 0))
        )
        return jsonify({"success": True, "id": cid, "message": "Card added"}), 201
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/credit-cards/<int:cid>", methods=["PUT"])
def edit_credit_card(cid):
    try:
        d = request.get_json()
        row = get_credit_card_by_id(cid)
        if not row:
            return jsonify({"success": False, "message": "Card not found"}), 404
        update_credit_card(
            cid, d.get("card_name", row[1]), d.get("bank_name", row[2]),
            d.get("last4", row[3]), float(d.get("credit_limit", row[4])),
            d.get("due_date", row[6]), float(d.get("min_payment", row[7])),
            float(d.get("interest_rate", row[8]))
        )
        return jsonify({"success": True, "message": "Card updated"}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/credit-cards/<int:cid>", methods=["DELETE"])
def remove_credit_card(cid):
    try:
        if not get_credit_card_by_id(cid):
            return jsonify({"success": False, "message": "Card not found"}), 404
        delete_credit_card(cid)
        return jsonify({"success": True, "message": "Card deleted"}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/credit-cards/<int:cid>/charge", methods=["POST"])
def charge_credit_card(cid):
    """Log a charge on a credit card and save as transaction"""
    try:
        row = get_credit_card_by_id(cid)
        if not row:
            return jsonify({"success": False, "message": "Card not found"}), 404
        d = request.get_json()
        amount = float(d.get("amount", 0))
        if amount <= 0:
            return jsonify({"success": False, "message": "Invalid amount"}), 400
        available = row[4] - row[5]
        if amount > available:
            return jsonify({"success": False, "message": f"Exceeds available limit ₹{available:.2f}"}), 400
        update_card_used_amount(cid, amount)
        tid = add_transaction(
            DEMO_USER_ID,
            d.get("date") or datetime.now().strftime("%Y-%m-%d"),
            d.get("description", f"{row[1]} charge"),
            amount, d.get("category", "Other"), "expense"
        )
        return jsonify({"success": True, "transaction_id": tid, "message": "Charge recorded"}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/credit-cards/<int:cid>/payment", methods=["POST"])
def pay_credit_card(cid):
    """Record a payment (reduces used_amount)"""
    try:
        row = get_credit_card_by_id(cid)
        if not row:
            return jsonify({"success": False, "message": "Card not found"}), 404
        d = request.get_json()
        amount = float(d.get("amount", 0))
        if amount <= 0:
            return jsonify({"success": False, "message": "Invalid amount"}), 400
        update_card_used_amount(cid, -amount)
        return jsonify({"success": True, "message": f"Payment of ₹{amount:.2f} recorded"}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/langgraph", methods=["GET"])
def langgraph_page():
    """Dedicated LangGraph Agent page"""
    return render_template("langgraph.html")


@main.route("/fraud-detection", methods=["GET"])
def fraud_detection_page():
    """Dedicated Fraud Detection page"""
    return render_template("fraud_detection.html")


@main.route("/ai/fraud-detect", methods=["POST"])
def fraud_detect():
    """Run fraud/unusual spending detection on all transactions."""
    try:
        from services.fraud_detection import detect_anomalies
        result = detect_anomalies(DEMO_USER_ID)
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "message": str(e)}), 500




@main.route("/accounts", methods=["GET"])
def accounts_page():
    """Multi-Account Support page"""
    return render_template("accounts.html")


# ============= MULTI-ACCOUNT API =============

@main.route("/api/accounts", methods=["GET"])
def api_get_accounts():
    try:
        from services.account_service import get_accounts_summary
        return jsonify({"success": True, "data": get_accounts_summary(DEMO_USER_ID)}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/api/accounts/add", methods=["POST"])
def api_add_account():
    try:
        from services.account_service import add_account
        d = request.get_json() or {}
        name = (d.get("name") or "").strip()
        account_type = d.get("account_type", "Bank")
        balance = float(d.get("balance", 0))
        if not name:
            return jsonify({"success": False, "message": "Account name required."}), 400
        aid = add_account(DEMO_USER_ID, name, account_type, balance,
                          d.get("institution", ""), d.get("account_number", ""))
        return jsonify({"success": True, "id": aid, "message": f"'{name}' account added."}), 201
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/api/accounts/<int:aid>", methods=["PUT"])
def api_update_account(aid):
    try:
        from services.account_service import update_account
        d = request.get_json() or {}
        ok = update_account(DEMO_USER_ID, aid, d.get("name", ""),
                            d.get("institution", ""), d.get("account_number", ""))
        if not ok:
            return jsonify({"success": False, "message": "Account not found."}), 404
        return jsonify({"success": True, "message": "Account updated."}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/api/accounts/<int:aid>", methods=["DELETE"])
def api_delete_account(aid):
    try:
        from services.account_service import delete_account
        ok = delete_account(DEMO_USER_ID, aid)
        if not ok:
            return jsonify({"success": False, "message": "Account not found."}), 404
        return jsonify({"success": True, "message": "Account deleted."}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/api/accounts/<int:aid>/transactions", methods=["GET"])
def api_account_transactions(aid):
    try:
        from services.account_service import get_account_transactions
        txs = get_account_transactions(DEMO_USER_ID, aid)
        return jsonify({"success": True, "transactions": txs}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/api/accounts/<int:aid>/transaction", methods=["POST"])
def api_add_account_transaction(aid):
    try:
        from services.account_service import add_account_transaction
        d = request.get_json() or {}
        amount = float(d.get("amount", 0))
        trans_type = d.get("type", "expense")
        if amount <= 0:
            return jsonify({"success": False, "message": "Invalid amount."}), 400
        if trans_type not in ("income", "expense"):
            return jsonify({"success": False, "message": "Type must be income or expense."}), 400
        tid = add_account_transaction(
            DEMO_USER_ID, aid,
            d.get("date") or datetime.now().strftime("%Y-%m-%d"),
            d.get("description", ""), amount, trans_type,
            d.get("category", "Other")
        )
        return jsonify({"success": True, "id": tid, "message": "Transaction added."}), 201
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/api/accounts/transfer", methods=["POST"])
def api_transfer():
    try:
        from services.account_service import transfer_between_accounts
        d = request.get_json() or {}
        from_id = int(d.get("from_id", 0))
        to_id = int(d.get("to_id", 0))
        amount = float(d.get("amount", 0))
        if not from_id or not to_id or amount <= 0:
            return jsonify({"success": False, "message": "from_id, to_id and amount required."}), 400
        transfer_between_accounts(DEMO_USER_ID, from_id, to_id, amount,
                                  d.get("description", "Transfer"),
                                  d.get("date") or datetime.now().strftime("%Y-%m-%d"))
        return jsonify({"success": True, "message": f"Rs.{amount:.2f} transferred."}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500

# ============= SUBSCRIPTION TRACKER =============

@main.route("/subscriptions", methods=["GET"])
def get_subscriptions_route():
    """Get all subscriptions for the user."""
    try:
        from services.subscription_tracker import get_subscriptions
        subs = get_subscriptions(DEMO_USER_ID)
        total = round(sum(
            s["amount"] if s["frequency"] == "monthly"
            else s["amount"] / 12 if s["frequency"] == "yearly"
            else s["amount"] * 4 if s["frequency"] == "weekly"
            else s["amount"]
            for s in subs if s["status"] == "active"
        ), 2)
        return jsonify({"success": True, "subscriptions": subs, "total_monthly": total}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/subscriptions/detect", methods=["POST"])
def detect_subscriptions():
    """Auto-detect recurring payments and save them as subscriptions."""
    try:
        from services.subscription_tracker import detect_recurring_payments, save_subscription
        detected = detect_recurring_payments(DEMO_USER_ID)
        saved = 0
        for s in detected:
            result = save_subscription(
                DEMO_USER_ID, s["name"], s["amount"], s["frequency"],
                "Subscription", s["last_charged"], auto_detected=1
            )
            if result:
                saved += 1
        return jsonify({
            "success": True,
            "detected": detected,
            "total_detected": len(detected),
            "new_saved": saved,
            "message": f"Detected {len(detected)} recurring payment(s), {saved} new saved."
        }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/subscriptions/add", methods=["POST"])
def add_subscription():
    """Manually add a subscription."""
    try:
        from services.subscription_tracker import save_subscription
        data = request.get_json() or {}
        name = (data.get("name") or "").strip()
        amount = float(data.get("amount", 0))
        frequency = data.get("frequency", "monthly")
        category = data.get("category", "Subscription")
        if not name or amount <= 0:
            return jsonify({"success": False, "message": "Name and valid amount required."}), 400
        sid = save_subscription(DEMO_USER_ID, name, amount, frequency, category)
        if sid is None:
            return jsonify({"success": False, "message": "Subscription already exists."}), 409
        return jsonify({"success": True, "id": sid, "message": f"'{name}' added."}), 201
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/subscriptions/<int:sid>/cancel", methods=["POST"])
def cancel_subscription_route(sid):
    """Mark a subscription as cancelled."""
    try:
        from services.subscription_tracker import cancel_subscription
        ok = cancel_subscription(DEMO_USER_ID, sid)
        if not ok:
            return jsonify({"success": False, "message": "Subscription not found."}), 404
        return jsonify({"success": True, "message": "Subscription cancelled."}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/subscriptions/<int:sid>", methods=["DELETE"])
def delete_subscription_route(sid):
    """Delete a subscription record."""
    try:
        from services.subscription_tracker import delete_subscription
        ok = delete_subscription(DEMO_USER_ID, sid)
        if not ok:
            return jsonify({"success": False, "message": "Subscription not found."}), 404
        return jsonify({"success": True, "message": "Subscription deleted."}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/subscriptions/suggestions", methods=["GET"])
def subscription_suggestions():
    """Get AI-powered cancellation suggestions."""
    try:
        from services.subscription_tracker import get_cancellation_suggestions
        result = get_cancellation_suggestions(DEMO_USER_ID)
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500



@main.route("/afford", methods=["GET"])
def afford_page():
    return render_template("afford.html")


@main.route("/api/afford", methods=["POST"])
def api_afford():
    try:
        from services.afford_service import can_afford
        d = request.get_json() or {}
        item_name = (d.get("item_name") or "").strip()
        item_cost = float(d.get("item_cost", 0))
        purchase_type = d.get("purchase_type", "one-time")
        if not item_name or item_cost <= 0:
            return jsonify({"success": False, "message": "Item name and cost required."}), 400
        if purchase_type not in ("one-time", "monthly"):
            return jsonify({"success": False, "message": "purchase_type must be one-time or monthly."}), 400
        result = can_afford(
            DEMO_USER_ID, item_name, item_cost, purchase_type,
            session_income=current_session.get("income", 0),
            session_expenses=current_session.get("summary", {}).get("total_expense", 0),
            session_savings=current_session.get("summary", {}).get("savings", 0),
        )
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/spending-behavior", methods=["GET"])
def spending_behavior_page():
    return render_template("spending_behavior.html")


@main.route("/api/spending-behavior", methods=["GET"])
def api_spending_behavior():
    try:
        from services.spending_behavior import analyze_behavior
        result = analyze_behavior(DEMO_USER_ID)
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# ============= LANGGRAPH AGENT =============

@main.route("/ai/langgraph", methods=["POST"])
def langgraph_query():
    """Run the Financial Chain-of-Thought LangGraph ReAct agent."""
    try:
        from services.langgraph_agent import run_langgraph_agent
        data = request.get_json() or {}
        question = (data.get("question") or "").strip()
        if not question:
            return jsonify({"success": False, "message": "Question is required."}), 400
        result = run_langgraph_agent(question)
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "message": str(e)}), 500


# ============= AI BUDGET PLANNER =============

@main.route("/ai/budget-planner/generate", methods=["POST"])
def generate_budget_plan():
    """Auto-generate a monthly budget based on income + spending history + adaptive learning."""
    try:
        from services.budget_planner import generate_monthly_budget
        data = request.get_json() or {}
        income = float(data.get("income") or current_session.get("income", 0))
        if income <= 0:
            return jsonify({"success": False, "message": "Provide a valid income."}), 400
        result = generate_monthly_budget(DEMO_USER_ID, income)
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/ai/budget-planner/feedback", methods=["POST"])
def budget_feedback():
    """Accept user feedback on a suggested budget line to drive adaptive learning."""
    try:
        from services.budget_planner import save_budget_feedback
        data = request.get_json() or {}
        month = data.get("month", datetime.now().strftime("%Y-%m"))
        category = data.get("category", "")
        suggested = float(data.get("suggested", 0))
        accepted = bool(data.get("accepted", True))
        user_override = data.get("user_override")  # None if not overridden
        if user_override is not None:
            user_override = float(user_override)
        if not category or suggested <= 0:
            return jsonify({"success": False, "message": "Invalid input."}), 400
        save_budget_feedback(DEMO_USER_ID, month, category, suggested, accepted, user_override)
        return jsonify({"success": True, "message": "Feedback saved. Budget will adapt next time."}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/ai/budget-planner/stats", methods=["GET"])
def budget_learning_stats():
    """Return adaptive learning stats per category."""
    try:
        from services.budget_planner import get_budget_learning_stats
        stats = get_budget_learning_stats(DEMO_USER_ID)
        return jsonify({"success": True, "stats": stats}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# ============= SMART AI INSIGHTS =============

@main.route("/ai/insights", methods=["GET"])
def ai_insights():
    """Run all smart AI analyses"""
    try:
        from services.smart_ai import get_full_ai_insights
        global current_session
        income = current_session.get("income", 0)
        result = get_full_ai_insights(income)
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/ai/predict", methods=["GET"])
def ai_predict():
    try:
        from services.smart_ai import predict_salary_exceed
        global current_session
        result = predict_salary_exceed(current_session.get("income", 0))
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/ai/budget-suggestions", methods=["GET"])
def ai_budget_suggestions():
    try:
        from services.smart_ai import suggest_budget_improvements
        global current_session
        result = suggest_budget_improvements(current_session.get("income", 0))
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/ai/anomalies", methods=["GET"])
def ai_anomalies():
    try:
        from services.smart_ai import detect_unusual_spending
        result = detect_unusual_spending()
        return jsonify({"success": True, "data": result}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# ============= ALERTS & NOTIFICATIONS =============

@main.route("/alerts/run", methods=["POST"])
def run_alerts():
    """Trigger all alert checks — sends email + push if thresholds breached"""
    try:
        from services.notification_service import check_and_send_alerts
        global current_session
        income = current_session.get("income", 0)
        expenses = current_session.get("expenses", {})
        alerts = check_and_send_alerts(income, expenses, current_session.get("summary", {}))
        return jsonify({"success": True, "alerts": alerts, "count": len(alerts)}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/alerts/smart", methods=["GET"])
def smart_alerts():
    """Get smart alerts without sending notifications"""
    try:
        from services.notification_service import check_and_send_alerts
        global current_session
        income = current_session.get("income", 0)
        expenses = current_session.get("expenses", {})
        alerts = check_and_send_alerts(income, expenses, current_session.get("summary", {}))
        return jsonify({"success": True, "alerts": alerts}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/alerts/dismiss", methods=["POST"])
def dismiss_smart_alert():
    try:
        from services.notification_service import dismiss_alert
        data = request.get_json()
        dismiss_alert(data.get("alert_id", ""))
        return jsonify({"success": True}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/alerts/send-email", methods=["POST"])
def send_alert_email():
    """Send alert email directly - accepts smtp_pass in body"""
    try:
        import services.notification_service as ns
        data = request.get_json() or {}
        smtp_pass = data.get("smtp_pass", "").strip() or ns.SMTP_PASS
        email_type = data.get("type", "alert")

        if not smtp_pass:
            return jsonify({"success": False, "message": "Gmail App Password required."}), 400

        ns.SMTP_USER = "panditraushan84@gmail.com"
        ns.SMTP_PASS = smtp_pass

        global current_session
        income = current_session.get("income", 0)
        expenses = current_session.get("expenses", {})
        savings = current_session.get("summary", {}).get("savings", 0)
        total_expense = sum(expenses.values()) if expenses else 0

        if email_type == "weekly":
            from database.models import get_user_transactions
            txs = get_user_transactions(DEMO_USER_ID, limit=100)
            sent = ns.send_weekly_summary(income, expenses, len(txs), savings)
            if sent:
                return jsonify({"success": True, "message": f"\u2705 Weekly Summary sent to panditraushan84@gmail.com"}), 200
            else:
                return jsonify({"success": False, "message": "\u274c Send failed. Verify App Password."}), 500
        else:
            overshoot = max(0, total_expense - income)
            savings_rate = round((savings / income * 100) if income > 0 else 0, 1)
            result = ns._send_overspend_email(income, total_expense, savings, savings_rate, overshoot, expenses)

            if result["reason"] == "limit_reached" if "reason" in result else False:
                return jsonify({
                    "success": False,
                    "limit_reached": True,
                    "message": "\U0001f6ab No more alert emails. Maximum 3 sent (1 initial + 2 reminders)."
                }), 200

            if result["sent"]:
                remaining = result["remaining"]
                rem_msg = f"{remaining} reminder(s) left" if remaining > 0 else "Final reminder sent. No more alerts."
                return jsonify({
                    "success": True,
                    "count": result["count"],
                    "remaining": remaining,
                    "message": f"\u2705 Alert #{result['count']} sent to panditraushan84@gmail.com \u2014 {rem_msg}"
                }), 200
            else:
                return jsonify({"success": False, "message": "\u274c Send failed. Verify App Password (16 chars, no spaces)."}), 500
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/alerts/weekly-summary", methods=["POST"])
def send_weekly_summary():
    """Manually trigger weekly summary email"""
    try:
        from services.notification_service import send_weekly_summary as _send_weekly
        from database.models import get_user_transactions
        global current_session
        income = current_session.get("income", 0)
        expenses = current_session.get("expenses", {})
        savings = current_session.get("summary", {}).get("savings", 0)
        txs = get_user_transactions(DEMO_USER_ID, limit=100)
        sent = _send_weekly(income, expenses, len(txs), savings)
        msg = "Weekly summary sent to panditraushan84@gmail.com" if sent else "Set SMTP_PASS env var or use the Send Email panel in AI Insights tab."
        return jsonify({"success": True, "sent": sent, "message": msg}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/push/subscribe", methods=["POST"])
def push_subscribe():
    """Register browser push subscription"""
    try:
        from services.notification_service import add_push_subscription
        sub = request.get_json()
        add_push_subscription(sub)
        return jsonify({"success": True, "message": "Push subscription registered"}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@main.route("/push/vapid-public-key", methods=["GET"])
def get_vapid_public_key():
    key = os.getenv("VAPID_PUBLIC_KEY", "")
    return jsonify({"public_key": key}), 200


# CHAT WITH AI
@main.route("/chat", methods=["GET"])
def chat_page():
    """Chat with AI financial advisor"""
    return render_template("chat.html")


@main.route("/chat/clear", methods=["POST"])
def chat_clear():
    from services.ai_service import conversation_history
    conversation_history.clear()
    return jsonify({"success": True}), 200


@main.route("/chat/message", methods=["POST"])
def chat_message():
    """Handle chat messages"""
    try:
        from services.ai_service import chat_with_ai
        data = request.get_json()
        user_message = data.get("message", "")
        language = data.get("language", "English")
        
        if not user_message:
            return jsonify({"success": False, "error": "No message provided"}), 400
        
        # Get context from session
        global current_session
        context_info = f"\n\nUser's financial context: Income: ₹{current_session.get('income', 0)}, Total Expenses: ₹{current_session.get('summary', {}).get('total_expense', 0)}, Savings: ₹{current_session.get('summary', {}).get('savings', 0)}"
        full_message = user_message + context_info
        
        response = chat_with_ai(full_message, language)
        return jsonify({"success": True, "response": response}), 200
    except Exception as e:
        print(f"Chat error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

