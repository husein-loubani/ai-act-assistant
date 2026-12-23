import pytest

from ai_act_assistant.evaluation.intervals import mean_interval, share_interval


def test_the_share_interval_matches_the_published_example():
    # Newcombe (1998), table I: 81 of 263 with the Wilson score method.
    assert share_interval(81, 263) == pytest.approx((0.2553, 0.3662), abs=1e-4)


def test_a_perfect_share_still_has_a_lower_limit():
    low, high = share_interval(10, 10)

    assert low < 0.8
    assert high == pytest.approx(1)


def test_the_mean_lies_in_its_interval_and_the_result_is_repeatable():
    values = [0, 0, 1, 1, 1, 1, 0.5, 1]
    low, high = mean_interval(values)

    assert low < sum(values) / len(values) < high
    assert mean_interval(values) == (low, high)


def test_equal_values_have_no_spread():
    assert mean_interval([1, 1, 1]) == (1, 1)
