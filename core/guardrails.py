"""Safety rules: agents may only READ the database."""
import re

BLOCKED = re.compile(r"\b(insert|update|delete|drop|alter|create|replace|attach|pragma|truncate)\b", re.I)


def check_sql(sql: str) -> str:
    """Return the cleaned SQL if it is a single read-only SELECT, else raise ValueError."""
    q = sql.strip().rstrip(";").strip()
    if ";" in q:
        raise ValueError("Only one query is allowed.")
    if not re.match(r"^(select|with)\b", q, re.I):
        raise ValueError("Only SELECT queries are allowed.")
    if BLOCKED.search(q):
        raise ValueError("This query tries to change data, which is not allowed.")
    return q
