import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from ai_act_assistant import config
from ai_act_assistant.ledger import BudgetError, SpendLedger
from ai_act_assistant.models import SpendCallback, build_chat_model, price_of

CLAUDE = "anthropic/claude-haiku-5.5"


def result(**metadata) -> LLMResult:
    message = AIMessage("hello", response_metadata=metadata)
    return LLMResult(generations=[[ChatGeneration(message=message)]])


def test_a_call_on_the_users_own_key_has_its_price_in_the_details():
    metadata = {"cost": 0, "cost_details": {"upstream_inference_cost": 0.004}}

    assert price_of(metadata) == (0.004, True)


def test_a_call_paid_from_the_balance():
    metadata = {"cost": 0.002, "cost_details": {"upstream_inference_cost": 0.0019}}

    assert price_of(metadata) == (0.002, False)


def test_every_call_is_written_into_the_ledger():
    ledger = SpendLedger()
    callback = SpendCallback(CLAUDE, ledger)

    callback.on_llm_end(result(cost=0, cost_details={"upstream_inference_cost": 0.004}))

    assert ledger.spent(byok=True) == 0.004


def test_a_reached_limit_stops_the_call_before_it_is_sent():
    ledger = SpendLedger(limits={True: 1.0})
    ledger.record(CLAUDE, 1.0, byok=True)
    callback = SpendCallback(CLAUDE, ledger)

    # LangChain swallows the errors of a callback unless it asks for them to be raised.
    assert callback.raise_error
    with pytest.raises(BudgetError):
        callback.on_chat_model_start({}, [[]])


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv(config.OPENROUTER_KEY_ENV, "test")
    monkeypatch.delenv(config.CLAUDE_ZERO_RETENTION_ENV, raising=False)


def test_a_model_paid_from_the_balance_runs_only_where_nothing_is_kept(key):
    model = build_chat_model(config.FALLBACK_MODEL, SpendLedger(), max_tokens=100)

    assert model.openrouter_provider == {"data_collection": "deny", "zdr": True}
    assert any(isinstance(item, SpendCallback) for item in model.callbacks)


def test_claude_stays_on_the_users_own_key(key):
    model = build_chat_model(CLAUDE, SpendLedger(), max_tokens=100)

    # Zero retention would move the call, and its bill, to another provider of Claude.
    assert model.openrouter_provider == {"data_collection": "deny"}


def test_claude_with_zero_retention_is_paid_from_the_balance(key, monkeypatch):
    monkeypatch.setenv(config.CLAUDE_ZERO_RETENTION_ENV, "1")
    ledger = SpendLedger(limits={False: 1.0})
    ledger.record("other", 1.0, byok=False)

    model = build_chat_model(CLAUDE, ledger, max_tokens=100)

    assert model.openrouter_provider == {"data_collection": "deny", "zdr": True}
    with pytest.raises(BudgetError):
        SpendCallback(CLAUDE, ledger).on_chat_model_start({}, [[]])


def test_public_test_texts_may_go_to_a_provider_without_zero_retention(key):
    model = build_chat_model("google/x", SpendLedger(), max_tokens=100, public=True)

    assert model.openrouter_provider == {"data_collection": "deny"}
