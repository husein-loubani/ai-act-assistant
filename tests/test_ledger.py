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
    with pytest.raises(BudgetError, match=r"\$0\.20"):
        ledger.check(byok=False)
