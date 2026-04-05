# Financial Advisor Agent

This is a terminal-based LangChain ReAct agent for financial advice.

## Setup

1. Install dependencies: `pip install -r requirements.txt`
2. Run the agent: `python agent.py`

## Features

- Follows Financial Chain-of-Thought: Gather data → Compute metrics → Compare to benchmarks → Generate advice
- Tools for querying balance, expenses, transactions, savings rate, budgets, affordability
- Error handling for missing data
- Suggests credit card when income data is empty
- Logs interactions in agent_debug.log

## Debugging Notes

- Initial setup used deprecated initialize_agent; switched to create_tool_calling_agent for modern LangChain
- Prompt tuned to enforce strict chain-of-thought process to prevent hallucination
- Added error handling in finance_service functions to return messages instead of crashing when no data
- For credit card suggestion: included in system prompt when income is empty
- Tools designed to gather accurate data from database, compute metrics, and compare to benchmarks