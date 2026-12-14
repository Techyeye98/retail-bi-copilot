"""Planner (LangGraph) + HITL pause/approve + Knowledge agent (RAG), all with a fake LLM."""
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from agents import knowledge, planner
from core import audit
from tests.test_report import FakeLLM, make_db

KNOWLEDGE = Path(__file__).resolve().parents[1] / "knowledge"


def test_parse_plan_cleans_bad_values():
    text = 'Sure! {"steps": [{"agent": "forecast", "metric": "profit", "region": "Mars", "horizon": 50},' \
           ' {"agent": "hacker"}, {"agent": "risk"}]}'
    plan = planner.parse_plan(text, "q")
    assert plan == [{"agent": "forecast", "metric": "profit", "region": None, "category": None, "horizon": 12},
                    {"agent": "risk"}]


def test_rule_plan_fallback():
    agents = [s["agent"] for s in planner.rule_plan("Forecast West sales and show risk alerts")]
    assert agents == ["forecast", "risk"]
    assert planner.rule_plan("total sales by region")[0]["agent"] == "analyst"


def test_graph_pauses_for_human_then_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "audit.jsonl")
    db = make_db(tmp_path)
    plan = {"steps": [{"agent": "forecast", "metric": "sales", "horizon": 3}, {"agent": "risk"}]}
    llm = FakeLLM([json.dumps(plan), "forecast text", "risk text", "combined answer"])
    cop = planner.Copilot(llm, db_path=db)

    pending = cop.start("Forecast sales and list risks")
    assert [s["agent"] for s in pending["plan"]] == ["forecast", "risk"] and pending["planner"] == "llm"
    assert len(llm.replies) == 3            # nothing executed yet: graph is waiting for approval

    out = cop.approve(pending)
    assert out["final"] == "combined answer"
    assert [r["kind"] for r in out["results"]] == ["forecast", "risk"]
    events = [e["event"] for e in audit.read()]
    assert "human_approved" in events and events.count("agent_run") == 2


def test_human_can_edit_plan(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "audit.jsonl")
    db = make_db(tmp_path)
    plan = {"steps": [{"agent": "risk"}, {"agent": "report"}]}
    llm = FakeLLM([json.dumps(plan), "risk only"])
    cop = planner.Copilot(llm, db_path=db)
    pending = cop.start("risks and report")
    out = cop.approve(pending, plan=[pending["plan"][0]])   # user removed the report step
    assert [r["kind"] for r in out["results"]] == ["risk"] and out["final"].startswith("risk only")


def test_knowledge_agent_uses_documents():
    llm = FakeLLM(["Max 40%. [discount_policy.md]"])
    r = knowledge.answer("What is the maximum discount allowed?", llm, folder=KNOWLEDGE)
    assert r["sources"][0]["source"] == "discount_policy.md"
    assert "Discounts above 40% are not allowed" in llm.prompts[0]
    assert knowledge.answer("Who won the cricket world cup?", FakeLLM([]), folder=KNOWLEDGE)["sources"] == []
