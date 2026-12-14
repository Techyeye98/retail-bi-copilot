# AI-602 Retail Sales BI Copilot: Folder Guide

Kaunsa folder/file kya karta hai, simple language me. Sab kuch ready + tested hai (35 tests).

| Folder / File | Kya hai |
| --- | --- |
| `data/raw/` | Kaggle ka Superstore CSV |
| `data/load_data.py` | CSV ko `data/sales.db` (SQLite, table `orders`) + Power BI CSV me convert karta hai, customer names hata ke |
| `data/download_data.py` | Kaggle se CSV direct download (kagglehub) |
| `powerbi/` | `dashboard.pbix` (2 pages), `exports/dashboard.pdf`, DAX measures, theme, privacy-safe CSV |
| `knowledge/` | Company documents (discount policy, KPI glossary, 2018 targets, shipping/returns) jinpe RAG chalta hai |
| `agents/planner.py` | **Planner / supervisor** (LangGraph): request ko steps me todta hai, sahi agent chunta hai, human approval ke liye rukta hai (HITL), phir results jodta hai |
| `agents/analyst.py` | English sawal → SQL → answer. Galat SQL ho to khud fix karta hai (self-correction) |
| `agents/forecast.py` | Holt-Winters se agle mahino ki sales/profit + accuracy check (MAPE) |
| `agents/risk.py` | Sales drops (YoY), loss-making products, risky discounts dhoondta hai |
| `agents/knowledge.py` | RAG agent: company documents se policy/definition answer + source batata hai |
| `agents/report.py` | Sab agents ke results → executive summary → har number ka fact-check → PDF |
| `tools/sql_tool.py` | Read-only database access + KPIs + (cloud pe) database auto-build |
| `tools/rag_tool.py` | Documents ko chunks me tod ke search (TF-IDF default, Chroma + Ollama embeddings optional) |
| `core/llm.py` | LLM switch: `.env` me `LLM_PROVIDER=ollama/groq/gemini` |
| `core/guardrails.py` | Safety: DELETE, DROP, UPDATE jaisi queries block |
| `core/audit.py` | Har plan, approval, rejection, agent run `logs/audit.jsonl` me likhta hai |
| `app/streamlit_app.py` | Web app: 7 pages (Overview, AI Copilot, Ask the Analyst, Forecast, Risk alerts, Executive report, Audit and safety) |
| `app/ui.py` | App ka design (CSS, cards, header, chart theme) |
| `reports/` | Report agent ke banaye hue PDF |
| `logs/` | Audit log (auto banta hai) |
| `tests/` | 35 pytest tests (guardrails, analyst, forecast/risk, report, planner/HITL/RAG, tools, app) |
| `docs/` | Project report (.docx + .pdf), PPT, screenshots, viva Q&A |
| `docs/build/` | Scripts jo diagrams, PPT aur report banate hain: `python docs/build/build_all.py` |
| `DEPLOY.md` | Streamlit Cloud pe free deploy karne ke steps (Groq ke saath) |
| `.env.example` | Settings ka sample. Copy karke `.env` banana |

## Data aur agents ka flow
CSV → `load_data.py` → `sales.db` → (1) Power BI dashboard, (2) Agents via `sql_tool.py`

User request → **Planner** (plan) → **Human approve** → Analyst / Forecast / Risk / Knowledge / Report → Planner answer jodta hai → Streamlit + audit log
