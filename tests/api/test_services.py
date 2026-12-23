import time
from concurrent.futures import ThreadPoolExecutor

from ai_act_assistant.api import services as module


def test_requests_that_arrive_together_share_one_set_of_services(monkeypatch):
    """A page asks for several things at once. With two stores, a conversation gets lost."""
    built = []

    def slowly(*args, **kwargs):
        time.sleep(0.05)
        built.append(1)
        return object()

    monkeypatch.setattr(module, "Services", slowly)
    monkeypatch.setattr(module.Corpus, "load", lambda path: None)
    monkeypatch.setattr(module, "build_assistant", lambda *args: None)
    module._build.cache_clear()
    try:
        with ThreadPoolExecutor(8) as pool:
            found = {id(item) for item in pool.map(lambda _: module.services(), range(8))}
    finally:
        module._build.cache_clear()

    assert len(built) == len(found) == 1
