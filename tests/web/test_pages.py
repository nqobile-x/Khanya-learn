"""Every page renders, for the people who may see it."""

import html
import json

import pytest

from khanya.catalog import CHALLENGE, LESSON, TRACKS

PUBLIC = ["/", "/courses", "/signup", "/signin", "/recover", "/privacy", *[f"/courses/{t}" for t in TRACKS]]
PRIVATE = ["/practice", "/classes", "/account"]


@pytest.mark.parametrize("path", PUBLIC)
def test_public_pages_open_for_visitors(visitor, path):
    page = visitor().get(path)
    assert page.status_code == 200
    assert "<h1" in page.text


@pytest.mark.parametrize("path", [*PRIVATE, "/practice/py-1", "/account/export"])
def test_private_pages_send_visitors_to_sign_in_and_back(visitor, path):
    reply = visitor().get(path)
    assert reply.status_code == 303
    assert reply.headers["location"].startswith("/signin?next=")


def test_every_page_opens_for_a_learner(person):
    learner = person(tracks=("python", "java"))
    for path in [*(p for p in PUBLIC if p not in {"/signup", "/signin"}), *PRIVATE]:
        assert learner.get(path).status_code == 200, path


def test_every_lesson_and_challenge_opens(person):
    learner = person()
    for lesson_id in LESSON:
        assert LESSON[lesson_id].title.split("(")[0].strip() in learner.get(f"/lessons/{lesson_id}").text.replace("&#39;", "'")
    for challenge_id in CHALLENGE:
        page = learner.get(f"/practice/{challenge_id}")
        assert page.status_code == 200
        sent = json.loads(page.text.split('id="data">')[1].split("</script>")[0])
        assert not {"solution", "answer", "rubric", "explanation"} & set(sent)
        assert CHALLENGE[challenge_id]["explanation"][:40] not in html.unescape(page.text)


def test_lessons_open_without_an_account(visitor):
    page = visitor().get("/lessons/python-1")
    assert page.status_code == 200
    assert "Create account" in page.text


@pytest.mark.parametrize("path", ["/nope", "/courses/cobol", "/lessons/nope", "/static/../config.py", "/docs", "/openapi.json"])
def test_unknown_addresses_say_so_plainly(person, path):
    page = person().get(path)
    assert page.status_code == 404
    assert "Traceback" not in page.text


def test_no_inline_script_or_style_anywhere(person):
    """The content security policy would block them, so they'd silently not work."""
    learner = person(tracks=("python",))
    for path in [
        "/",
        "/courses/python",
        "/lessons/python-1",
        "/practice/py-1",
        "/practice/py-9",
        "/account",
        "/classes",
        "/practice",
    ]:
        text = learner.get(path).text
        assert " style=" not in text, path
        assert " onclick=" not in text, path
        for chunk in text.split("<script")[1:]:
            assert "src=" in chunk.split(">")[0] or 'type="application/json"' in chunk.split(">")[0], path
