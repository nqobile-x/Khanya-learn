"""Lessons, practice, quizzes, interviews and due dates."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from khanya.catalog import CHALLENGE
from khanya.models import Attempt, Deadline, LessonProgress, PracticeSet, now
from khanya.progress import today


def answer(client, challenge_id, **more):
    return client.post("/practice/attempts", json={"challenge_id": challenge_id} | more)


def test_a_lesson_window_goes_from_dark_to_half_to_lit(person):
    learner = person(tracks=("python",))
    assert "Lesson 1, Functions and control flow: not started" in learner.get("/").text
    learner.get("/lessons/python-1")
    assert "Lesson 1, Functions and control flow: started" in learner.get("/").text
    learner.post("/lessons/python-1/done", data={"done": "yes"})
    assert "Lesson 1, Functions and control flow: done" in learner.get("/").text
    learner.post("/lessons/python-1/done", data={"done": "no"})
    assert "Lesson 1, Functions and control flow: started" in learner.get("/").text


def test_own_due_dates_show_up_and_clear_when_done(person):
    learner = person()
    learner.post("/deadlines", data={"item_id": "python-2", "due_on": today().isoformat()})
    assert "Today" in learner.get("/").text
    learner.post("/deadlines", data={"item_id": "python-2", "due_on": (today() + timedelta(days=30)).isoformat()})
    page = learner.get("/").text
    assert "Nothing is due" in page and "1 more after that" in page
    learner.post("/lessons/python-2/done", data={"done": "yes"})
    assert "more after that" not in learner.get("/").text


@pytest.mark.parametrize("days", [-1, 400])
def test_due_dates_must_make_sense(person, days):
    assert (
        person()
        .post("/deadlines", data={"item_id": "python-2", "due_on": (today() + timedelta(days=days)).isoformat()})
        .status_code
        == 422
    )


def test_you_cannot_touch_someone_elses_due_date_or_quiz(person, db):
    one, two = person(tracks=("python",)), person()
    one.post("/deadlines", data={"item_id": "python-2", "due_on": today().isoformat()})
    deadline = db.scalar(select(Deadline.id))
    quiz = one.post("/quiz").headers["location"]
    assert two.post(f"/deadlines/{deadline}/remove").status_code == 404
    assert two.get(quiz).status_code == 404
    assert two.post(f"{quiz}/finish").status_code == 404
    first = db.scalar(select(PracticeSet)).items[0]["challenge_id"]
    assert answer(two, first, set_id=quiz.split("/")[-1], choice=0, tests_passed=1, tests_total=1, code="x").status_code == 404
    assert one.get(quiz).status_code == 200


def test_multiple_choice_is_graded_on_the_server(person, db):
    learner = person()
    right = CHALLENGE["py-9"]["answer"]
    assert answer(learner, "py-9", choice=right).json()["passed"] is True
    wrong = answer(learner, "py-9", choice=(right + 1) % 3, hints=1).json()
    assert wrong["passed"] is False and wrong["explanation"]
    assert [a.score for a in db.scalars(select(Attempt).order_by(Attempt.created_at))] == [1.0, 0.0]


def test_hints_take_a_quarter_each(person):
    learner = person()
    assert answer(learner, "py-1", tests_passed=4, tests_total=4, hints=1).json()["saved_score"] == 0.75


def test_java_is_checked_but_never_run_and_the_untouched_starter_scores_nothing(person):
    learner = person()
    item = CHALLENGE["jv-4"]
    assert answer(learner, "jv-4", code=item["solution"]).json()["passed"] is True
    untouched = answer(learner, "jv-4", code=item["starter"]).json()
    assert untouched["passed"] is False and untouched["saved_score"] == 0


@pytest.mark.parametrize(
    "body",
    [
        {"challenge_id": "py-9"},
        {"challenge_id": "py-9", "choice": 8},
        {"challenge_id": "jv-4", "code": "  "},
        {"challenge_id": "py-1"},
        {"challenge_id": "py-1", "tests_passed": 5, "tests_total": 4},
        {"challenge_id": "jv-4", "code": "x" * 10_001},
        {"challenge_id": "py-9", "choice": -1},
    ],
)
def test_answers_that_make_no_sense_are_refused(person, db, body):
    reply = person().post("/practice/attempts", json=body)
    assert reply.status_code == 422
    assert isinstance(reply.json()["detail"], str)
    assert db.scalar(select(Attempt)) is None


def test_learner_code_is_never_stored(person, db):
    learner = person()
    answer(learner, "jv-4", code="class Secret { int marker918273; }")
    from khanya.db import engine
    from khanya.models import Base

    with engine().connect() as connection:
        for table in Base.metadata.sorted_tables:
            assert "marker918273" not in str(connection.execute(select(table)).all())


def test_looking_at_the_solution_counts_as_a_miss_unless_already_solved(person, db):
    learner = person()
    assert "def two_sum" in learner.post("/practice/solution", json={"challenge_id": "py-2"}).json()["solution"]
    answer(learner, "py-1", tests_passed=4, tests_total=4)
    learner.post("/practice/solution", json={"challenge_id": "py-1"})
    assert [(a.challenge_id, a.revealed) for a in db.scalars(select(Attempt).order_by(Attempt.created_at))] == [
        ("py-2", True),
        ("py-1", False),
    ]


def test_home_shows_the_weak_topic_and_the_lesson_to_go_back_to(person):
    learner = person(tracks=("python",))
    answer(learner, "py-9", choice=(CHALLENGE["py-9"]["answer"] + 1) % 3)
    page = learner.get("/").text
    assert "Functions and comparisons" in page and "/lessons/python-1" in page


def test_a_quiz_runs_from_start_to_result(person, db):
    learner = person(tracks=("python",))
    address = learner.post("/quiz").headers["location"]
    quiz = db.scalar(select(PracticeSet))
    assert len(quiz.items) == 5
    for number, item in enumerate(quiz.items, 1):
        page = learner.get(f"{address}?q={number}").text
        assert CHALLENGE[item["challenge_id"]]["title"].replace("'", "&#39;") in page
        assert item["reason"] in page
        kind = CHALLENGE[item["challenge_id"]]["type"]
        more = {"choice": CHALLENGE[item["challenge_id"]]["answer"]} if kind == "mcq" else {"tests_passed": 3, "tests_total": 3}
        assert answer(learner, item["challenge_id"], set_id=quiz.id, **more).status_code == 200
    learner.post(f"{address}/finish")
    page = learner.get(address).text
    assert "Quiz: 100%" in page and "5 of 5 right" in page
    assert (
        answer(learner, quiz.items[0]["challenge_id"], set_id=quiz.id, choice=0, tests_passed=0, tests_total=1).status_code == 409
    )


def test_a_quiz_needs_a_course_first(person):
    assert person().post("/quiz").headers["location"] == "/courses"


@pytest.mark.parametrize("track", ["python", "java", "spring", "datascience"])
def test_interviews_hold_back_answers_until_the_end(person, db, track):
    learner = person()
    address = learner.post("/interview", data={"track": track}).headers["location"]
    interview = db.scalar(select(PracticeSet))
    assert [CHALLENGE[i["challenge_id"]]["difficulty"] for i in interview.items] == ["easy", "easy", "medium", "medium", "hard"]
    for item in interview.items:
        challenge = CHALLENGE[item["challenge_id"]]
        assert learner.post("/practice/solution", json={"challenge_id": challenge["id"]}).status_code == 409
        assert (
            answer(learner, challenge["id"], choice=0, code="x", tests_passed=0, tests_total=1).status_code == 409
        )  # not by the side door either
        if challenge["type"] == "mcq":
            reply = answer(learner, challenge["id"], set_id=interview.id, choice=0).json()
            assert "explanation" not in reply and "correct_index" not in reply
    learner.post(f"{address}/finish")
    assert CHALLENGE[interview.items[0]["challenge_id"]]["title"].replace("'", "&#39;") in learner.get(address).text
    assert learner.post("/practice/solution", json={"challenge_id": interview.items[0]["challenge_id"]}).status_code == 200


def test_the_interview_clock_is_kept_by_the_server(person, db):
    learner = person()
    address = learner.post("/interview", data={"track": "java"}).headers["location"]
    interview = db.scalar(select(PracticeSet))
    interview.ends_at = now() - timedelta(seconds=1)
    db.commit()
    assert answer(learner, interview.items[0]["challenge_id"], set_id=interview.id, choice=0, code="x").status_code == 409
    assert "Mock interview: 0%" in learner.get(address).text


def test_stopping_a_course_keeps_the_progress(person, db):
    learner = person(tracks=("python",))
    learner.get("/lessons/python-1")
    learner.post("/courses/python/stop")
    assert db.scalar(select(LessonProgress)).lesson_id == "python-1"
    assert "Pick a course" in learner.get("/").text
