"""Knowledge agent (RAG): answers policy / definition questions from the company documents
in knowledge/, and always says which document the answer came from."""
from tools.rag_tool import retrieve

MIN_SCORE = 0.08   # below this the documents do not really talk about the question

PROMPT = """You answer questions for a retail company using ONLY the document extracts below.
If the extracts do not contain the answer, say exactly: "The company documents do not cover this."
Keep it to 2-4 sentences and end with the source file name in brackets, e.g. [discount_policy.md].

{context}

Question: {question}"""


def answer(question: str, llm, k=3, folder=None) -> dict:
    hits = retrieve(question, k=k, folder=folder)
    hits = [h for h in hits if h["score"] >= MIN_SCORE]
    if not hits:
        return {"question": question, "answer": "The company documents do not cover this.", "sources": []}
    context = "\n\n".join(f"--- {h['source']} ---\n{h['text']}" for h in hits)
    text = llm.invoke(PROMPT.format(context=context, question=question)).content
    return {"question": question, "answer": text, "sources": hits}
