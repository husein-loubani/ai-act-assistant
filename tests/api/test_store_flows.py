"""Random sequences of the steps a browser and its user can take, checked against a simple model."""

from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

from ai_act_assistant.api.store import ConversationGoneError, ConversationStore

LIFETIME, LIMIT = 100, 3
TURNS = st.sampled_from(["t1", "t2", "t3"])


class Browser(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.now = 0.0
        self.store = ConversationStore(clock=lambda: self.now, lifetime_s=LIFETIME, limit=LIMIT)
        # What should be known: when each conversation was used, and which turns were answered.
        # Ids are random, so choices go by position; sorting them would make a failure
        # impossible to repeat.
        self.used: dict[str, float] = {}
        self.answered: dict[str, set[str]] = {}
        self.runs: dict[tuple[str, str], int] = {}

    def forget(self):
        alive = {key: at for key, at in self.used.items() if at >= self.now - LIFETIME}
        newest = sorted(alive, key=alive.get, reverse=True)[:LIMIT]
        self.used = {key: alive[key] for key in newest}

    def tick(self):
        """Every step takes a moment, so no two conversations were used at the same time."""
        self.now += 1

    @rule()
    def create(self):
        self.tick()
        conversation = self.store.create()
        self.used[conversation.id] = self.now
        self.answered[conversation.id] = set()
        self.forget()

    @rule(seconds=st.integers(1, 2 * LIFETIME))
    def wait(self, seconds):
        self.now += seconds

    @precondition(lambda self: self.answered)
    @rule(data=st.data(), turn=TURNS, fails=st.booleans())
    def send(self, data, turn, fails):
        self.tick()
        key = data.draw(st.sampled_from(list(self.answered)))
        self.forget()
        if key not in self.used:
            try:
                self.store.get(key)
            except ConversationGoneError:
                return
            raise AssertionError("A forgotten conversation came back.")
        conversation = self.store.get(key)
        self.used[key] = self.now

        def work():
            self.runs[key, turn] = self.runs.get((key, turn), 0) + 1
            yield turn
            if fails:
                raise RuntimeError

        before = self.runs.get((key, turn), 0)
        events = list(conversation.start(turn, work).read())
        assert events == [turn]
        paid_again = self.runs.get((key, turn), 0) - before
        assert paid_again == (0 if turn in self.answered[key] else 1)
        if not fails:
            self.answered[key].add(turn)

    @precondition(lambda self: self.used)
    @rule(data=st.data())
    def remove(self, data):
        key = data.draw(st.sampled_from(list(self.used)))
        self.store.remove(key)
        del self.used[key]

    @invariant()
    def never_more_than_the_limit(self):
        assert len(self.store._conversations) <= LIMIT


TestBrowser = Browser.TestCase
TestBrowser.settings = settings(max_examples=60, stateful_step_count=25, deadline=None)
