"""
LangGraph Financial Chain-of-Thought ReAct Agent
Pipeline: Gather Data -> Compute Metrics -> Compare Benchmarks -> Generate Advice
Includes full error handling, structured output, and debug logging.
"""
import json
import logging
import traceback
from datetime import datetime, timedelta
from langchain.agents.factory import create_agent
from langchain_groq import ChatGroq
from langchain.tools import tool
from database.models import get_connection
from services.finance_service import (
    get_user_balance, get_expenses_by_category,
    calculate_savings_rate, get_budget_status
)

# ── Logging setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    filename="agent_debug.log",
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("langgraph_agent")

DEMO_USER_ID = 1
GROQ_API_KEY = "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"

# ── Strict Financial Chain-of-Thought System Prompt ───────────────────────────
FCOT_SYSTEM_PROMPT = """You are a Financial Chain-of-Thought (FCoT) Advisor AI powered by LangGraph.

MANDATORY REASONING PIPELINE — follow every step in order for EVERY query:

STEP 1 - GATHER DATA
  Call tools to collect all relevant financial data before reasoning.
  Always call: tool_get_income_expenses, tool_category_breakdown, tool_balance_summary.
  For savings questions also call: tool_savings_rate.
  For budget questions also call: tool_budget_vs_actual.
  For trend questions also call: tool_spending_trends.
  For affordability questions also call: tool_check_affordability.
  Never skip data gathering. Never assume or fabricate numbers.

STEP 2 - COMPUTE METRICS
  From gathered data compute:
  - Net savings = income - expenses
  - Savings rate (%) = (savings / income) * 100
  - Expense ratio (%) = (expenses / income) * 100
  - Top 3 spending categories
  - Month-over-month change if trend data available

STEP 3 - COMPARE TO BENCHMARKS
  Compare metrics against these standard benchmarks:
  - Savings rate: Excellent >= 30%, Good >= 20%, Average >= 10%, Poor < 10%
  - Rent/EMI: should not exceed 30% of income
  - Food: should not exceed 15% of income
  - Transport: should not exceed 10% of income
  - Entertainment: should not exceed 5% of income
  State clearly whether each metric is above, at, or below benchmark.

STEP 4 - GENERATE ADVICE
  Provide:
  - 1-sentence overall financial health verdict
  - Up to 3 specific, actionable recommendations tied to the actual data
  - One priority action for this month
  Use actual numbers from the data. Be concise.

RULES:
- Never fabricate numbers. If a tool returns no data, say so explicitly.
- Always label your steps clearly in the response.
- For affordability questions: check balance AND budget remaining before answering.
- If no transactions exist for a period, state that clearly and advise the user to add data.
"""

# ── Tools ──────────────────────────────────────────────────────────────────────

@tool
def tool_get_income_expenses() -> str:
    """Get total income and total expenses for the current month from the database."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        month = datetime.now().strftime("%Y-%m")
        cur.execute(
            "SELECT type, COALESCE(SUM(amount),0) FROM transactions "
            "WHERE user_id=? AND date LIKE ? GROUP BY type",
            (DEMO_USER_ID, f"{month}%")
        )
        rows = dict(cur.fetchall())
        conn.close()
        income = round(rows.get("income", 0), 2)
        expenses = round(rows.get("expense", 0), 2)
        savings = round(income - expenses, 2)
        result = {
            "month": month,
            "income": income,
            "expenses": expenses,
            "savings": savings,
            "has_data": income > 0 or expenses > 0,
            "note": "No transactions found for current month." if not (income or expenses) else ""
        }
        logger.info("tool_get_income_expenses -> %s", result)
        return json.dumps(result)
    except Exception as e:
        logger.error("tool_get_income_expenses error: %s", traceback.format_exc())
        return json.dumps({"error": str(e), "note": "Failed to fetch income/expense data."})


@tool
def tool_category_breakdown() -> str:
    """Get expense breakdown by category for the current month."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        month = datetime.now().strftime("%Y-%m")
        cur.execute(
            "SELECT category, SUM(amount) as total FROM transactions "
            "WHERE user_id=? AND type='expense' AND date LIKE ? "
            "GROUP BY category ORDER BY total DESC",
            (DEMO_USER_ID, f"{month}%")
        )
        rows = cur.fetchall()
        conn.close()
        if not rows:
            result = {"category_breakdown": {}, "top_3": [], "total_expense": 0,
                      "note": "No expense transactions found for current month."}
        else:
            breakdown = {r[0]: round(r[1], 2) for r in rows}
            top3 = [{"category": c, "amount": a} for c, a in list(breakdown.items())[:3]]
            result = {"category_breakdown": breakdown, "top_3": top3,
                      "total_expense": round(sum(breakdown.values()), 2)}
        logger.info("tool_category_breakdown -> %s", result)
        return json.dumps(result)
    except Exception as e:
        logger.error("tool_category_breakdown error: %s", traceback.format_exc())
        return json.dumps({"error": str(e), "note": "Failed to fetch category breakdown."})


@tool
def tool_balance_summary() -> str:
    """Get the user's all-time running balance (total income minus total expenses)."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT type, COALESCE(SUM(amount),0) FROM transactions "
            "WHERE user_id=? GROUP BY type",
            (DEMO_USER_ID,)
        )
        rows = dict(cur.fetchall())
        conn.close()
        income = round(rows.get("income", 0), 2)
        expenses = round(rows.get("expense", 0), 2)
        balance = round(income - expenses, 2)
        result = {
            "total_income_alltime": income,
            "total_expenses_alltime": expenses,
            "current_balance": balance,
            "note": "No transaction history found." if not (income or expenses) else ""
        }
        logger.info("tool_balance_summary -> %s", result)
        return json.dumps(result)
    except Exception as e:
        logger.error("tool_balance_summary error: %s", traceback.format_exc())
        return json.dumps({"error": str(e), "note": "Failed to fetch balance."})


@tool
def tool_savings_rate() -> str:
    """Compute savings rate for the current month and classify against benchmarks."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        month = datetime.now().strftime("%Y-%m")
        cur.execute(
            "SELECT type, COALESCE(SUM(amount),0) FROM transactions "
            "WHERE user_id=? AND date LIKE ? GROUP BY type",
            (DEMO_USER_ID, f"{month}%")
        )
        rows = dict(cur.fetchall())
        conn.close()
        income = rows.get("income", 0)
        expenses = rows.get("expense", 0)
        if income <= 0:
            result = {"error": "no_income", "savings_rate_pct": 0, "grade": "N/A",
                      "note": "No income recorded this month. Add income transactions to compute savings rate."}
        else:
            rate = round(((income - expenses) / income) * 100, 2)
            grade = "Excellent" if rate >= 30 else "Good" if rate >= 20 else "Average" if rate >= 10 else "Poor"
            result = {
                "savings_rate_pct": rate, "grade": grade,
                "income": round(income, 2), "expenses": round(expenses, 2),
                "savings": round(income - expenses, 2),
                "benchmarks": {"excellent": 30, "good": 20, "average": 10}
            }
        logger.info("tool_savings_rate -> %s", result)
        return json.dumps(result)
    except Exception as e:
        logger.error("tool_savings_rate error: %s", traceback.format_exc())
        return json.dumps({"error": str(e), "note": "Failed to compute savings rate."})


@tool
def tool_budget_vs_actual() -> str:
    """Compare actual spending this month against set budget limits per category."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        month = datetime.now().strftime("%Y-%m")
        cur.execute(
            "SELECT category, limit_amount FROM budgets WHERE user_id=? AND month=?",
            (DEMO_USER_ID, month)
        )
        budgets = {r[0]: r[1] for r in cur.fetchall()}
        cur.execute(
            "SELECT category, SUM(amount) FROM transactions "
            "WHERE user_id=? AND type='expense' AND date LIKE ? GROUP BY category",
            (DEMO_USER_ID, f"{month}%")
        )
        actuals = {r[0]: round(r[1], 2) for r in cur.fetchall()}
        conn.close()
        if not budgets:
            result = {"note": "No budgets set for this month. Use the Budgets tab to set limits.",
                      "actual_spending": actuals}
        else:
            comparison = {}
            for cat, limit in budgets.items():
                spent = actuals.get(cat, 0)
                comparison[cat] = {
                    "limit": limit, "spent": spent,
                    "remaining": round(limit - spent, 2),
                    "over_budget": spent > limit,
                    "utilization_pct": round((spent / limit * 100) if limit > 0 else 0, 1)
                }
            result = {"budget_vs_actual": comparison, "unbudgeted_spending": {
                k: v for k, v in actuals.items() if k not in budgets
            }}
        logger.info("tool_budget_vs_actual -> %s", result)
        return json.dumps(result)
    except Exception as e:
        logger.error("tool_budget_vs_actual error: %s", traceback.format_exc())
        return json.dumps({"error": str(e), "note": "Failed to fetch budget vs actual."})


@tool
def tool_spending_trends() -> str:
    """Get month-over-month income, expenses, and savings for the last 3 months."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        trends = []
        for i in range(3, 0, -1):
            d = datetime.now() - timedelta(days=30 * i)
            m = d.strftime("%Y-%m")
            cur.execute(
                "SELECT type, COALESCE(SUM(amount),0) FROM transactions "
                "WHERE user_id=? AND date LIKE ? GROUP BY type",
                (DEMO_USER_ID, f"{m}%")
            )
            row = dict(cur.fetchall())
            inc = round(row.get("income", 0), 2)
            exp = round(row.get("expense", 0), 2)
            trends.append({"month": d.strftime("%B %Y"), "income": inc,
                           "expenses": exp, "savings": round(inc - exp, 2)})
        conn.close()
        mom_change = None
        if len(trends) >= 2 and trends[-2]["expenses"] > 0:
            mom_change = round(
                ((trends[-1]["expenses"] - trends[-2]["expenses"]) / trends[-2]["expenses"]) * 100, 1
            )
        result = {"trends": trends, "mom_expense_change_pct": mom_change,
                  "note": "Trends based on last 3 months of transaction data."}
        logger.info("tool_spending_trends -> %s", result)
        return json.dumps(result)
    except Exception as e:
        logger.error("tool_spending_trends error: %s", traceback.format_exc())
        return json.dumps({"error": str(e), "note": "Failed to fetch spending trends."})


@tool
def tool_check_affordability(amount: float, category: str = "") -> str:
    """Check if a purchase of the given amount is affordable given current balance and budget.
    Always use this tool when the user asks 'can I afford' questions."""
    try:
        if amount <= 0:
            return json.dumps({"error": "Amount must be greater than 0."})
        balance = get_user_balance(DEMO_USER_ID)
        result = {
            "purchase_amount": round(amount, 2),
            "current_balance": round(balance, 2),
            "balance_sufficient": balance >= amount,
            "balance_after_purchase": round(balance - amount, 2)
        }
        if category:
            month = datetime.now().strftime("%Y-%m")
            budget_status = get_budget_status(DEMO_USER_ID, month)
            if category in budget_status:
                remaining = budget_status[category]["remaining"]
                result["budget_category"] = category
                result["budget_remaining"] = round(remaining, 2)
                result["within_budget"] = remaining >= amount
            else:
                result["budget_note"] = f"No budget set for '{category}' this month."
        verdict = "affordable" if result["balance_sufficient"] else "not_affordable"
        if "within_budget" in result and not result["within_budget"]:
            verdict = "over_budget"
        result["verdict"] = verdict
        logger.info("tool_check_affordability(amount=%s, cat=%s) -> %s", amount, category, result)
        return json.dumps(result)
    except Exception as e:
        logger.error("tool_check_affordability error: %s", traceback.format_exc())
        return json.dumps({"error": str(e), "note": "Failed to check affordability."})


# ── Agent singleton ────────────────────────────────────────────────────────────
_agent = None

TOOLS = [
    tool_get_income_expenses,
    tool_category_breakdown,
    tool_balance_summary,
    tool_savings_rate,
    tool_budget_vs_actual,
    tool_spending_trends,
    tool_check_affordability,
]


def _get_agent():
    global _agent
    if _agent is None:
        llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            api_key=GROQ_API_KEY,
            temperature=0.1,
            max_tokens=1500,
        )
        _agent = create_agent(llm, TOOLS, system_prompt=FCOT_SYSTEM_PROMPT)
        logger.info("LangGraph agent initialised with %d tools", len(TOOLS))
    return _agent


# ── Public entry point ─────────────────────────────────────────────────────────
def run_langgraph_agent(question: str) -> dict:
    """
    Run the Financial Chain-of-Thought LangGraph agent.
    Returns structured result with answer, tool trace, and step count.
    """
    logger.info("=== NEW QUERY: %s ===", question)
    agent = _get_agent()

    try:
        result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    except Exception as e:
        logger.error("Agent invoke failed: %s", traceback.format_exc())
        return {"question": question, "answer": f"Agent error: {str(e)}",
                "tool_calls": [], "steps_executed": 0, "error": str(e)}

    messages = result.get("messages", [])
    final_answer = ""
    tool_trace = []

    for msg in messages:
        msg_type = type(msg).__name__
        content = getattr(msg, "content", "") or ""

        if msg_type == "AIMessage":
            tcs = getattr(msg, "tool_calls", []) or []
            for tc in tcs:
                tool_trace.append({
                    "tool": tc.get("name", ""),
                    "args": tc.get("args", {}),
                    "result": None
                })
            if content and not tcs:
                final_answer = content

        elif msg_type == "ToolMessage":
            if tool_trace:
                try:
                    tool_trace[-1]["result"] = json.loads(content)
                except Exception:
                    tool_trace[-1]["result"] = content

    # Last AIMessage with content is the final answer
    for msg in reversed(messages):
        if type(msg).__name__ == "AIMessage":
            c = getattr(msg, "content", "") or ""
            if c:
                final_answer = c
                break

    logger.info("Steps executed: %d | Answer[:200]: %s", len(tool_trace), final_answer[:200])

    return {
        "question": question,
        "answer": final_answer or "No answer generated.",
        "tool_calls": tool_trace,
        "steps_executed": len(tool_trace),
    }
