"""Analyst agent: turns a business question in English into SQL, runs it safely,
fixes its own SQL if it fails (self-correction), and explains the result in plain language."""
import re

from core import audit
from tools.sql_tool import get_schema, run_query

MAX_RETRIES = 2

SQL_PROMPT = """You are an expert SQL analyst for a retail business. Write ONE SQLite query that answers the question.

{schema}

Rules:
- Only SELECT queries. Use only the table and columns above.
- Dates are text 'YYYY-MM-DD': use strftime('%Y', order_date), strftime('%Y-%m', order_date).
- Round money to 2 decimals. Give clear column aliases (e.g. total_sales).
- Customer names are not stored (privacy). Use customer_id when a customer is needed.
- Profit is negative when there is a loss. "Highest loss" / "biggest loss" / "worst" means the most
  negative total: compute SUM(profit) per group (do NOT filter profit < 0) and ORDER BY it ASC.
- "Top" / "best" / "highest sales or profit" means ORDER BY ... DESC.
- Return only the SQL inside ```sql ``` with no explanation.
{error_note}
Question: {question}"""

ANSWER_PROMPT = """You are a business analyst explaining results to a manager.
Question: {question}
SQL used: {sql}
Result (first rows):
{table}

Write a short answer (3-5 sentences): the direct answer with numbers first, then one insight
(trend, biggest/smallest, or anything unusual), then one practical recommendation.
Use only the numbers in the result, exactly as shown (they are in US dollars, not millions or
thousands unless the number itself is that big). A negative profit is a loss. Do not invent data."""


def extract_sql(text: str) -> str:
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    return (m.group(1) if m else text).strip()


def ask(question: str, llm, db_path=None) -> dict:
    """Returns {question, sql, data (DataFrame or None), answer, attempts, error}."""
    schema = get_schema(db_path)
    error_note, sql, attempts = "", "", 0
    for attempts in range(1, MAX_RETRIES + 2):
        reply = llm.invoke(SQL_PROMPT.format(schema=schema, question=question, error_note=error_note)).content
        sql = extract_sql(reply)
        try:
            df = run_query(sql, db_path=db_path)
            break
        except ValueError as e:  # blocked by guardrails: stop at once, never retry a write
            audit.log("sql_blocked", question=question, sql=sql, reason=str(e))
            return {"question": question, "sql": sql, "data": None, "answer": None,
                    "attempts": attempts, "error": None, "blocked": str(e)}
        except Exception as e:  # bad SQL: tell the LLM the error and let it fix the query
            error_note = f"\nYour previous query failed.\nQuery: {sql}\nError: {e}\nFix it."
    else:
        return {"question": question, "sql": sql, "data": None, "answer": None,
                "attempts": attempts, "error": error_note.strip(), "blocked": None}

    table = df.head(20).to_string(index=False, float_format=lambda v: f"{v:,.2f}") if not df.empty else "(no rows)"
    answer = llm.invoke(ANSWER_PROMPT.format(question=question, sql=sql, table=table)).content
    return {"question": question, "sql": sql, "data": df, "answer": answer,
            "attempts": attempts, "error": None, "blocked": None}
