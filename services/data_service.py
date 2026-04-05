import pandas as pd
from database.models import get_connection
import os

def categorize(text):
    text = text.lower()
    if "uber" in text: return "Transport"
    if "zomato" in text: return "Food"
    if "amazon" in text: return "Shopping"
    if "salary" in text: return "Income"
    return "Other"

def load_data(csv_file=None):
    if csv_file is None:
        # Get the directory of this script
        script_dir = os.path.dirname(os.path.abspath(__file__))
        csv_file = os.path.join(script_dir, "..", "data", "sample_data.csv")
    
    df = pd.read_csv(csv_file)
    conn = get_connection()
    for _, row in df.iterrows():
        amount = row["amount"]
        trans_type = 'expense' if amount > 0 else 'income'
        amount = abs(amount)  # Make amount positive
        category = categorize(row["description"])
        if trans_type == 'income':
            category = "Income"  # Override for income
        conn.execute(
            "INSERT INTO transactions (user_id, date, description, amount, category, type) VALUES (?, ?, ?, ?, ?, ?)",
            (1, row["date"], row["description"], amount, category, trans_type)
        )
    conn.commit()
    conn.close()
