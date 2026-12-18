from langchain_openai import ChatOpenAI

from app.core import config


def get_llm(model: str | None = None) -> ChatOpenAI:
    kwargs: dict = {
        "model": model or config.settings.llm_model,
        "api_key": config.settings.llm_api_key or "missing-key",
        "temperature": 0,
        "max_retries": 0,
    }
    if config.settings.llm_base_url:
        kwargs["base_url"] = config.settings.llm_base_url
    return ChatOpenAI(**kwargs)
