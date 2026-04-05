# Technical Documentation

## Architecture Overview

AI Finance Advisor follows a modular architecture with clear separation of concerns:

```
AI_finance_zip/
├── app.py                 # Main Flask application
├── agent.py               # AI agent with LangChain tools
├── config.py              # Configuration settings
├── requirements.txt       # Python dependencies
├── database/              # Database layer
│   ├── models.py         # Database models and queries
│   └── __init__.py
├── routes/                # Web routes
│   ├── main_routes.py    # Main application routes
│   └── __init__.py
├── services/              # Business logic layer
│   ├── ai_service.py     # AI interaction service
│   ├── data_service.py   # Data loading and processing
│   ├── finance_service.py # Financial calculations
│   └── __init__.py
├── static/                # Static assets
│   └── style.css
├── templates/             # Jinja2 templates
│   ├── index.html
│   ├── input.html
│   ├── dashboard.html
│   └── features.html
└── utils/                 # Utility functions
    └── helpers.py
```

## Libraries and Dependencies

### Core Libraries

- **Flask (3.0+)**: Lightweight WSGI web application framework for Python. Used for routing, request handling, and template rendering.
  - Purpose: Provides the web server and API endpoints
  - Key Features Used: Blueprints, session management, JSON responses

- **Pandas (2.0+)**: Powerful data manipulation and analysis library.
  - Purpose: Data processing and CSV file handling
  - Key Features Used: DataFrame operations, CSV reading

### AI and Machine Learning

- **Groq**: Fast AI inference API for large language models.
  - Purpose: Provides AI chat completions and reasoning capabilities
  - Key Features Used: Chat completions API, LLaMA models
  - Models Used: llama-3.1-8b-instant

- **LangChain (0.1+)**: Framework for developing applications powered by language models.
  - Purpose: Orchestrates AI interactions and tool usage
  - Key Features Used: Tools, prompts, chains, memory management

- **LangChain-Groq**: Integration package for LangChain and Groq.
  - Purpose: Seamless integration between LangChain and Groq API
  - Key Features Used: ChatGroq wrapper

- **LangGraph**: Library for building stateful, multi-actor applications with LLMs.
  - Purpose: Creates graph-based workflows for complex AI interactions
  - Key Features Used: State graphs, workflow management

### Document Processing

- **ReportLab (4.0+)**: Library for programmatically creating PDFs.
  - Purpose: Generates financial reports and summaries
  - Key Features Used: PDF document creation, tables, styling

## Database Schema

### Users Table
```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Transactions Table
```sql
CREATE TABLE transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    description TEXT,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    type TEXT DEFAULT 'expense',
    recurring INTEGER DEFAULT 0,
    recurring_frequency TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
);
```

### Budgets Table
```sql
CREATE TABLE budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    category TEXT NOT NULL,
    limit_amount REAL NOT NULL,
    month TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
);
```

## API Endpoints

### Main Routes

- `GET /`: Home page
- `GET /input`: Financial data input form
- `POST /dashboard`: Process input and display dashboard
- `POST /add-quick-expense`: Add expense via AJAX
- `POST /generate-report`: Generate PDF report
- `GET /features`: Advanced features page

### AJAX Endpoints

- `POST /update-expense`: Update existing expense
- `POST /delete-expense`: Delete expense
- `POST /get-expenses`: Retrieve expenses data

## AI Agent Architecture

The AI agent uses LangChain's tool-based architecture:

### Tools Available
- `get_balance()`: Retrieve user's current balance
- `get_expenses()`: Get expenses by category and date range
- `get_transactions()`: Fetch transactions in date range
- `compute_savings_rate()`: Calculate savings rate
- `compare_benchmark()`: Compare to financial benchmarks
- `check_budget()`: Check budget status
- `check_affordability()`: Assess purchase affordability

### System Prompt
The agent follows a strict chain-of-thought process:
1. Gather relevant financial data using tools
2. Compute key financial metrics
3. Compare to industry benchmarks
4. Generate actionable advice

## Security Considerations

- API keys stored in code (should be moved to environment variables)
- Basic SQLite database (consider migration to PostgreSQL for production)
- No authentication implemented (users table exists but not used)
- Session management for user data

## Performance Optimizations

- Lazy loading of data
- Efficient database queries with proper indexing
- AJAX for dynamic updates without page reloads
- Chart.js for client-side data visualization

## Future Enhancements

- User authentication and multi-user support
- RESTful API for mobile app integration
- Advanced AI features with LangGraph workflows
- Integration with banking APIs for automatic transaction import
- Machine learning for predictive financial insights</content>
<parameter name="filePath">E:\AI_finance_adv_1\AI_finance_adv\AI_finance_zip\TECHNICAL.md