"""Signing up, signing in, recovering, and controlling your own data."""

import re

import pytest
from sqlalchemy import func, inspect, select

from khanya.db import engine
from khanya.models import Base, LoginSession, User
from tests.conftest import PASSWORD

GOOD = {"username": "Lwazi.M", "display_name": "Lwazi", "password": PASSWORD, "adult": "yes"}


def sign_up(client, **changes):
    return client.post("/signup", data=GOOD | changes)


def test_signing_up_signs_you_in_and_shows_the_recovery_code_once(visitor, db):
    client = visitor()
    page = sign_up(client)
    assert page.status_code == 200
    code = re.search(r"[A-Z2-9]{5}(?:-[A-Z2-9]{5}){4}", page.text)[0]
    assert "Sawubona, Lwazi" in client.get("/").text
    user = db.scalar(select(User))
    assert user.username == "lwazi.m"
    assert user.password_hash.startswith("$argon2id$")
    assert code not in user.recovery_hash and PASSWORD not in user.password_hash


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("username", "ab", "3 to 30"),
        ("username", "<script>", "3 to 30"),
        ("username", "a b c", "3 to 30"),
        ("display_name", "   ", "what to call you"),
        ("password", "short", "at least 12"),
        ("password", "aaaaaaaaaaaaaaa", "easy to guess"),
        ("password", "Password1234", "easy to guess"),
        ("password", "lwazi.m-is-my-name", "username out"),
        ("password", "x1y2z3" * 30, "at most 128"),
        ("adult", "", "Choose one"),
    ],
)
def test_bad_details_are_explained_beside_the_field(visitor, db, field, value, message):
    page = sign_up(visitor(), **{field: value})
    assert page.status_code == 422
    assert message in page.text
    assert db.scalar(select(func.count(User.id))) == 0
    assert "aaaaaaaaaaaaaaa" not in page.text  # a password never comes back in a page


def test_under_18s_get_no_account_and_nothing_is_kept(visitor, db):
    client = visitor()
    page = sign_up(client, adult="no")
    assert "for 18 and over" in page.text
    assert db.scalar(select(func.count(User.id))) == 0
    assert not client.cookies


def test_a_username_can_only_be_used_once_whatever_the_case(visitor):
    sign_up(visitor())
    page = sign_up(visitor(), username="LWAZI.M")
    assert page.status_code == 422
    assert "taken" in page.text


def test_names_are_shown_as_text_not_html(visitor):
    client = visitor()
    sign_up(client, display_name="<img src=x onerror=alert(1)>")
    page = client.get("/").text
    assert "<img" not in page
    assert "&lt;img" in page


def test_wrong_password_and_unknown_username_look_the_same(person, visitor):
    known = person().username
    replies = [
        visitor().post("/signin", data={"username": name, "password": "not the password"}) for name in (known, "nobody-here")
    ]
    assert [r.status_code for r in replies] == [401, 401]
    assert replies[0].text.replace(known, "") == replies[1].text.replace("nobody-here", "")


def test_guessing_passwords_is_slowed_down(person, visitor):
    name = person().username
    guesser = visitor()
    codes = [guesser.post("/signin", data={"username": name, "password": f"wrong guess {n}"}).status_code for n in range(12)]
    assert codes[:10] == [401] * 10
    assert codes[10:] == [429, 429]


def test_session_cookie_is_locked_down(visitor):
    cookie = sign_up(visitor()).headers["set-cookie"]
    assert cookie.startswith("__Host-khanya_session=")
    for part in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert part in cookie
    assert "Domain" not in cookie


def test_the_database_never_holds_a_usable_session_token(person, db):
    learner = person()
    token = learner.cookies["__Host-khanya_session"]
    assert db.scalar(select(LoginSession)).token_hash != token


def test_signing_in_always_makes_a_new_session(person):
    learner = person()
    before = learner.cookies["__Host-khanya_session"]
    learner.post("/signin", data={"username": learner.username, "password": PASSWORD})
    assert learner.cookies["__Host-khanya_session"] != before


def test_signing_out_ends_the_session_on_the_server(person):
    learner = person()
    token = learner.cookies["__Host-khanya_session"]
    assert learner.post("/signout").status_code == 303
    learner.cookies.set("__Host-khanya_session", token, domain="testserver.local", path="/")
    assert learner.get("/account", headers={"Cookie": f"__Host-khanya_session={token}"}).status_code == 303


@pytest.mark.parametrize(("column", "days"), [("last_seen_at", 4), ("created_at", 15)])
def test_old_sessions_stop_working(person, db, column, days):
    from datetime import timedelta

    learner = person()
    row = db.scalar(select(LoginSession))
    setattr(row, column, getattr(row, column) - timedelta(days=days))
    db.commit()
    assert learner.get("/account").status_code == 303


@pytest.mark.parametrize(
    "target", ["https://evil.example", "//evil.example", "/\\evil.example", "javascript:alert(1)", "/%2f%2fevil", "/a//b"]
)
def test_sign_in_never_sends_you_to_another_site(person, visitor, target):
    reply = visitor().post("/signin", data={"username": person().username, "password": PASSWORD, "next": target})
    assert reply.headers["location"] == "/"


def test_sign_in_takes_you_back_where_you_were(person, visitor):
    reply = visitor().post("/signin", data={"username": person().username, "password": PASSWORD, "next": "/lessons/python-1"})
    assert reply.headers["location"] == "/lessons/python-1"


def test_recovery_code_resets_the_password_once_and_ends_other_sessions(person, visitor):
    learner = person()
    details = {"username": learner.username, "code": learner.recovery_code.lower(), "password": "brand new kettle"}
    assert visitor().post("/recover", data=details).status_code == 200
    assert learner.get("/account").status_code == 303
    assert visitor().post("/recover", data=details).status_code == 422
    assert visitor().post("/signin", data={"username": learner.username, "password": "brand new kettle"}).status_code == 303


def test_wrong_recovery_code_changes_nothing(person, visitor):
    learner = person()
    page = visitor().post("/recover", data={"username": learner.username, "code": "AAAAA-BBBBB", "password": "brand new kettle"})
    assert page.status_code == 422
    assert learner.get("/account").status_code == 200


def test_changing_the_password_needs_the_old_one_and_signs_out_other_devices(person, visitor):
    learner = person()
    other = visitor()
    other.post("/signin", data={"username": learner.username, "password": PASSWORD})
    assert learner.post("/account/password", data={"current": "wrong", "password": "brand new kettle"}).status_code == 422
    assert learner.post("/account/password", data={"current": PASSWORD, "password": "brand new kettle"}).status_code == 303
    assert learner.get("/account").status_code == 200
    assert other.get("/account").status_code == 303


def test_settings_are_saved_and_online_ai_starts_off(person, db):
    learner = person()
    assert db.get(User, learner.user_id).online_ai is False
    learner.post("/account/settings", data={"display_name": "Zee", "level": "experienced", "online_ai": "on"})
    db.expire_all()
    user = db.get(User, learner.user_id)
    assert (user.display_name, user.level, user.online_ai) == ("Zee", "experienced", True)


def test_nobody_can_make_themselves_a_facilitator(person, visitor, db):
    learner = person()
    learner.post("/account/settings", data={"display_name": "Zee", "level": "beginner", "role": "facilitator"})
    sign_up(visitor(), role="facilitator")
    db.expire_all()
    assert set(db.scalars(select(User.role))) == {"learner"}


def test_export_holds_your_data_and_no_secrets(person):
    learner = person(tracks=("python",))
    learner.get("/lessons/python-1")
    reply = learner.get("/account/export")
    data = reply.json()
    assert data["account"]["username"] == learner.username
    assert data["lessons"][0]["lesson_id"] == "python-1"
    assert "hash" not in reply.text and "argon2" not in reply.text


def test_deleting_an_account_removes_every_trace(person, db):
    facilitator = person("facilitator")
    learner = person(tracks=("python",))
    facilitator.post("/classes", data={"name": "Group"})
    from khanya.models import Class

    learner.post("/classes/join", data={"code": db.scalar(select(Class.join_code))})
    learner.get("/lessons/python-1")
    learner.post("/deadlines", data={"item_id": "python-1", "due_on": _soon()})
    learner.post("/practice/attempts", json={"challenge_id": "py-9", "choice": 0})
    learner.post("/quiz")
    assert learner.post("/account/delete", data={"current": "wrong"}).status_code == 422
    assert learner.post("/account/delete", data={"current": PASSWORD}).status_code == 200
    assert learner.get("/account").status_code == 303
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if column.name in {"user_id", "id"} and str(column.type).startswith("VARCHAR"):
                assert db.scalar(select(func.count()).select_from(table).where(column == learner.user_id)) == 0, table.name
    assert facilitator.get("/account").status_code == 200


def _soon():
    from datetime import timedelta

    from khanya.progress import today

    return (today() + timedelta(days=2)).isoformat()


def test_migrations_build_exactly_the_tables_the_code_expects():
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from khanya.__main__ import migrate

    Base.metadata.drop_all(engine())
    migrate()
    with engine().connect() as connection:
        assert set(Base.metadata.tables) <= set(inspect(connection).get_table_names())
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
        connection.exec_driver_sql("DROP TABLE alembic_version")
        connection.commit()
