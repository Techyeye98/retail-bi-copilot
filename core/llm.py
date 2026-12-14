"""One place to get the LLM. Change LLM_PROVIDER in .env to switch, no code change needed."""
import os

from dotenv import load_dotenv

load_dotenv()

PROVIDERS = {   # provider: (model setting, default model, API key setting)
    "ollama": ("OLLAMA_MODEL", "qwen2.5:7b", None),
    "groq": ("GROQ_MODEL", None, "GROQ_API_KEY"),
    "gemini": ("GEMINI_MODEL", None, "GOOGLE_API_KEY"),
}


def settings() -> tuple:
    """(provider, model) from .env, checked. Raises ValueError with a clear message if something is missing."""
    provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown LLM_PROVIDER '{provider}' in .env. Use one of: {', '.join(PROVIDERS)}.")
    model_key, default, api_key = PROVIDERS[provider]
    model = os.getenv(model_key, "").strip() or default
    if not model:
        raise ValueError(f"{model_key} is empty in .env. Set the model name for {provider}.")
    if api_key and not os.getenv(api_key, "").strip():
        raise ValueError(f"{api_key} is empty in .env. Add your {provider} API key or set LLM_PROVIDER=ollama.")
    return provider, model


def get_llm(temperature: float = 0.1):
    provider, model = settings()
    if provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=model, temperature=temperature,
                          base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))
    if provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=model, temperature=temperature)
    from langchain_google_genai import ChatGoogleGenerativeAI
    return ChatGoogleGenerativeAI(model=model, temperature=temperature)


if __name__ == "__main__":   # python -m core.llm  ->  checks the LLM connection
    provider, model = settings()
    print(f"Provider: {provider}, model: {model}")
    try:
        print(get_llm().invoke("Reply with one line: LLM connection OK").content)
    except Exception as e:
        hint = " Is Ollama running? Start the Ollama app, then: ollama pull " + model if provider == "ollama" else ""
        raise SystemExit(f"LLM connection failed: {e}.{hint}")
