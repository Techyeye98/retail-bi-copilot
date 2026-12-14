"""One place to get the LLM. Change LLM_PROVIDER in .env to switch, no code change needed."""
import os
from dotenv import load_dotenv

load_dotenv()


def get_llm(temperature: float = 0.1):
    provider = os.getenv("LLM_PROVIDER", "ollama").lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            temperature=temperature,
        )
    if provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=os.getenv("GROQ_MODEL"), temperature=temperature)
    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL"), temperature=temperature)

    raise ValueError(f"Unknown LLM_PROVIDER: {provider}")


if __name__ == "__main__":
    print(get_llm().invoke("Reply with one line: LLM connection OK").content)
