"""Configurable LangChain chat model factory and structured-output helpers."""

import logging
from typing import TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage
from pydantic import BaseModel, ValidationError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class LLMConfigurationError(RuntimeError):
    """Raised when no usable LLM provider is configured."""


def build_chat_model(
    provider: str | None = None,
    model_name: str | None = None,
    settings: Settings | None = None,
    temperature: float | None = None,
) -> BaseChatModel:
    """Instantiate a LangChain chat model from environment configuration."""
    cfg = settings or get_settings()
    chosen_provider = (provider or cfg.llm_provider).strip().lower()
    chosen_model = (model_name or cfg.llm_model).strip()
    temp = cfg.llm_temperature if temperature is None else temperature

    if chosen_provider == "gemini":
        if not cfg.gemini_api_key:
            raise LLMConfigurationError("GEMINI_API_KEY is not configured.")
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=chosen_model or "gemini-3.5-flash-lite",
            google_api_key=cfg.gemini_api_key,
            timeout=cfg.llm_timeout_seconds,
            max_retries=1,
        )

    if chosen_provider == "openai":
        if not cfg.openai_api_key:
            raise LLMConfigurationError("OPENAI_API_KEY is not configured.")
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=chosen_model or "gpt-4o-mini",
            api_key=cfg.openai_api_key,
            temperature=temp,
            timeout=cfg.llm_timeout_seconds,
            max_retries=1,
        )

    if chosen_provider == "anthropic":
        if not cfg.anthropic_api_key:
            raise LLMConfigurationError("ANTHROPIC_API_KEY is not configured.")
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=chosen_model or "claude-3-5-sonnet-latest",
            api_key=cfg.anthropic_api_key,
            temperature=temp,
            timeout=cfg.llm_timeout_seconds,
            max_retries=1,
        )

    if chosen_provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=chosen_model or "llama3.1",
            base_url=cfg.ollama_base_url,
            temperature=temp,
        )

    raise LLMConfigurationError(f"Unsupported LLM provider: {chosen_provider}")


def get_primary_and_fallback_models(
    settings: Settings | None = None,
) -> tuple[BaseChatModel | None, BaseChatModel | None]:
    """Return (primary_model, optional_fallback_model) without crashing if unconfigured."""
    cfg = settings or get_settings()
    primary: BaseChatModel | None = None
    fallback: BaseChatModel | None = None

    try:
        primary = build_chat_model(settings=cfg)
    except LLMConfigurationError as exc:
        logger.warning("Primary LLM unavailable: %s", exc)

    if cfg.llm_fallback_provider and cfg.has_llm_credentials(cfg.llm_fallback_provider):
        try:
            fallback = build_chat_model(
                provider=cfg.llm_fallback_provider,
                model_name=cfg.llm_fallback_model or None,
                settings=cfg,
            )
        except LLMConfigurationError as exc:
            logger.warning("Fallback LLM unavailable: %s", exc)

    return primary, fallback


def _invoke_structured_once(model: BaseChatModel, schema: type[T], messages: list[BaseMessage]) -> T:
    structured_llm = model.with_structured_output(schema)
    result = structured_llm.invoke(messages)
    if isinstance(result, schema):
        return result
    if isinstance(result, dict):
        return schema.model_validate(result)
    raise ValueError(f"Unexpected structured output type: {type(result).__name__}")


@retry(
    reraise=True,
    stop=stop_after_attempt(2),
    wait=wait_exponential(multiplier=0.5, min=0.5, max=2.0),
    retry=retry_if_exception_type((ValueError, ValidationError, TimeoutError)),
)
def _invoke_with_retry(model: BaseChatModel, schema: type[T], messages: list[BaseMessage]) -> T:
    return _invoke_structured_once(model, schema, messages)


def invoke_structured_safe(
    schema: type[T],
    messages: list[BaseMessage],
    primary_model: BaseChatModel | None = None,
    fallback_model: BaseChatModel | None = None,
) -> tuple[T | None, list[str]]:
    """Invoke structured output with retry and optional fallback model.

    Returns (parsed_model_or_none, warning_messages). Never fabricates output silently.
    """
    warnings: list[str] = []
    if primary_model is None and fallback_model is None:
        return None, ["No LLM provider credentials configured; using deterministic fallback."]

    if primary_model is not None:
        try:
            return _invoke_with_retry(primary_model, schema, messages), warnings
        except Exception as exc:
            logger.warning("Primary structured LLM call failed for %s: %s", schema.__name__, exc)
            warnings.append(f"Primary LLM structured output failed ({type(exc).__name__}); checking fallback.")

    if fallback_model is not None:
        try:
            return _invoke_with_retry(fallback_model, schema, messages), warnings
        except Exception as exc:
            logger.warning("Fallback structured LLM call failed for %s: %s", schema.__name__, exc)
            warnings.append(f"Fallback LLM structured output failed ({type(exc).__name__}).")

    return None, warnings
