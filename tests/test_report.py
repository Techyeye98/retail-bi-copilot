"""Report agent with a fake LLM: fact-check, self-correction retry and PDF output."""
import sqlite3
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from agents import report


class FakeLLM:
    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return type("R", (), {"content": self.replies.pop(0)})()


def make_db(tmp_path):
    db = tmp_path / "t.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE orders(order_id TEXT, customer_id TEXT, order_date TEXT, region TEXT, category TEXT, "
                "sub_category TEXT, product_name TEXT, sales REAL, profit REAL, discount REAL)")
    rows, i = [], 0
    for y in (2015, 2016, 2017):
        for m in range(1, 13):
            base = 1000 + 50 * (y - 2015) * 12 + 300 * (m in (11, 12))
            for reg, cat, sub, prod, prof, disc in (("West", "Furniture", "Tables", "Desk A", -20, 0.4),
                                                    ("East", "Technology", "Phones", "Phone B", 30, 0.0)):
                i += 1
                rows.append((str(i), f"c{i % 7}", f"{y}-{m:02d}-10", reg, cat, sub, prod, base, prof, disc))
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit(); con.close()
    return db


def test_check_numbers():
    facts = "Total sales: $2,297,200.86\nProfit margin: 12.5%\nTables -17,725.48"
    assert report.check_numbers("Sales were $2.3 million, margin 12.5%, Tables lost $17,725", facts) == []
    assert report.check_numbers("Sales were $5.69 million", facts) == ["5.69 million"]


def test_report_retries_on_wrong_numbers_and_builds_pdf(tmp_path):
    db = make_db(tmp_path)
    good = "HEADLINE: Business is profitable.\nKEY FINDINGS:\n- Tables make a loss.\nRECOMMENDATIONS:\n- Cut discounts."
    llm = FakeLLM(["HEADLINE: Sales hit $9,999,999.", good])
    out = report.generate(llm, db_path=db, save=False)
    assert out["attempts"] == 2 and out["unverified"] == []
    assert "NOT in the facts" in llm.prompts[1]
    assert out["pdf"][:4] == b"%PDF" and len(out["pdf"]) > 2000
