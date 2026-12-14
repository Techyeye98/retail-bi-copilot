# Online hosting + Gemini API (simple guide)

## Pehle samjho: 2 alag cheezein hain

| | Kya hai | Kahan chalta hai |
|---|---|---|
| **LLM (dimaag)** | Jo English samajhta hai aur answer likhta hai | Ollama = tumhare laptop pe. Gemini = Google ke server pe |
| **App (website)** | Streamlit wali website | `localhost` = sirf tumhare laptop pe. Streamlit Cloud = internet pe, link se koi bhi khol sake |

- **Sirf Gemini lagao (Part A):** app laptop pe hi chalegi, bas Ollama ki zarurat nahi. Laptop slow ho ya GPU free na ho, tab kaam aata hai.
- **Online host karo (Part B):** app internet pe chalegi. Wahan Ollama nahi chal sakta (cloud pe GPU nahi hota), isliye online version **Gemini se hi chalega**.

---

## Part A: Laptop pe Gemini use karo (5 minute)

1. https://aistudio.google.com/apikey kholo, Google account se login karo, **Create API key** dabao. Key copy karo (`AIza...` se shuru hoti hai).
2. Project folder mein `.env` file Notepad mein kholo aur yeh 3 lines aise kar do:
   ```
   LLM_PROVIDER=gemini
   GOOGLE_API_KEY=yahan-apni-key-paste-karo
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
3. App band karke (Ctrl+C) wapas chalao: `python -m streamlit run app/streamlit_app.py`
4. Sidebar ke "System status" mein **LLM: gemini · gemini-3.5-flash-lite** dikhega. Ho gaya.

**Wapas Ollama pe jaana hai?** Sirf `LLM_PROVIDER=ollama` kar do aur app restart karo. Key wahin padi rehne do.

**Model ka naam:**
- `gemini-3.5-flash-lite`: sabse tez, sabse sasta. Demo ke liye best.
- `gemini-3.8-flash`: zyada smart, thoda zyada credit khaata hai.
- Error aaye "model not found", to https://ai.google.dev/gemini-api/docs/models pe current naam dekh ke `GEMINI_MODEL` badal do. (Google models badalta rehta hai. Purana `gemini-2.5-flash` naye accounts ke liye band hai.)

**Kitna kharcha?** Ek question = 2 se 4 LLM calls (plan, agents, summary). Free tier / free credits mein demo aur testing aaram se ho jaayegi.

---

## Part B: Internet pe host karo (Streamlit Community Cloud, free)

Iske liye 2 free account chahiye: **GitHub** (code rakhne ke liye) aur **Streamlit Cloud** (app chalane ke liye). Streamlit Cloud code sirf GitHub se hi uthata hai, isliye GitHub zaroori hai.

### Step 1: Code GitHub pe daalo
1. https://github.com pe account banao, phir **New repository**. Naam: `retail-bi-copilot`, **Private** select karo, Create.
2. Repo page pe **uploading an existing file** pe click karo aur project folder ki saari files/folders drag karo.
   - `.gitignore` file apne aap `.env`, `data/sales.db`, `logs/`, `reports/*.pdf` ko bahar rakhegi.
   - **`.env` kabhi upload mat karna** (usme tumhari API key hai). Galti se ho jaaye to turant AI Studio mein woh key delete karke nayi bana lo.
   - `sales.db` ki zarurat nahi hai: app pehli baar chalte hi `powerbi/orders_for_powerbi.csv` se khud bana leti hai (is CSV mein customer names nahi hain).
3. **Commit changes** dabao.

### Step 2: Streamlit Cloud pe app banao
1. https://share.streamlit.io kholo, **Continue with GitHub** se login karo, GitHub ko permission do.
2. **Create app** → "Deploy a public app from GitHub".
3. Repository: `retail-bi-copilot`, Branch: `main`, Main file path: `app/streamlit_app.py`.
4. **Advanced settings** kholo:
   - Python version: 3.12
   - **Secrets** box mein yeh paste karo (apni key daal ke):
     ```toml
     LLM_PROVIDER = "gemini"
     GOOGLE_API_KEY = "yahan-apni-key"
     GEMINI_MODEL = "gemini-3.5-flash-lite"
     ```
5. **Deploy** dabao. Pehli baar 5-10 minute lagte hain (libraries install hoti hain). Phir link milega jaise `https://retail-bi-copilot.streamlit.app`.

### Step 3: Check karo
- Overview page khule, KPI cards aayein.
- Ask the Analyst mein "Total sales by region" poochho.
- Sidebar mein LLM **gemini** dikhe.

### Dhyan rakhne wali baatein
- Private repo ho to bhi app ka link public hota hai. Jisko link milega woh use kar sakta hai aur tumhare Gemini credits use honge. Viva ke baad app ko **Settings → Delete app** se band kar sakte ho, ya Streamlit Cloud ke sharing settings mein sirf chuninda email IDs allow karo.
- App kuch din tak koi na khole to "sleep" ho jaati hai. Kholne pe "Yes, get this app back up" dabao, 1 minute mein wapas aa jaati hai. **Viva se 10 minute pehle ek baar khol lena.**
- Power BI dashboard online nahi chalta. Woh laptop pe Power BI Desktop mein hi dikhana hai (`powerbi/dashboard.pbix`), ya app ke Overview page se PDF download karke.
- Online version mein audit log aur reports har restart pe reset ho jaate hain (cloud ka disk temporary hota hai). Demo ke liye koi problem nahi.

### Problems
| Error | Kya karo |
|---|---|
| `model not found` / `404` | `GEMINI_MODEL` mein current model naam daalo (link upar) |
| `API key not valid` | Secrets mein key dobara paste karo, quotes ke andar, extra space nahi |
| `429` / quota / rate limit | Free limit khatam ho gayi. 1 minute ruko, ya AI Studio mein usage dekho |
| `ModuleNotFoundError` | `requirements.txt` GitHub pe upload hua hai ya nahi, check karo |
| App bahut der se "installing" | Pehli baar normal hai. 15 minute se zyada ho to **Manage app → Reboot** |

---

## Groq (optional, doosra free option)
Gemini ki jagah Groq bhi chal sakta hai: `LLM_PROVIDER=groq`, `GROQ_API_KEY=...`, aur `GROQ_MODEL` mein https://console.groq.com/docs/models se koi current model naam. (Note: `.env.example` wala `openai/gpt-oss-120b` naam verify nahi kiya gaya hai.)
