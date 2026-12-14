# Retail Sales BI Copilot (AI-602)

Agentic AI-driven Business Intelligence: a Power BI dashboard plus a Streamlit app where LLM agents
answer business questions on retail sales data (Superstore 2014-2017, 9,994 order lines).

## Agents
| Agent | Job |
| --- | --- |
| Planner (LangGraph supervisor) | Splits a request into steps, picks agents, pauses for human approval, combines results |
| Analyst | Natural language → SQL (read-only) → answer + chart, fixes its own SQL errors |
| Forecast | Holt-Winters monthly forecast with back-test accuracy (MAPE) and 80% range |
| Risk | Year-over-year sales drops, loss-making sub-categories/products, discount impact |
| Knowledge (RAG) | Answers policy / KPI-definition questions from `knowledge/` documents with sources |
| Report | Executive summary PDF; every number the LLM writes is fact-checked against the database |

Responsible AI: SQL guardrail + read-only DB, no customer names, human-in-the-loop, fact-check,
grounded RAG answers with sources, local LLM option, audit log (`logs/audit.jsonl`).

## Setup (Windows)
1. `python -m venv .venv` then `.venv\Scripts\activate`
2. `python -m pip install -r requirements.txt`
3. `ollama pull qwen2.5:7b`
4. Copy `.env.example` to `.env`
5. `python data/download_data.py` then `python data/load_data.py`
6. `python -m core.llm` (checks the LLM connection)
7. `python -m streamlit run app/streamlit_app.py`
8. Tests: `python -m pytest`

Executive report from the command line: `python -m agents.report`
Online deployment: see `DEPLOY.md`. Folder details: see `FOLDER_GUIDE.md`.

## Tech
Python, Streamlit, LangGraph, LangChain (Ollama / Groq / Gemini), SQLite, pandas, statsmodels,
scikit-learn (TF-IDF RAG) / Chroma, fpdf2, matplotlib, Plotly, Power BI Desktop (DAX).
