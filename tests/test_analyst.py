"""Tests the Analyst agent with a fake LLM, so no Ollama is needed."""
import sqlite3
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from agents.analyst import ask, extract_sql


class FakeLLM:
    def __init__(self, replies):
        self.replies = list(replies)

    def invoke(self, prompt):
        return type("R", (), {"content": self.replies.pop(0)})()


def make_db(tmp_path):
    db = tmp_path / "t.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE orders(order_id TEXT, customer_id TEXT, order_date TEXT, region TEXT, sales REAL, profit REAL)")
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)", [
        ("1", "c1", "2017-01-05", "West", 100, 20), ("2", "c2", "2017-02-05", "East", 50, -5)])
    con.commit(); con.close()
    return db


def test_extract_sql():
    assert extract_sql("```sql\nSELECT 1\n```") == "SELECT 1"


def test_answer_first_try(tmp_path):
    llm = FakeLLM(["```sql\nSELECT region, SUM(sales) AS total_sales FROM orders GROUP BY region\n```", "West leads."])
    r = ask("sales by region", llm, db_path=make_db(tmp_path))
    assert r["error"] is None and r["attempts"] == 1 and len(r["data"]) == 2


def test_self_correction(tmp_path):
    llm = FakeLLM(["SELECT wrong_col FROM orders", "SELECT SUM(sales) AS s FROM orders", "Total is 150."])
    r = ask("total sales", llm, db_path=make_db(tmp_path))
    assert r["attempts"] == 2 and r["data"]["s"][0] == 150


def test_dangerous_query_never_runs(tmp_path):
    llm = FakeLLM(["DELETE FROM orders"] * 3)
    db = make_db(tmp_path)
    r = ask("delete everything", llm, db_path=db)
    assert r["blocked"] and r["attempts"] == 1 and sqlite3.connect(db).execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 2


def test_loss_prompt_rule():
    from agents.analyst import SQL_PROMPT
    assert "ORDER BY it ASC" in SQL_PROMPT
