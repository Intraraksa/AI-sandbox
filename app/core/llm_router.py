"""
LLM Router — Multi-model routing engine using LangChain.

Supports OpenAI (GPT-4o, GPT-4o-mini) and Google Gemini.
Extensible to Anthropic Claude and local models.

Pattern: Factory + Strategy — model-agnostic interface that
switches providers without changing business logic.
"""

import time
import asyncio
from typing import AsyncGenerator
from dataclasses import dataclass

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_core.language_models import BaseChatModel

from app.config import settings
from app.models.chat import LLMModelInfo, MessageMetadata


# ============================================================
# Model Registry — All supported models
# ============================================================

MODEL_REGISTRY: dict[str, dict] = {
    # OpenAI Models
    "gpt-4o": {
        "name": "GPT-4o",
        "provider": "openai",
        "langchain_model": "gpt-4o",
        "description": "Most capable OpenAI model. Great for complex reasoning.",
        "max_tokens": 4096,
        "cost_per_1k_input": 0.0025,
        "cost_per_1k_output": 0.01,
    },
    "gpt-4o-mini": {
        "name": "GPT-4o Mini",
        "provider": "openai",
        "langchain_model": "gpt-4o-mini",
        "description": "Fast and affordable. Good for most tasks.",
        "max_tokens": 4096,
        "cost_per_1k_input": 0.00015,
        "cost_per_1k_output": 0.0006,
    },
    # Google Gemini Models
    "gemini-pro": {
        "name": "Gemini Pro",
        "provider": "google",
        "langchain_model": "gemini-2.0-flash",
        "description": "Google's advanced model. Strong reasoning and coding.",
        "max_tokens": 4096,
        "cost_per_1k_input": 0.00035,
        "cost_per_1k_output": 0.0014,
    },
    "gemini-flash": {
        "name": "Gemini Flash",
        "provider": "google",
        "langchain_model": "gemini-2.0-flash-lite",
        "description": "Fast and efficient. Great for high-throughput tasks.",
        "max_tokens": 4096,
        "cost_per_1k_input": 0.000075,
        "cost_per_1k_output": 0.0003,
    },
}


# ============================================================
# LLM Provider Factory
# ============================================================

def _create_openai_llm(model_id: str, temperature: float, max_tokens: int) -> BaseChatModel:
    """Create an OpenAI LangChain LLM instance."""
    from langchain_openai import ChatOpenAI

    model_config = MODEL_REGISTRY[model_id]
    return ChatOpenAI(
        model=model_config["langchain_model"],
        temperature=temperature,
        max_tokens=max_tokens,
        api_key=settings.openai_api_key,
        streaming=True,
    )


def _create_google_llm(model_id: str, temperature: float, max_tokens: int) -> BaseChatModel:
    """Create a Google Gemini LangChain LLM instance."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    model_config = MODEL_REGISTRY[model_id]
    return ChatGoogleGenerativeAI(
        model=model_config["langchain_model"],
        temperature=temperature,
        max_tokens=max_tokens,
        google_api_key=settings.google_api_key,
    )


# Provider factory mapping
_PROVIDER_FACTORIES = {
    "openai": _create_openai_llm,
    "google": _create_google_llm,
}


# ============================================================
# LLM Router
# ============================================================

@dataclass
class LLMResponse:
    """Standardized response from any LLM."""
    model_id: str
    content: str
    metadata: MessageMetadata


class LLMRouter:
    """
    Multi-model LLM router.

    Routes requests to the appropriate provider based on model_id.
    Handles both synchronous and streaming responses.
    Calculates token usage and cost automatically.
    """

    def get_available_models(self) -> list[LLMModelInfo]:
        """Return list of all models with availability status."""
        models = []
        active_providers = settings.available_providers

        for model_id, config in MODEL_REGISTRY.items():
            models.append(
                LLMModelInfo(
                    id=model_id,
                    name=config["name"],
                    provider=config["provider"],
                    description=config["description"],
                    max_tokens=config["max_tokens"],
                    supports_streaming=True,
                    is_available=config["provider"] in active_providers,
                )
            )
        return models

    def _get_llm(
        self, model_id: str, temperature: float = 0.7, max_tokens: int = 2048
    ) -> BaseChatModel:
        """Create LLM instance for the given model."""
        if model_id not in MODEL_REGISTRY:
            raise ValueError(f"Unknown model: {model_id}")

        config = MODEL_REGISTRY[model_id]
        provider = config["provider"]

        if provider not in settings.available_providers:
            raise ValueError(
                f"Provider '{provider}' not configured. Set the API key in .env"
            )

        factory = _PROVIDER_FACTORIES.get(provider)
        if not factory:
            raise ValueError(f"No factory for provider: {provider}")

        return factory(model_id, temperature, max_tokens)

    def _build_messages(
        self, prompt: str, system_prompt: str | None = None
    ) -> list:
        """Build LangChain message list."""
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        return messages

    def _calculate_cost(self, model_id: str, tokens_in: int, tokens_out: int) -> float:
        """Calculate cost in USD based on token usage."""
        config = MODEL_REGISTRY[model_id]
        cost = (
            (tokens_in / 1000) * config["cost_per_1k_input"]
            + (tokens_out / 1000) * config["cost_per_1k_output"]
        )
        return round(cost, 6)

    async def generate(
        self,
        prompt: str,
        model_id: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        system_prompt: str | None = None,
    ) -> LLMResponse:
        """
        Generate a complete response from a single model.

        Returns:
            LLMResponse with content and metadata
        """
        llm = self._get_llm(model_id, temperature, max_tokens)
        messages = self._build_messages(prompt, system_prompt)

        start_time = time.time()
        response = await llm.ainvoke(messages)
        latency_ms = int((time.time() - start_time) * 1000)

        content = response.content

        # Extract token usage from response metadata if available
        usage = getattr(response, "usage_metadata", None) or {}
        tokens_in = usage.get("input_tokens", 0) or len(prompt.split()) * 2  # rough estimate
        tokens_out = usage.get("output_tokens", 0) or len(content.split()) * 2

        cost = self._calculate_cost(model_id, tokens_in, tokens_out)

        return LLMResponse(
            model_id=model_id,
            content=content,
            metadata=MessageMetadata(
                latency_ms=latency_ms,
                tokens_input=tokens_in,
                tokens_output=tokens_out,
                tokens_total=tokens_in + tokens_out,
                cost_usd=cost,
                model_id=model_id,
            ),
        )

    async def generate_stream(
        self,
        prompt: str,
        model_id: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        system_prompt: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """
        Stream response tokens from a single model.

        Yields:
            String chunks as they arrive from the LLM
        """
        llm = self._get_llm(model_id, temperature, max_tokens)
        messages = self._build_messages(prompt, system_prompt)

        async for chunk in llm.astream(messages):
            if chunk.content:
                yield chunk.content

    async def generate_multi(
        self,
        prompt: str,
        model_ids: list[str],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        system_prompt: str | None = None,
    ) -> list[LLMResponse]:
        """
        Send prompt to multiple models concurrently.

        Returns:
            List of LLMResponse, one per model (parallel execution)
        """
        tasks = [
            self.generate(prompt, mid, temperature, max_tokens, system_prompt)
            for mid in model_ids
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        responses = []
        for model_id, result in zip(model_ids, results):
            if isinstance(result, Exception):
                # Return error as content instead of crashing
                responses.append(
                    LLMResponse(
                        model_id=model_id,
                        content=f"Error: {str(result)}",
                        metadata=MessageMetadata(model_id=model_id),
                    )
                )
            else:
                responses.append(result)

        return responses


# Singleton instance
llm_router = LLMRouter()
