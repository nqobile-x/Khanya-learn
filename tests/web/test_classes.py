"""Facilitators see the work they set, for the people in their class, and nothing more."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from khanya.models import Class, Deadline, Membership
from khanya.progress import today


@pytest.fixture
def group(person, db):
    teacher, learner = person("facilitator"), person(tracks=("python",))
    address = teacher.post("/classes", data={"name": "Saturday coders"}).headers["location"]
    code = db.scalar(select(Class.join_code))
    learner.post("/classes/join", data={"code": f"{code[:4]}-{code[4:].lower()}"})
    return teacher, learner, address


def test_work_set_for_a_class_reaches_the_learner_and_progress_comes_back(group):
    teacher, learner, address = group
    teacher.post(f"{address}/items", data={"item_id": "python-1", "due_on": (today() + timedelta(days=1)).isoformat()})
    page = learner.get("/").text
    assert "Saturday coders" in page and "Tomorrow" in page
    assert "Not yet" in teacher.get(address).text
    learner.post("/lessons/python-1/done", data={"done": "yes"})
    assert "<span>Done</span>" in teacher.get(address).text


def test_a_facilitator_does_not_see_what_learners_do_on_their_own(group):
    teacher, learner, address = group
    teacher.post(f"{address}/items", data={"item_id": "python-1", "due_on": today().isoformat()})
    learner.post("/lessons/java-3/done", data={"done": "yes"})
    learner.post("/practice/attempts", json={"challenge_id": "py-9", "choice": 0})
    progress = teacher.get(address).text.split("<h2>Set a built-in lesson")[0]
    assert "Exceptions done properly" not in progress and "mutable default" not in progress


def test_learners_cannot_use_any_facilitator_address(group, db):
    teacher, learner, address = group
    teacher.post(f"{address}/items", data={"item_id": "python-1", "due_on": today().isoformat()})
    item = db.scalar(select(Deadline.id))
    page = learner.get(address).text  # their own view of the class, with none of the facilitator's
    assert "Class work" in page and db.scalar(select(Class.join_code))[:4] not in page and learner.username not in page
    for path, data in [
        ("/classes", {"name": "Mine"}),
        (f"{address}/items", {"item_id": "python-2", "due_on": today().isoformat()}),
        (f"{address}/items/{item}/remove", {}),
        (f"{address}/code", {}),
        (f"{address}/delete", {}),
        (f"{address}/members/{learner.user_id}/remove", {}),
    ]:
        assert learner.post(path, data=data).status_code == 404, path
    assert db.scalar(select(Class)) is not None


def test_another_facilitator_cannot_see_or_change_the_class(group, person, db):
    _, learner, address = group
    stranger = person("facilitator")
    assert stranger.get(address).status_code == 404
    for path in ("delete", "code", f"members/{learner.user_id}/remove"):
        assert stranger.post(f"{address}/{path}").status_code == 404
    assert stranger.post(f"{address}/items", data={"item_id": "python-2", "due_on": today().isoformat()}).status_code == 404
    assert db.scalar(select(Membership)) is not None


def test_leaving_or_being_removed_ends_what_the_facilitator_sees(group):
    teacher, learner, address = group
    teacher.post(f"{address}/items", data={"item_id": "python-1", "due_on": today().isoformat()})
    assert learner.username in teacher.get(address).text
    learner.post(f"{address}/leave")
    assert learner.username not in teacher.get(address).text
    assert "Saturday coders" not in learner.get("/").text


def test_guessing_class_codes_is_slowed_down(person):
    learner = person()
    replies = [learner.post("/classes/join", data={"code": f"AAAA-{n:04}"}) for n in range(12)]
    assert replies[0].headers["location"] == "/classes?problem=code"
    assert replies[-1].status_code == 429


def test_a_new_code_stops_the_old_one(group, person, db):
    teacher, _, address = group
    old = db.scalar(select(Class.join_code))
    teacher.post(f"{address}/code")
    late = person()
    assert late.post("/classes/join", data={"code": old}).headers["location"] == "/classes?problem=code"


def test_deleting_a_class_keeps_learner_progress(group, db):
    teacher, learner, address = group
    learner.post("/lessons/python-1/done", data={"done": "yes"})
    teacher.post(f"{address}/items", data={"item_id": "python-2", "due_on": today().isoformat()})
    teacher.post(f"{address}/delete")
    assert db.scalar(select(Deadline)) is None
    assert "Lesson 1, Functions and control flow: done" in learner.get("/").text


@pytest.mark.parametrize("action", ["code", "delete"])
def test_a_class_deleted_in_another_tab_is_not_found_rather_than_an_error(group, monkeypatch, action):
    from khanya import classes
    from khanya import db as database

    teacher, _, address = group
    found = classes._owned

    def deleted_just_after(db, user, class_id):
        owned = found(db, user, class_id)
        db.rollback()  # lets SQLite accept the other tab's delete
        with database.new_session() as other:
            other.delete(other.get(Class, class_id))
            other.commit()
        return owned

    monkeypatch.setattr(classes, "_owned", deleted_just_after)
    assert teacher.post(f"{address}/{action}").status_code == 404
