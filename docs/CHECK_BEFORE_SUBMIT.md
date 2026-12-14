# AI-602: submit karne se pehle yeh check karo

Yeh cheezein Sem 5 (Career Compass) ki files se same-to-same uthayi hain, ya maine andaaza lagaya hai.
Ek baar dekh lena. Galat ho to mujhe bata do, main badal dunga.

## 1. Cover page (report + PPT dono)
- [ ] **Group members aur roll numbers:** Namya Mehta (3143), Fravash Gulestan (3120). Sem 5 se liye hain. Teesra member hai to add karna hai.
- [ ] **Guide ka naam:** Dr. Nitesh Patel. Sem 5 se liya hai. 602 ke guide alag ho sakte hain.
- [ ] **Subject line:** "Submitted as a partial requirement for (Agentic AI-Driven BI, AI-602)". Subject ka exact naam college ke format se match karo.
- [ ] **Year 2026-27, "TYBCA [AI] - SEM 6", college logos/banner:** Sem 5 cover se hain.
- [ ] **PPT title slide pe "A PROJECT REPORT ON":** Sem 5 PPT mein bhi yahi tha. Chaho to "A PROJECT PRESENTATION ON" kar sakte hain.

## 2. Header / footer
- [ ] Footer mein "SASCMA English Medium College, Surat" + page number hai, Sem 5 jaisa.

## 3. Report ke andar
- [ ] **Hardware table (Chapter 3.3):** tumhare laptop ke specs likhe hain (i5-13450HX, 16 GB RAM, RTX 4050). Viva kisi aur laptop pe hai to update karna padega.
- [ ] **Knowledge folder ke policy documents** (discount policy, regional targets, etc.) project ke liye banaye gaye sample documents hain, asli company ke nahi. Report mein yeh likha hai. Teacher pooche to yahi batana.
- [ ] **Reference [11]:** Kaggle dataset ke author ka naam "V. Kumar" likha hai. Kaggle link (vivek468/superstore-dataset-final) pe naam ek baar check kar lena.
- [ ] **Index ke page numbers** script se PDF padh ke bante hain, PDF mein sahi hain. Word mein khol ke kuch add/delete kiya to numbers badal sakte hain: tab report Word mein edit karne ke bajaye `docs/build/build_report.py` mein text badlo aur `python docs/build/build_all.py` chalao.
- [ ] **Cover pe college aur university ka naam** (SASCMA English Medium College, Surat; Veer Narmad South Gujarat University) text mein bhi add kiya hai. College format mein na ho to `build_report.py` se hata do.

## 4. Screenshots
- [ ] Saare screenshots 12 Dec 2026 ko tumhare laptop pe live Qwen 2.5 7B ke saath liye gaye hain. UI ya answers baad mein badle to naye screenshots lene padenge.
- [x] **Audit page ka screenshot** 14 Dec 2026 ko naya liya (live Qwen 2.5 7B run ke baad). Power BI screenshots bhi 14 Dec ke hain.
- [ ] LLM har baar thoda alag answer deta hai, isliye viva mein answer screenshot se word-to-word match nahi karega. Numbers same rahenge.

## 5. Sirf agar Groq ya Gemini use karoge
- [ ] `.env.example` mein `GROQ_MODEL=openai/gpt-oss-120b` likha hai. Maine verify nahi kiya ki yeh model Groq pe abhi available hai ya nahi. Use karne se pehle console.groq.com pe check kar lena. Ollama ke liye yeh zaroori nahi hai. Gemini ke model naam (`gemini-3.5-flash-lite`) bhi ek baar ai.google.dev pe check kar lena.
