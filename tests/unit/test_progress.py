"""The rules for what's weak, what comes back, and what goes in a quiz."""

from datetime import UTC, datetime, timedelta

import pytest

from khanya.progress import Record, pick_interview, pick_quiz, score, topic_states, weakest

NOW = datetime(2027, 1, 20, 9, tzinfo=UTC)


def record(cid, latest, days_ago, streak=0):
    return Record(cid, latest, NOW - timedelta(days=days_ago), streak)


def done(*records):
    return {r.challenge_id: r for r in records}


@pytest.mark.parametrize(
    ("fraction", "hints", "revealed", "expected"),
    [
        (1, 0, False, 1),
        (1, 2, False, 0.5),
        (0.5, 1, False, 0.375),
        (1, 4, False, 0),
        (1, 9, False, 0),
        (1, 0, True, 0),
        (7, 0, False, 1),
    ],
)
def test_score(fraction, hints, revealed, expected):
    assert score(fraction, hints, revealed) == expected


@pytest.mark.parametrize(("streak", "days"), [(1, 1), (2, 3), (3, 7), (4, 21), (5, 60), (9, 60)])
def test_gaps_grow_each_time_it_is_answered_well(streak, days):
    assert record("py-1", 1, 0, streak).review_on == NOW + timedelta(days=days)


def test_missed_questions_come_first_then_due_then_new():
    picked = pick_quiz(done(record("py-1", 1, 5, 1), record("py-2", 0, 2), record("py-4", 1, 1, 4)), {"python"}, NOW)
    order = [p["challenge_id"] for p in picked]
    assert order[:2] == ["py-2", "py-1"]
    assert "py-4" not in order  # answered well yesterday, so it can wait
    assert "hard on 18 Jan" in picked[0]["reason"] and "Did it stick?" in picked[1]["reason"]


def test_new_questions_favour_weak_topics():
    picked = pick_quiz(done(record("jv-3", 0, 1)), {"java"}, NOW)
    assert [p["challenge_id"] for p in picked[:2]] == ["jv-3", "jv-6"]
    assert "collections and streams needs work" in picked[1]["reason"]


def test_a_quiz_mixes_topics_and_never_repeats():
    picked = [p["challenge_id"] for p in pick_quiz({}, {"python", "java"}, NOW)]
    assert len(picked) == len(set(picked)) == 5


def test_a_quiz_only_uses_your_courses():
    assert all(p["challenge_id"].startswith(("sp-",)) for p in pick_quiz({}, {"spring"}, NOW))
    assert pick_quiz({}, set(), NOW) == []


def test_weakest_leaves_out_what_is_untried_or_solid():
    states = topic_states(done(record("py-1", 1, 1, 1), record("py-2", 0.25, 1)), {"python"})
    assert {s.topic.id: s.word for s in states} == {
        "py-functions": "Solid",
        "py-collections": "Needs work",
        "py-algorithms": "Not tried yet",
    }
    assert [s.topic.id for s in weakest(states)] == ["py-collections"]


def test_interviews_differ_from_one_to_the_next():
    assert len({tuple(i["challenge_id"] for i in pick_interview("python")) for _ in range(30)}) > 1
