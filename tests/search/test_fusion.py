from hypothesis import given
from hypothesis import strategies as st

from ai_act_assistant.search.fusion import fuse

rankings = st.lists(st.lists(st.sampled_from("abcdef"), unique=True), max_size=4)


def test_a_passage_two_lists_agree_on_beats_the_first_of_one_list():
    assert fuse([["a", "b"], ["c", "b"]]) == ["b", "a", "c"]


def test_one_list_keeps_its_order():
    assert fuse([["c", "a", "b"]]) == ["c", "a", "b"]


@given(rankings)
def test_fusion_neither_loses_nor_doubles_a_passage(lists):
    fused = fuse(lists)

    assert len(fused) == len(set(fused))
    assert set(fused) == {item for ranking in lists for item in ranking}
