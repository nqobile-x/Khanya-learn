"""Class work from start to end: written, published, done, marked, handed back, and seen by the right people only."""

import csv
import io
import re
from datetime import timedelta

import pytest
from sqlalchemy import select

from khanya.models import Class, Coursework, Submission
from khanya.progress import today

LESSON = {
    "title": "Loops in `for`",
    "goal": "repeat work",
    "idea": "A loop repeats.\n\nIt stops when the list ends.",
    "points": "Indent the body\nUse a clear name",
    "watch": "Don't change the list inside the loop.",
    "track": "python",
    "starter": "for n in range(3):\n    print(n)",
}
QUIZ = {
    "title": "Loop check",
    "q0": "What does `range(3)` give?",
    "q0-0": "0, 1, 2",
    "q0-1": "1, 2, 3",
    "q0-answer": "0",
    "q0-why": "It starts at zero.",
    "q2": "Which word starts a loop?",
    "q2-1": "for",
    "q2-3": "def",
    "q2-answer": "1",
}
TASK = {"title": "Write a letter", "instructions": "Tell a friend about your day.", "starter": "Dear", "out_of": "20"}
DATA = {"lesson": LESSON, "quiz": QUIZ, "assignment": TASK}


@pytest.fixture
def group(person, db):
    teacher, learner = person("facilitator"), person()
    address = teacher.post("/classes", data={"name": "Saturday coders"}).headers["location"]
    learner.post("/classes/join", data={"code": db.scalar(select(Class.join_code))})
    return teacher, learner, address


def write(teacher, address, kind, then="publish", **changes) -> str:
    reply = teacher.post(f"{address}/new/{kind}", data=DATA[kind] | {"then": then} | changes)
    assert reply.status_code == 303, reply.text
    return reply.headers["location"]


def test_a_draft_is_hidden_until_it_is_published(group):
    teacher, learner, address = group
    work = write(teacher, address, "lesson", then="save")
    assert "Draft, only you can see it" in teacher.get(work).text
    assert learner.get(work).status_code == 404
    assert learner.post(f"{work}/done", data={"done": "yes"}).status_code == 404
    assert "Loops in" not in learner.get(address).text + learner.get("/").text
    teacher.post(f"{work}/publish", data={"show": "yes"})
    assert "It stops when the list ends." in learner.get(work).text
    teacher.post(f"{work}/publish", data={"show": "no"})
    assert learner.get(work).status_code == 404


def test_a_finished_lesson_lights_its_window(group):
    teacher, learner, address = group
    work = write(teacher, address, "lesson", due_on=(today() + timedelta(days=1)).isoformat())
    assert "Lesson 1, Loops in `for`: not started" in learner.get("/").text and "Tomorrow" in learner.get("/").text
    learner.post(f"{work}/done", data={"done": "yes"})
    home = learner.get("/").text
    assert "Lesson 1, Loops in `for`: done" in home and "Tomorrow" not in home
    assert "lit 1 of 1 windows" in learner.get(address).text
    learner.post(f"{work}/done", data={"done": "no"})
    assert "not started" in learner.get("/").text


def test_a_quiz_marks_itself_once_and_then_explains(group, db):
    teacher, learner, address = group
    work = write(teacher, address, "quiz")
    before = learner.get(work).text
    assert "It starts at zero." not in before and "checked" not in before
    short = learner.post(f"{work}/hand-in", data={"q0": "0"})
    assert short.status_code == 422 and "1 question still needs an answer" in short.text and "checked" in short.text
    assert db.scalar(select(Submission)) is None
    learner.post(f"{work}/hand-in", data={"q0": "0", "q1": "1"})
    after = learner.get(work).text
    assert "1 of 2" in after and "It starts at zero." in after and "The answer is <b>for</b>" in after
    assert learner.post(f"{work}/hand-in", data={"q0": "0", "q1": "0"}).status_code == 409
    assert "1 of 2" in teacher.get(address).text


@pytest.mark.parametrize("value", ["2", "-1", "٣", "00", "x", ""])
def test_answers_that_are_not_on_the_list_are_refused(group, value):
    teacher, learner, address = group
    work = write(teacher, address, "quiz")
    assert learner.post(f"{work}/hand-in", data={"q0": value, "q1": "0"}).status_code == 422


def test_an_assignment_goes_back_and_forth_until_it_is_marked(group):
    teacher, learner, address = group
    work = write(teacher, address, "assignment")
    assert learner.post(f"{work}/hand-in", data={"text": " Dear "}).status_code == 422  # only the starter
    learner.post(f"{work}/hand-in", data={"text": "Dear Sam, <b>hello</b>"})
    learner.post(f"{work}/hand-in", data={"text": "Dear Sam, <b>hello again</b>"})  # allowed until it's marked
    desk = f"{work}/learners/{learner.user_id}"
    assert desk in teacher.get(address).text and "1 to mark" in teacher.get("/classes").text
    assert "&lt;b&gt;hello again&lt;/b&gt;" in teacher.get(desk).text

    assert teacher.post(desk, data={"then": "return", "feedback": " "}).status_code == 422
    teacher.post(desk, data={"then": "return", "feedback": "Add an ending."})
    assert "To do again" in learner.get("/").text and "Add an ending." in learner.get(work).text
    assert "Waiting for you to mark" not in teacher.get(address).text

    learner.post(f"{work}/hand-in", data={"text": "Dear Sam, bye"})
    for bad in ("21", "-1", "ten", "٣", ""):
        reply = teacher.post(desk, data={"then": "mark", "points": bad, "feedback": "Lovely."})
        assert reply.status_code == 422 and "Lovely." in reply.text, bad
    teacher.post(desk, data={"then": "mark", "points": "17", "feedback": "Lovely."})
    page = learner.get(work).text
    assert "17 of 20" in page and "Lovely." in page
    assert learner.post(f"{work}/hand-in", data={"text": "changed"}).status_code == 409


def test_a_mark_never_lands_on_a_version_nobody_read(group, db):
    teacher, learner, address = group
    work = write(teacher, address, "assignment")
    desk = f"{work}/learners/{learner.user_id}"
    learner.post(f"{work}/hand-in", data={"text": "first"})
    read = re.search(r'name="read" value="([^"]+)"', teacher.get(desk).text).group(1)
    learner.post(f"{work}/hand-in", data={"text": "second"})
    late = teacher.post(desk, data={"then": "mark", "points": "20", "feedback": "Great", "read": read})
    assert late.status_code == 422 and "newer version" in late.text and "second" in late.text and "Great" in late.text
    assert db.scalar(select(Submission)).marked_at is None
    read = re.search(r'name="read" value="([^"]+)"', late.text).group(1)
    assert teacher.post(desk, data={"then": "mark", "points": "20", "feedback": "Great", "read": read}).status_code == 303


def test_only_the_class_and_its_facilitator_get_in(group, person):
    teacher, learner, address = group
    outsider, stranger = person(), person("facilitator")
    works = [write(teacher, address, kind) for kind in DATA]
    learner.post(f"{works[2]}/hand-in", data={"text": "private words"})
    for work in works:
        for who in (outsider, stranger):
            assert who.get(work).status_code == 404
            assert who.post(f"{work}/hand-in", data={"text": "x", "q0": "0", "q1": "0"}).status_code == 404
            assert who.post(f"{work}/done", data={"done": "yes"}).status_code == 404
        for who in (outsider, stranger, learner):
            desk = f"{work}/learners/{learner.user_id}"
            assert who.get(f"{work}/edit").status_code == 404 and who.get(desk).status_code == 404
            for path, data in [
                (f"{work}/edit", TASK),
                (f"{work}/publish", {"show": "no"}),
                (f"{work}/move", {"to": "up"}),
                (f"{work}/copy", {"class_id": address.split("/")[-1]}),
                (f"{work}/delete", {}),
                (desk, {"then": "mark", "points": "20", "feedback": "mine"}),
            ]:
                assert who.post(path, data=data).status_code == 404, path
    for who in (outsider, stranger, learner):
        assert who.get(f"{address}/marks.csv").status_code == 404
        assert who.get(f"{address}/new/quiz").status_code == 404
        assert who.post(f"{address}/new/quiz", data=QUIZ).status_code == 404
    assert outsider.get(address).status_code == 404


def test_a_facilitator_cannot_copy_into_someone_elses_class(group, person, db):
    teacher, _, address = group
    work = write(teacher, address, "lesson")
    other = person("facilitator").post("/classes", data={"name": "Theirs"}).headers["location"].split("/")[-1]
    assert teacher.post(f"{work}/copy", data={"class_id": other}).status_code == 404
    second = teacher.post("/classes", data={"name": "Monday"}).headers["location"].split("/")[-1]
    copy = teacher.post(f"{work}/copy", data={"class_id": second}).headers["location"]
    assert "Draft" in teacher.get(copy.removesuffix("/edit")).text
    assert len(db.scalars(select(Coursework)).all()) == 2


def test_leaving_the_class_closes_the_facilitators_view_of_the_work(group, db):
    teacher, learner, address = group
    teacher.post("/classes", data={"name": "Another of theirs"})  # being in this one must not keep the door open
    learner.post("/classes/join", data={"code": db.scalar(select(Class.join_code).where(Class.name == "Another of theirs"))})
    work = write(teacher, address, "assignment")
    learner.post(f"{work}/hand-in", data={"text": "private words"})
    learner.post(f"{address}/leave")
    desk = f"{work}/learners/{learner.user_id}"
    assert teacher.get(desk).status_code == 404 and learner.username not in teacher.get(address).text
    assert learner.username not in teacher.get(f"{address}/marks.csv").text
    assert learner.get(work).status_code == 404


def test_quiz_questions_cannot_change_once_answered_but_the_title_can(group):
    teacher, learner, address = group
    work = write(teacher, address, "quiz")
    learner.post(f"{work}/hand-in", data={"q0": "0", "q1": "0"})
    compact = QUIZ | {"title": "Loop check 2"}
    assert teacher.post(f"{work}/edit", data=compact | {"q0-answer": "1"}).status_code == 422
    assert teacher.post(f"{work}/edit", data=compact).status_code == 303
    assert "Loop check 2" in learner.get(work).text


@pytest.mark.parametrize(
    "kind, change, words",
    [
        ("lesson", {"title": "  "}, "Give it a title."),
        ("lesson", {"points": "\n \n"}, "Write at least one point."),
        ("lesson", {"goal": "x" * 301}, "Keep this under 300 characters."),
        ("lesson", {"due_on": "2020-01-01"}, "Pick a date from today"),
        ("lesson", {"due_on": "soon"}, "Pick a date, or leave it empty."),
        ("quiz", {"q0-answer": "3"}, "Mark which answer is right."),
        ("quiz", {"q0-answer": ""}, "Mark which answer is right."),
        ("quiz", {"q0-1": ""}, "Give at least two answers"),
        ("quiz", {"q0-1": "0, 1, 2"}, "Two of these answers are the same."),
        ("quiz", {"q0": ""}, "Write the question."),
        ("assignment", {"out_of": "0"}, "whole number from 1 to 100"),
        ("assignment", {"instructions": ""}, "Say what learners must do."),
    ],
)
def test_mistakes_are_explained_and_nothing_typed_is_lost(group, db, kind, change, words):
    teacher, _, address = group
    reply = teacher.post(f"{address}/new/{kind}", data=DATA[kind] | {"then": "publish"} | change)
    assert reply.status_code == 422 and words in reply.text
    kept = {"lesson": "Indent the body", "quiz": "Which word starts a loop?", "assignment": "Write a letter"}[kind]
    assert kept in reply.text or "points" in change
    assert db.scalar(select(Coursework)) is None


def test_more_questions_can_be_added_without_losing_any(group):
    teacher, _, address = group
    reply = teacher.post(f"{address}/new/quiz", data=QUIZ | {"then": "more"})
    assert reply.status_code == 200 and "Which word starts a loop?" in reply.text and "Question 5" in reply.text


def test_what_a_facilitator_writes_is_only_ever_text(group):
    teacher, learner, address = group
    nasty = "<script>alert(1)</script> `<img src=x>`"
    lesson = write(teacher, address, "lesson", idea=nasty, title=nasty, watch=nasty, starter="</textarea><script>x</script>")
    quiz = write(teacher, address, "quiz", q0=nasty, **{"q0-0": nasty, "q0-why": nasty})
    task = write(teacher, address, "assignment", instructions=nasty)
    learner.post(f"{quiz}/hand-in", data={"q0": "0", "q1": "0"})
    for page in (lesson, quiz, task, f"{quiz}/edit", address, "/"):
        text = teacher.get(page).text + (learner.get(page).text if "edit" not in page else "")
        assert "<script>alert" not in text and "<img src=x" not in text and "<script>x" not in text, page


def test_pieces_move_and_delete(group, db):
    teacher, learner, address = group
    first, second = write(teacher, address, "lesson"), write(teacher, address, "assignment")
    teacher.post(f"{second}/move", data={"to": "up"})
    teacher.post(f"{second}/move", data={"to": "up"})  # already first: nothing happens
    page = learner.get(address).text
    assert page.index("Write a letter") < page.index("Loops in")
    learner.post(f"{second}/hand-in", data={"text": "hello"})
    teacher.post(f"{second}/delete")
    assert teacher.get(second).status_code == 404 and db.scalar(select(Submission)) is None
    assert learner.get(first).status_code == 200


def test_the_marks_file_cannot_run_formulas(group, db):
    teacher, learner, address = group
    learner.post("/account/settings", data={"display_name": "=HYPERLINK(1)", "level": "beginner"})
    work = write(teacher, address, "quiz", title="+cmd")
    learner.post(f"{work}/hand-in", data={"q0": "0", "q1": "0"})
    reply = teacher.get(f"{address}/marks.csv")
    head, row = csv.reader(io.StringIO(reply.text.removeprefix("\ufeff")))
    assert head[2] == "'+cmd (quiz)" and row == ["'=HYPERLINK(1)", learner.username, "2 of 2"]


def test_class_work_is_in_the_download_and_goes_with_the_account(group, db):
    teacher, learner, address = group
    work = write(teacher, address, "assignment")
    learner.post(f"{work}/hand-in", data={"text": "my own words"})
    mine = learner.get("/account/export").json()["class_work"]
    assert mine[0]["answer"] == {"text": "my own words"} and mine[0]["title"] == "Write a letter"
    assert teacher.get("/account/export").json()["work_you_wrote"][0]["title"] == "Write a letter"
    learner.post("/account/delete", data={"current": "maize tractor violin"})
    assert db.scalar(select(Submission)) is None


def test_the_tutor_knows_a_class_lesson_but_only_for_its_class(group, person):
    teacher, learner, address = group
    lesson = write(teacher, address, "lesson").split("/")[-1]
    ask = {"track": "python", "mode": "teach", "lesson_id": lesson}
    assert "Loops in" in learner.post("/tutor", json=ask).text
    assert person().post("/tutor", json=ask).status_code == 404


def test_handing_in_twice_at_once_keeps_one(group, db, monkeypatch):
    from khanya import coursework
    from khanya import db as database

    teacher, learner, address = group
    work = write(teacher, address, "assignment")
    real = coursework._commit_once

    def someone_was_faster(session):
        with database.new_session() as other:
            other.add(Submission(coursework_id=work.split("/")[-1], user_id=learner.user_id, answer={"text": "first"}))
            other.commit()
        real(session)

    monkeypatch.setattr(coursework, "_commit_once", someone_was_faster)
    assert learner.post(f"{work}/hand-in", data={"text": "second"}).status_code == 303
    assert db.scalar(select(Submission)).answer == {"text": "first"}
