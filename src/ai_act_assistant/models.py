"""Chat models through LangChain and OpenRouter, with every price written into the ledger."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult
from langchain_openrouter import ChatOpenRouter

from ai_act_assistant import config
from ai_act_assistant.ledger import SpendLedger


def on_own_key(model_id: str) -> bool:
    """Claude models are billed to the user's Anthropic key, stored at OpenRouter.

    With zero retention they run at another provider, which that key does not pay.
    """
    elsewhere = os.environ.get(config.CLAUDE_ZERO_RETENTION_ENV) == "1"
    return model_id.startswith(config.OWN_KEY_PREFIX) and not elsewhere


def price_of(metadata: Mapping[str, Any]) -> tuple[float, bool]:
    """What a call cost, and whether the user's own key paid for it.

    For a call on the user's own key OpenRouter reports a cost of 0 and puts the price of
    the provider into the details.
    """
    cost = metadata.get("cost") or 0.0
    provider = (metadata.get("cost_details") or {}).get("upstream_inference_cost") or 0.0
    return (provider, True) if not cost and provider else (cost, False)


class SpendCallback(BaseCallbackHandler):
    # Without this LangChain logs an error of the callback and sends the call anyway.
    raise_error = True

    def __init__(self, model_id: str, ledger: SpendLedger) -> None:
        self.model_id = model_id
        self.ledger = ledger

    def on_chat_model_start(self, serialized: dict, messages: list, **kwargs: Any) -> None:
        self.ledger.check(byok=on_own_key(self.model_id))

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        for generation in response.generations[0]:
            message = generation.message
            cost, byok = price_of(message.response_metadata)
            self.ledger.record(self.model_id, cost, byok=byok, usage=message.usage_metadata)


def build_chat_model(
    model_id: str,
    ledger: SpendLedger,
    *,
    max_tokens: int,
    effort: str = config.LOW_EFFORT,
    public: bool = False,
) -> ChatOpenRouter:
    """A chat model at a provider that keeps nothing, except Claude on the user's own key.

    `public` is for test texts that anyone may read: every provider that does not train on
    them will do.
    """
    keeps = public or on_own_key(model_id)
    return ChatOpenRouter(
        model=model_id,
        max_tokens=max_tokens,
        max_retries=config.CHAT_RETRIES,
        request_timeout=config.CHAT_TIMEOUT_MS,
        reasoning={"effort": effort},
        openrouter_provider=dict(config.PROVIDER_PREFERENCES if keeps else config.ZERO_RETENTION),
        callbacks=[SpendCallback(model_id, ledger)],
    )
