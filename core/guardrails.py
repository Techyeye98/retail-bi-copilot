"""Safety rules: agents may only READ the database."""
import re

# write / admin keywords. REPLACE is only blocked as a statement (REPLACE INTO), the replace() text function is fine.
BLOCKED = re.compile(r"\b(insert|update|delete|drop|alter|create|attach|detach|pragma|truncate|vacuum|reindex)\b"
                     r"|\breplace\b(?!\s*\()", re.I)
STRINGS = re.compile(r"'(?:[^']|'')*'")      # 'text' literals, so a product name like 'Drop Box' is not a false alarm


def check_sql(sql: str) -> str:
    """Return the cleaned SQL if it is a single read-only SELECT, else raise ValueError."""
    q = sql.strip().rstrip(";").strip()
    code = STRINGS.sub("''", q)
    if ";" in code:
        raise ValueError("Only one query is allowed.")
    if not re.match(r"^(select|with)\b", q, re.I):
        raise ValueError("Only SELECT queries are allowed.")
    if BLOCKED.search(code):
        raise ValueError("This query tries to change data, which is not allowed.")
    return q
