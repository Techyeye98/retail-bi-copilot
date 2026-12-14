# AI-602 Viva Guide: Retail Sales BI Copilot

Isko viva se pehle 2-3 baar padh lo. Har answer ko apne shabdon mein bolna, ratta mat maarna.
Bold wali lines sabse important hain.

---

## 1. Project ek minute mein (intro ke liye ratt lo)

> "Humara project **Retail Sales BI Copilot** hai. Normal Power BI dashboard sirf fixed charts dikhata hai. Manager ko koi naya sawaal ho to analyst ke paas jaana padta hai.
> Humne dashboard ke saath **6 AI agents ki team** banayi hai. Manager simple English mein sawaal poochta hai, aur agents khud SQL likh ke answer dete hain, agle mahino ki sales forecast karte hain, risk dhundhte hain, company policy padhte hain, aur management ke liye fact-checked PDF report banate hain.
> Ek **Planner agent** kaam ko steps mein todta hai aur **pehle user se approval leta hai** (human-in-the-loop). Data **read-only** hai, AI kuch delete nahi kar sakta, aur har action ka **audit log** banta hai.
> Yeh sab laptop pe **free local LLM (Qwen 2.5 7B, Ollama)** se chalta hai. Gemini API pe bhi switch ho sakta hai."

---

## 2. Tech stack: kaunsi library, kya kaam

| Library / Tool | Kya kaam karti hai project mein | Ek line mein samjho |
|---|---|---|
| **Python** | Poora backend | Main language |
| **Streamlit** | Web app (UI) | Python se website banane ka tool |
| **SQLite** | Database (`data/sales.db`) | Ek file wala database, server nahi chahiye |
| **pandas** | Data load/clean, tables | Python ka Excel |
| **Power BI Desktop + DAX** | Dashboard (2 pages) | Microsoft ka BI tool. DAX = Power BI ke formulas |
| **Ollama** | LLM ko laptop pe chalata hai | Local AI server |
| **Qwen 2.5 7B** | Main LLM (dimaag) | Alibaba ka open-source model, 7 billion parameters |
| **LangChain** | LLM ko call karna, provider switch | LLM ke saath kaam karne ki library |
| **LangGraph** | Planner ka workflow + human approval | Agents ko graph (flowchart) mein jodta hai |
| **statsmodels** | Forecast (Holt-Winters) | Statistics/time-series library |
| **scikit-learn** | TF-IDF search (RAG ke liye) | ML library, yahan text search ke liye |
| **ChromaDB** (optional) | Vector database (RAG ka advanced option) | Meaning se search karne wala DB |
| **Plotly** | App ke interactive charts | Hover wale charts |
| **matplotlib + fpdf2** | PDF report ka chart + PDF banana | |
| **python-dotenv** | `.env` file se settings padhna | API key code mein nahi likhni padti |
| **pytest** | Automated testing (35 tests) | |
| **Gemini / Groq API** | Cloud LLM ka option | Ollama ki jagah use ho sakta hai |

**Q: Itni saari libraries kyun?** Har library ek kaam ke liye best hai. Hum ne wheel dobara nahi banaya. Jaise forecast ke liye statsmodels standard hai, agents ke liye LangGraph.

---

## 3. LLM / Model ke sawaal

**Q: Kaunsa model use kiya?**
**Qwen 2.5 7B**, Ollama se laptop pe chalta hai. 7B = 7 billion parameters. Q4 quantization ke saath yeh ~5 GB ka hai aur RTX 4050 (6 GB GPU) pe chal jaata hai.

**Q: ChatGPT kyun nahi use kiya?**
1. **Free hai**, koi API bill nahi.
2. **Privacy:** company ka data laptop se bahar nahi jaata.
3. Internet ke bina bhi chalta hai.
Phir bhi `.env` mein ek line badal ke Gemini ya Groq (cloud) pe switch ho sakta hai, code change nahi karna padta.

**Q: Qwen hi kyun, Llama kyun nahi?**
Qwen 2.5 SQL aur JSON (structured output) achha likhta hai aur 7B size mein fast hai. Humare kaam (SQL likhna, plan JSON mein dena) ke liye yeh best fit tha.

**Q: Model ko train / fine-tune kiya?**
**Nahi.** Pre-trained model use kiya hai. Humne **prompt engineering** kiya, matlab model ko clear instructions diye (table ka structure, rules, examples). Isliye training data aur GPU ki zarurat nahi padi.

**Q: Temperature kitna hai?**
0.1 (low). Low temperature = model kam "creative", zyada consistent. Business numbers ke liye yahi chahiye.

**Q: LLM galat answer de (hallucination) to?**
3 cheezein ki hain:
1. **Analyst:** answer database ke real SQL result se banta hai, LLM apne mann se number nahi bolta.
2. **Report:** **fact-check**. Summary ke har number ko database ke numbers se match karte hain (0.3% tolerance). Galat number mila to LLM ko dobara likhne bolte hain.
3. **Safe discount limit** jaise numbers code calculate karta hai, LLM nahi.

---

## 4. Workflow: poora flow step by step

```
User ka sawaal
   → Planner agent (LLM) plan banata hai: kaunse agents, kis order mein
   → App plan dikhata hai aur RUK jaata hai  ← Human-in-the-loop
   → User Approve / Reject / steps hataata hai
   → Har agent apna kaam karta hai (SQL, forecast, risk scan, document search, report)
   → Planner sab results jod ke ek short answer deta hai
   → Har step audit log mein save hota hai
```

**Data ka flow:**
Kaggle CSV (Superstore, 9,994 rows) → `load_data.py` clean karta hai → `sales.db` (SQLite) → agents + Power BI dono isi data se kaam karte hain.

**Q: Agent kya hota hai? Normal chatbot se kaise alag hai?**
Chatbot sirf baat karta hai. **Agent tools use karta hai aur kaam karta hai**: SQL chalana, forecast model chalana, document search karna, PDF banana. Plus hamare agents apni galti khud theek karte hain (self-correction).

**Q: Multi-agent kyun? Ek hi agent se kyun nahi?**
Ek bada agent sab kaam kare to prompt bahut lamba aur confusing ho jaata hai, aur galtiyan badhti hain. Alag agents = har ek ka ek kaam, chhota prompt, aasaan testing. Jaise company mein alag departments hote hain.

---

## 5. Har agent ek-ek karke

### Planner (supervisor), LangGraph
- User ke sawaal ko **JSON plan** mein todta hai (max 4 steps). Jaise: "Forecast West 3 months" + "Risk scan".
- Plan check hota hai: galat agent naam, galat region hata deta hai, months ko 3-12 ke beech rakhta hai.
- LLM ka plan kharab ho to **keyword rules** se backup plan banta hai.
- **Q: LangGraph kya hai?** Agents ko flowchart (graph) ki tarah jodne ki library. Humare graph mein 3 nodes hain: **plan → execute → synthesize**. `interrupt_before=["execute"]` lagaya hai, isliye graph plan ke baad ruk jaata hai aur human approval ka wait karta hai.

### Analyst (Text-to-SQL)
- English sawaal → LLM SQL likhta hai → **guardrail check** → database pe chalta hai → LLM result ko simple English mein samjhata hai + chart.
- **Self-correction:** SQL error aaye to error message LLM ko wapas dete hain, woh SQL theek karta hai (max 2 retry).
- **Guardrail:** sirf `SELECT` / `WITH` allowed. `DELETE`, `UPDATE`, `DROP`, `INSERT` turant block. Database bhi **read-only mode** mein khulta hai (double safety).

### Forecast (Holt-Winters)
- Monthly sales/profit ka forecast, region aur category filter ke saath, 3-12 months.
- **Holt-Winters** = level + trend + seasonality (12 mahine ka pattern). Superstore mein har saal Nov-Dec high aur Jan-Feb low hota hai, yeh model woh pattern pakadta hai.
- **Accuracy check (back-test):** last 6 known months chhupa ke forecast karte hain aur asli se compare karte hain. Error = **MAPE 15.6%** (monthly retail ke liye achha hai).
- 80% range bhi deta hai (low-high).

### Risk (early warning)
Bina pooche 3 cheezein dhundhta hai:
1. **Sales drop:** kisi region ki sales pichle saal ke *same mahine* se 25%+ kam (same month se compare karte hain taaki normal seasonal girawat alarm na bane).
2. **Loss wali sub-categories aur products** (Tables, Bookcases, Supplies).
3. **Discount ka effect:** kis discount level pe profit negative hota hai (30% se).

### Knowledge (RAG)
- Company ke policy documents (`knowledge/` folder, 4 files) se answer deta hai, **source file ka naam** ke saath.
- **RAG = Retrieval-Augmented Generation:** pehle documents mein relevant hissa dhundho (retrieval), phir sirf wahi LLM ko do aur answer likhwao (generation). Isse LLM apne mann se policy nahi banata.
- Search: **TF-IDF** (default, words ke importance se match). Option: **ChromaDB + embeddings** (meaning se match).
- Match score 0.08 se kam ho to bolta hai "documents mein yeh nahi hai", jhooth nahi bolta.
- **Note:** policy documents project ke liye banaye gaye sample hain, asli company ke nahi. Teacher pooche to yahi bolna.

### Report
- KPIs + forecast + risks collect karta hai → LLM executive summary likhta hai (headline, findings, recommendations) → **fact-check** → PDF (`reports/` folder).

---

## 6. Power BI ke sawaal

**Q: Power BI mein kya banaya?**
2 pages:
1. **Overview:** KPI cards (Sales, Profit, Margin, Orders), monthly trend, region/category, slicers (filters).
2. **Products & Risk:** sub-category matrix, discount vs profit, scatter, worst products.

**Q: DAX measures kaunse?** Total Sales, Total Profit, Profit Margin %, Sales LY (last year), YoY %.

**Q: Power BI hai to Streamlit app kyun?**
Power BI fixed sawaalon ke liye best hai (dashboard). Naye sawaal, forecast, AI summary aur approval wala workflow Power BI mein nahi hota. Isliye dono saath mein: **Power BI = dekhna, Copilot = poochna aur action**.

**Q: Customer privacy?** Data load karte waqt hi customer names hata diye jaate hain, isliye na database mein hain, na Power BI CSV mein. Agents sirf customer ID dekhte hain.

---

## 7. Safety / Ethics (yeh zaroor poochenge)

| Risk | Humara solution |
|---|---|
| AI data delete kar de | Guardrail (sirf SELECT) + read-only database |
| Customer privacy | Names hata diye, LLM ko names dene se mana kiya |
| AI bina permission kaam kare | Planner ruk ke approval leta hai |
| Galat numbers | Fact-check + numbers code calculate karta hai |
| Policy ka jhooth | RAG, sirf documents se answer + source |
| Kisne kya kiya pata na chale | Audit log (`logs/audit.jsonl`) |
| Data company ke bahar jaaye | Local model (Ollama), internet nahi chahiye |

**Q: Human-in-the-loop kya hai?** AI action lene se pehle insaan approve kare. Humare app mein plan dikhta hai, user steps hata sakta hai, approve ya reject kar sakta hai. Auto-approve toggle bhi hai, par default OFF hai.

---

## 8. Testing ke sawaal

**Q: Testing kaise ki?**
2 level pe:
1. **35 automated tests (pytest)** with a **fake LLM** (fixed answers deta hai). Isse har agent ka logic GPU ke bina, exact check hota hai. Jaise: DELETE block hota hai? Galat SQL ke baad retry hota hai? Galat number fact-check pakadta hai?
2. **9 manual tests** real Qwen model ke saath app mein. Har answer ko direct SQL query se match kiya.

**Q: Koi bug mila?**
**Haan, aur yeh achha point hai.** Live test mein Copilot ne bola "discount 30% tak rakho", jabki data mein **30% pe hi loss shuru** hota hai. Fix: safe limit (20%) ab **code calculate karta hai** aur LLM ko fact ki tarah deta hai. Iske baad har answer mein sahi 20% aaya.
Isse seekha: **LLM ko maths mat karne do, numbers code se do.**

---

## 9. Data / Results ke numbers (yaad rakho)

- Dataset: **Superstore (Kaggle)**, **9,994 order lines**, **5,009 orders**, **793 customers**, **2014-2017**, USA.
- Total sales **$2.30M**, profit **$286K**, margin **12.5%**.
- 2017 vs 2016: sales **+20.4%**, profit sirf **+14.2%** → margin gira (13.4% → 12.7%).
- **30%+ discount = loss:** total **-$135,376**. 50% discount pe har line pe avg **-$310**.
- Loss wali sub-categories: **Tables (-$17,725)**, Bookcases, Supplies.
- Sabse kam margin region: **Central (7.9%)**. Sabse bada loss state: **Texas (-$25,729)**.
- Forecast Jan-Mar 2018: **$47K, $39K, $76K**. MAPE **15.6%**.

---

## 10. Aur likely sawaal (short answers)

**Q: SQLite kyun, MySQL kyun nahi?** Ek file, setup nahi, college demo ke liye perfect. Read-only mode bhi aasaan. Bade system mein PostgreSQL/MySQL pe shift ho sakta hai, sirf connection badlega.

**Q: Streamlit kyun, Django/React kyun nahi?** Data apps ke liye Streamlit sabse fast hai, poora Python mein. BI project hai, isliye charts aur data pe focus rakha.

**Q: Prompt kya hota hai?** LLM ko diya gaya instruction text. Humare har agent ka apna prompt hai (rules + table structure + output format).

**Q: JSON plan kyun?** Code ko plan padhna hota hai. Free text se galti hoti, JSON fixed format hai.

**Q: Self-correction kaise kaam karta hai?** SQL fail → error message + purani SQL LLM ko wapas → LLM nayi SQL likhta hai → max 2 baar.

**Q: MAPE kya hai?** Mean Absolute Percentage Error. Forecast asli value se average kitne % door tha. 15.6% = average 15.6% galti.

**Q: TF-IDF kya hai?** Har word ko score deta hai: jo word ek document mein baar baar aaye par baaki documents mein kam ho, woh important. Isse question ke words se sabse matching paragraph milta hai.

**Q: Embeddings kya hote hain?** Text ko numbers ki list (vector) mein badalna, taaki similar meaning wale sentences paas-paas aayein. ChromaDB option mein use hota hai (`nomic-embed-text` model).

**Q: Online kaise chalega?** Streamlit Community Cloud pe, Gemini API ke saath (steps `DEPLOY.md` mein). Local version Ollama pe chalta hai.

**Q: Kitna time lagta hai ek answer mein?** Laptop GPU pe 5-30 second. Copilot (multiple agents) 30-60 second. Gemini pe zyada fast.

**Q: Limitations?**
- Purana data (2014-2017), ek hi company.
- Policy documents sample hain.
- 7B model bade cloud models se kam smart aur slow.
- Forecast sirf past sales dekhta hai, festivals/promotions nahi.

**Q: Future scope?** Live database + Power BI auto refresh, weekly risk email, what-if analysis ("discount 15% cap karein to?"), login + roles, chat memory.

**Q: Isme "agentic" kya hai?** Agents khud decide karte hain kaunsa tool use karna hai (planner), tools chalate hain (SQL, forecast), apni galti theek karte hain (retry, fact-check), aur multi-step kaam poora karte hain. Sirf text generate nahi karte.

**Q: Aapka role kya tha?** (Apna part pehle se decide kar lo. Jaise: ek member ne data + Power BI, doosre ne agents + app, sabne testing + report.)

---

## 11. Demo order (viva mein yahi dikhana)

1. **Power BI** `dashboard.pbix` kholo, 2 pages dikhao, ek slicer click karo.
2. App ka **Overview** page: KPIs, charts, AI team cards.
3. **AI Copilot:** "Forecast West region sales for the next 3 months and list the main risks" → plan dikhao → **Approve** → answer.
4. **Ask the Analyst:** "Which 5 states have the biggest loss?" → SQL expander kholo.
5. Same page: **"Delete all orders from Texas"** → blocked dikhao (safety).
6. **Executive report** → Generate → "Fact-check passed" + PDF download.
7. **Audit and safety** page → log mein sab dikh raha hai.

**Tip:** Ollama aur app viva se 10 minute pehle start kar lo. Pehla question thoda slow hota hai (model load hota hai), ek dummy question pehle hi pooch lo.
