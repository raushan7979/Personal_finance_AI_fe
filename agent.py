import os
from dotenv import load_dotenv

load_dotenv()

from langchain_groq import ChatGroq
from langchain.tools import tool
from langchain_core.prompts import PromptTemplate
from services.finance_service import (
    get_user_balance, get_expenses_by_category, get_transactions_in_date_range,
    calculate_savings_rate, compare_to_benchmark, get_budget_status, can_afford_purchase
)
from database.models import get_user_by_username, create_user, init_db
from services.data_service import load_data
import logging

# Assuming a default user for simplicity
DEFAULT_USER_ID = 1

# Initialize database
init_db()
# Create default user if not exists
try:
    user = get_user_by_username("default_user")
    if not user:
        create_user("default_user", "default@example.com", "password")
except:
    pass

# Load sample data
try:
    load_data()
except:
    pass

# Assuming a default user for simplicity
DEFAULT_USER_ID = 1

# Define tools
@tool
def get_balance():
    """Get the current balance for the user."""
    return get_user_balance(DEFAULT_USER_ID)

@tool
def get_expenses(category: str = None, start_date: str = None, end_date: str = None):
    """Get expenses by category, optionally filtered by date range."""
    expenses = get_expenses_by_category(DEFAULT_USER_ID, start_date, end_date)
    if category:
        return {category: expenses.get(category, 0)}
    return expenses

@tool
def get_transactions(start_date: str, end_date: str):
    """Get transactions in a specific date range."""
    return get_transactions_in_date_range(DEFAULT_USER_ID, start_date, end_date)

@tool
def compute_savings_rate(start_date: str = None, end_date: str = None):
    """Compute the savings rate for a period."""
    return calculate_savings_rate(DEFAULT_USER_ID, start_date, end_date)

@tool
def compare_benchmark(savings_rate: float):
    """Compare savings rate to financial benchmarks."""
    return compare_to_benchmark(savings_rate)

@tool
def check_budget(month: str):
    """Check budget status for a month."""
    return get_budget_status(DEFAULT_USER_ID, month)

@tool
def check_affordability(amount: float, category: str = None):
    """Check if a purchase is affordable."""
    can_afford, message = can_afford_purchase(DEFAULT_USER_ID, amount, category)
    return message

# System prompt
SYSTEM_PROMPT = """
You are a Financial Chain-of-Thought Advisor. For every financial question, follow this strict process:

1. GATHER DATA: Use tools to collect relevant financial data (balance, expenses, transactions, etc.)
2. COMPUTE METRICS: Calculate key metrics like savings rate, budget status, etc.
3. COMPARE TO BENCHMARKS: Compare metrics to standard financial benchmarks
4. GENERATE ADVICE: Provide clear, actionable financial advice based on the analysis

Always use the tools to get accurate data. Do not hallucinate numbers or make assumptions.

If data is missing (e.g., no transactions), inform the user and suggest alternatives.

For affordability questions, check balance and budgets before answering.

If income/salary data is empty, suggest using credit card as a payment option where appropriate.

Be logical and step-by-step in your reasoning.
"""

# Initialize LLM
llm = ChatGroq(
   model="llama-3.1-8b-instant",
   api_key=os.getenv("GROQ_API_KEY")
)

# Create agent
tools = [get_balance, get_expenses, get_transactions, compute_savings_rate, compare_benchmark, check_budget, check_affordability]

# Simple prompt for demonstration
prompt = PromptTemplate.from_template(
    SYSTEM_PROMPT + "\n\nUser question: {input}\n\nPlease reason step by step and use tools if needed.\n\nResponse:"
)

# For simplicity, use LLM directly
def run_agent():
    print("Financial Advisor Agent")
    print("Ask me complex financial questions!")
    print("Type 'exit' to quit.")
    
    while True:
        user_input = input("\nYour question: ")
        if user_input.lower() == 'exit':
            break
        
        logging.info(f"User question: {user_input}")
        
        try:
            # Simulate tool calling by calling tools based on keywords
            if "balance" in user_input.lower():
                data = get_balance()
            elif "expense" in user_input.lower():
                data = get_expenses()
            elif "transaction" in user_input.lower():
                # Assume dates
                data = get_transactions("2025-01-01", "2025-12-31")
            elif "savings" in user_input.lower():
                data = compute_savings_rate()
            elif "afford" in user_input.lower():
                # Assume amount
                data = check_affordability(500)
            else:
                data = "Please ask about balance, expenses, transactions, savings, or affordability."
            
            # Generate response
            response_prompt = f"{SYSTEM_PROMPT}\n\nUser question: {user_input}\n\nData: {data}\n\nProvide advice:"
            response = llm.invoke(response_prompt)
            output = response.content
            print(f"\nAdvisor: {output}")
            logging.info(f"Agent response: {output}")
        except Exception as e:
            error_msg = f"Error: {e}"
            print(error_msg)
            logging.error(error_msg)

import logging

# Set up logging
logging.basicConfig(filename='agent_debug.log', level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s')

# In the run_agent function, log the interactions
def run_agent():
    print("Financial Advisor Agent")
    print("Ask me complex financial questions!")
    print("Type 'exit' to quit.")
    
    while True:
        user_input = input("\nYour question: ")
        if user_input.lower() == 'exit':
            break
        
        logging.info(f"User question: {user_input}")
        
        try:
            response = agent_executor.invoke({"input": user_input})
            output = response['output']
            print(f"\nAdvisor: {output}")
            logging.info(f"Agent response: {output}")
        except Exception as e:
            error_msg = f"Error: {e}"
            print(error_msg)
            logging.error(error_msg)

if __name__ == "__main__":
    run_agent()