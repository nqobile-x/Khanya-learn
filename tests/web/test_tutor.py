"""The tutor's address: consent, redaction, failure and limits. No test calls a real AI."""

import json

import pytest

from khanya.tutor import engine
from khanya.tutor.resilience import CircuitBreaker


@pytest.fixture
def online(monkeypatch):
    """Pretends the online AI is set up, and records what would have been sent to it."""
    sent = []

    def pretend(messages, model=None):
        sent.append(messages)
        yield from ("Hello ", "**world**")

    monkeypatch.setenv("GROQ_API_KEY", "not-a-real-key")
    monkeypatch.setattr(engine, "stream_tutor", pretend)
    monkeypatch.setattr("khanya.tutor.resilience.llm_breaker", CircuitBreaker())
    return sent


def ask(client, **body):
    reply = client.post("/tutor", json={"track": "python", "mode": "review", "code": "def f(x=[]):\n    return x\n"} | body)
    return reply, [json.loads(line[6:]) for line in reply.text.split("\n\n") if line.startswith("data: ")]


def turn_on(client):
    client.post("/account/settings", data={"display_name": "Tester", "level": "beginner", "online_ai": "on"})


def text(events):
    return "".join(e["text"] for e in events if e["type"] == "token")


def test_nothing_is_sent_out_until_the_learner_turns_it_on(person, online):
    learner = person()
    reply, events = ask(learner)
    assert reply.status_code == 200
    assert online == []
    assert "Built-in guidance" in text(events)
    assert events[0]["type"] == "checks" and "mutable default" in events[0]["items"][0]["message"]
    turn_on(learner)
    _, events = ask(learner)
    assert len(online) == 1
    assert text(events) == "Hello **world**"
    assert events[-1] == {"type": "done"}


def test_personal_details_and_who_you_are_never_reach_the_ai(person, online):
    learner = person()
    turn_on(learner)
    ask(
        learner,
        code="# lwazi@example.com 082 555 0142\nkey = 'gsk_abcdefghijklmnop1234'\n",  # gitleaks:allow - made up
        question="my ID is 9001015009087, is that ok?",
    )
    everything = json.dumps(online)
    for private in ("lwazi@example.com", "082 555 0142", "gsk_abcdefghijklmnop1234", "9001015009087", learner.username):
        assert private not in everything


def test_when_the_ai_fails_you_still_get_help_and_no_internals(person, online, monkeypatch):
    def broken(_messages, model=None):
        raise RuntimeError("secret detail gsk_123")
        yield

    monkeypatch.setattr(engine, "stream_tutor", broken)
    monkeypatch.setattr(engine, "_sleep", lambda _s: None)
    learner = person()
    turn_on(learner)
    reply, events = ask(learner)
    assert "Built-in guidance" in text(events)
    assert "gsk_123" not in reply.text


def test_teaching_a_lesson_works_with_no_ai(person):
    _, events = ask(person(), mode="teach", lesson_id="python-1", code="")
    assert "Functions and control flow" in text(events)


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({"track": "cobol"}, 422),
        ({"mode": "analyse"}, 422),
        ({"code": "  "}, 422),
        ({"mode": "teach"}, 422),
        ({"lesson_id": "java-1"}, 404),
        ({"code": "x" * 10_001}, 422),
        ({"question": "x" * 501}, 422),
    ],
)
def test_requests_that_make_no_sense_are_refused(person, body, status):
    assert ask(person(), **body)[0].status_code == status


def test_visitors_cannot_use_the_tutor(visitor):
    reply, _ = ask(visitor())
    assert reply.status_code == 401
    assert "Sign in" in reply.json()["detail"]


def test_asking_very_fast_is_slowed_down(person):
    learner = person()
    codes = [ask(learner)[0].status_code for _ in range(22)]
    assert codes[:20] == [200] * 20 and codes[-1] == 429
