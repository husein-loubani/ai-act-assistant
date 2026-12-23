from ai_act_assistant.services import build_searcher


def test_another_way_to_split_the_text_has_an_index_of_its_own(corpus):
    app, fixed = build_searcher(corpus, None), build_searcher(corpus, None, "fixed")

    assert app.index.collection != fixed.index.collection
    assert corpus.version in app.index.collection
