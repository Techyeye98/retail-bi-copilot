"""SQL tool, LLM settings and audit log: the small pieces every agent depends on."""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1]))
from agents import forecast
from core import audit, llm
from tests.test_forecast_risk import make_db
from tools.sql_tool import _connect, run_query


def test_limit_still_works_after_a_trailing_comment(tmp_path):
    db = make_db(tmp_path)
    df = run_query("SELECT * FROM orders -- all rows", limit=5, db_path=db)
    assert len(df) == 5


def test_params_are_not_pasted_into_sql(tmp_path):
    db = make_db(tmp_path)
    df = run_query("SELECT COUNT(*) AS n FROM orders WHERE region = ?", db_path=db, params=["West' OR '1'='1"])
    assert df["n"][0] == 0


def test_database_is_opened_read_only_even_in_a_folder_with_spaces(tmp_path):
    folder = tmp_path / "My Project #1"
    folder.mkdir()
    db = make_db(folder)
    assert len(run_query("SELECT * FROM orders", limit=3, db_path=db)) == 3
    con = _connect(db)
    with pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM orders")
    con.close()


def test_forecast_rejects_bad_input(tmp_path):
    db = make_db(tmp_path)
    with pytest.raises(ValueError):
        forecast.monthly_series("quantity; DROP TABLE orders", db_path=db)
    with pytest.raises(ValueError):
        forecast.monthly_series("sales", region="Mars", db_path=db)


@pytest.mark.parametrize("env, message", [
    ({"LLM_PROVIDER": "openai"}, "Unknown LLM_PROVIDER"),
    ({"LLM_PROVIDER": "groq", "GROQ_MODEL": "x", "GROQ_API_KEY": ""}, "GROQ_API_KEY is empty"),
    ({"LLM_PROVIDER": "gemini", "GEMINI_MODEL": "", "GOOGLE_API_KEY": "k"}, "GEMINI_MODEL is empty"),
])
def test_llm_settings_give_clear_errors(monkeypatch, env, message):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    with pytest.raises(ValueError, match=message):
        llm.settings()


def test_llm_settings_default_is_local_ollama(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    assert llm.settings() == ("ollama", "qwen2.5:7b")


def test_audit_log_skips_broken_lines(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "audit.jsonl")
    audit.log("plan_made", question="q1")
    with audit.LOG_FILE.open("a", encoding="utf-8") as f:
        f.write('{"time": "half-writ\n')
    audit.log("human_approved")
    assert [r["event"] for r in audit.read()] == ["human_approved", "plan_made"]
