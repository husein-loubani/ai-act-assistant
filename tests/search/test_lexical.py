from ai_act_assistant.search.lexical import LexicalIndex, words


def test_a_reference_stays_one_word_and_its_article_another():
    assert words("Article 6(1)(a) and practices") == ["article", "6(1)(a)", "6", "and", "practice"]


def test_the_text_with_the_rare_word_comes_first():
    index = LexicalIndex(
        ["a", "b", "c"], ["systems for all", "systems for biometric use", "systems in general"]
    )

    assert index.search("biometric systems", 2)[0] == "b"


def test_texts_without_any_word_of_the_question_are_left_out():
    index = LexicalIndex(["a", "b", "c"], ["one thing", "another thing", "fines"])

    assert index.search("fines", 3) == ["c"]
    assert index.search("zebra", 3) == []


def test_only_allowed_passages_are_returned():
    index = LexicalIndex(["a", "b", "c"], ["fines one", "fines two", "else"])

    assert index.search("fines", 3, allowed={"b"}) == ["b"]
