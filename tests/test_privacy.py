import pytest

from ai_act_assistant.privacy import mask_personal_data


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("Write to anna.berg@example.com please", "Write to [email] please"),
        ("Call +33 6 12 34 56 78 today", "Call [phone] today"),
        ("Pay to DE89 3704 0044 0532 0130 00 now", "Pay to [account number] now"),
        ("Card 4111 1111 1111 1111 expired", "Card [card number] expired"),
    ],
)
def test_personal_data_is_replaced(text, masked):
    assert mask_personal_data(text) == masked


@pytest.mark.parametrize(
    "text",
    [
        "Does Article 6(1) of Regulation (EU) 2024/1689 apply from 2 August 2026?",
        "Our turnover was EUR 35 000 000 and the model used 10^25 FLOP.",
        "Compare 2016/679, 2018/1725 and 2020/1828.",
        "",
    ],
)
def test_the_numbers_of_the_law_stay(text):
    assert mask_personal_data(text) == text
