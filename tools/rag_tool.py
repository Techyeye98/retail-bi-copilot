"""RAG retrieval tool: finds the most relevant parts of the company documents in knowledge/.

Two backends (set RAG_BACKEND in .env):
- tfidf  (default) : scikit-learn TF-IDF + cosine similarity. No extra model, works offline, instant.
- chroma           : Chroma vector DB with Ollama embeddings (ollama pull nomic-embed-text).
                     Better for questions worded differently from the documents.
"""
import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = ROOT / "knowledge"
CHROMA_DIR = ROOT / "data" / "chroma"


def load_chunks(folder=KNOWLEDGE_DIR) -> list:
    """Split every document into chunks at its headings (##). Each chunk keeps its title for context."""
    chunks = []
    for f in sorted(Path(folder).glob("*.*")):
        if f.suffix.lower() not in (".md", ".txt") or f.name.lower() == "readme.md":
            continue
        text = f.read_text(encoding="utf-8")
        title = (re.search(r"^#\s+(.+)$", text, re.M) or [None, f.stem])[1]
        body = re.sub(r"^#\s+.+$", "", text, count=1, flags=re.M)   # title is kept separately
        for part in re.split(r"\n(?=##\s)", body):
            part = part.strip()
            if len(part) > 40:
                chunks.append({"source": f.name, "title": title, "text": part})
    return chunks


class TfidfRetriever:
    def __init__(self, chunks):
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.chunks = chunks
        self.vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
        self.matrix = self.vec.fit_transform([c["title"] + " " + c["text"] for c in chunks])

    def search(self, query, k=3):
        from sklearn.metrics.pairwise import cosine_similarity
        scores = cosine_similarity(self.vec.transform([query]), self.matrix)[0]
        best = scores.argsort()[::-1][:k]
        return [{**self.chunks[i], "score": round(float(scores[i]), 3)} for i in best if scores[i] > 0]


class ChromaRetriever:
    def __init__(self, chunks):
        import chromadb
        from langchain_ollama import OllamaEmbeddings
        self.emb = OllamaEmbeddings(model=os.getenv("EMBED_MODEL", "nomic-embed-text"),
                                    base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))
        client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self.col = client.get_or_create_collection("knowledge", metadata={"hnsw:space": "cosine"})
        if self.col.count() != len(chunks):   # (re)build the index when documents change
            if self.col.count():
                self.col.delete(ids=self.col.get()["ids"])
            texts = [c["title"] + "\n" + c["text"] for c in chunks]
            self.col.add(ids=[str(i) for i in range(len(chunks))], documents=texts,
                         embeddings=self.emb.embed_documents(texts),
                         metadatas=[{"source": c["source"], "title": c["title"]} for c in chunks])
        self.chunks = chunks

    def search(self, query, k=3):
        r = self.col.query(query_embeddings=[self.emb.embed_query(query)], n_results=k)
        return [{**self.chunks[int(i)], "score": round(1 - d, 3)} for i, d in zip(r["ids"][0], r["distances"][0])]


_retriever = None


def get_retriever(folder=None):
    global _retriever
    if folder is not None:   # used by tests
        return TfidfRetriever(load_chunks(folder))
    if _retriever is None:
        chunks = load_chunks()
        _retriever = ChromaRetriever(chunks) if os.getenv("RAG_BACKEND", "tfidf") == "chroma" else TfidfRetriever(chunks)
    return _retriever


def retrieve(query: str, k=3, folder=None) -> list:
    return get_retriever(folder).search(query, k)
