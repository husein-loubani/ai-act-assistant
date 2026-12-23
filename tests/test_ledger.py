from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from functools import partial

import pytest

from ai_act_assistant.ledger import BudgetError, SpendLedger


def test_the_ledger_adds_what_each_payer_spent(tmp_path):
    ledger = SpendLedger(tmp_path / "ledger.jsonl")
    ledger.record("a", 0.25, byok=True, at=1)
    ledger.record("b", 0.50, byok=True, at=5)
    ledger.record("c", 0.10, byok=False, at=5)

    again = SpendLedger(tmp_path / "ledger.jsonl")

    assert again.spent(byok=True) == pytest.approx(0.75)
    assert again.spent(byok=True, since=2) == pytest.approx(0.50)
    assert again.spent(byok=False) == pytest.approx(0.10)


def test_a_used_up_budget_stops_only_its_own_payer():
    ledger = SpendLedger(limits={True: 1.0, False: 0.2})
    ledger.record("a", 0.2, byok=False)

    ledger.check(byok=True)
    with pytest.raises(BudgetError, match=r"OpenRouter spending limit of \$0\.20"):
        ledger.check(byok=False)


def test_a_receipt_collects_the_calls_of_one_turn_from_every_thread():
    ledger = SpendLedger()
    ledger.record("a", 1.0, byok=True)

    with ledger.receipt() as receipt:
        ledger.record("a", 0.25, byok=True)
        context = copy_context()
        with ThreadPoolExecutor() as pool:
            pool.submit(context.run, partial(ledger.record, "b", 0.5, byok=False)).result()
    ledger.record("a", 2.0, byok=True)

    assert [entry["model_id"] for entry in receipt.entries] == ["a", "b"]
    assert receipt.cost_usd == 0.75
