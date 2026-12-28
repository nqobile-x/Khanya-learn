"""What every request is checked for, and what every response carries."""

import pytest

from khanya import config


@pytest.mark.parametrize("site", ["cross-site", "same-site", "none"])
def test_writes_from_other_sites_are_refused(person, site):
    learner = person()
    assert learner.post("/account/sessions", headers={"Sec-Fetch-Site": site}).status_code == 403


def test_older_browsers_are_checked_by_origin(person):
    learner = person()
    del learner.headers["Sec-Fetch-Site"]
    assert learner.post("/account/sessions").status_code == 403
    assert learner.post("/account/sessions", headers={"Origin": "https://evil.example"}).status_code == 403
    assert learner.post("/account/sessions", headers={"Origin": "null"}).status_code == 403
    assert learner.post("/account/sessions", headers={"Origin": "https://testserver"}).status_code == 303


def test_no_page_changes_anything_when_it_is_only_read(person):
    """GET requests skip the cross-site check, so none may write anything important."""
    from khanya.app import create_app

    allowed = {"/lessons/{lesson_id}", "/sets/{set_id}"}  # notes that you opened it; closes an interview whose time is up
    writers = [
        r.path
        for r in create_app().routes
        if "GET" in getattr(r, "methods", ())
        and r.path not in allowed
        and any(w in r.path for w in ("delete", "remove", "finish", "join", "leave", "signout"))
    ]
    assert writers == []


@pytest.mark.parametrize("path", ["/", "/signin", "/nope", "/static/css/khanya.css", "/health"])
def test_every_response_has_the_security_headers(visitor, path):
    headers = visitor().get(path).headers
    policy = headers["content-security-policy"]
    assert "default-src 'none'" in policy and "unsafe" not in policy
    assert "frame-ancestors 'none'" in policy and "require-trusted-types-for 'script'" in policy
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["strict-transport-security"].startswith("max-age=31536000")


def test_pages_are_never_kept_in_shared_caches(person):
    assert person().get("/").headers["cache-control"] == "no-store"


def test_learner_code_can_only_fetch_python_itself(visitor):
    reply = visitor().get("/static/js/python-worker.mjs")
    assert reply.headers["content-type"].startswith("text/javascript")
    policy = reply.headers["content-security-policy"]
    assert "connect-src testserver/static/pyodide/" in policy
    assert "'unsafe-eval'" not in policy


def test_oversized_bodies_are_refused_with_or_without_a_length(person):
    learner = person()
    assert learner.post("/tutor", content=b"x" * 70_000).status_code == 413
    pieces = (b"x" * 1000 for _ in range(70))
    assert learner.post("/tutor", content=pieces, headers={"Content-Type": "application/json"}).status_code == 413
    assert (
        learner.post(
            "/signin",
            content=(b"a=" + b"x" * 1000 for _ in range(70)),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        ).status_code
        == 413
    )


def test_unknown_host_names_are_refused(visitor):
    assert visitor().get("/", headers={"Host": "evil.example"}).status_code == 400


def test_errors_show_no_internals(visitor, monkeypatch):
    from fastapi.testclient import TestClient

    from khanya import learning
    from khanya.app import create_app

    def explode(*_args, **_kwargs):
        raise RuntimeError("password=hunter2 at /srv/app")

    monkeypatch.setattr(learning, "lessons_in", explode)
    client = TestClient(create_app(), base_url="https://testserver", raise_server_exceptions=False)
    page = client.get("/courses")
    assert page.status_code == 500
    assert "hunter2" not in page.text and "Traceback" not in page.text


@pytest.mark.parametrize(
    "env",
    [
        {"KHANYA_HOSTS": "learn.example"},
        {"KHANYA_DATABASE_URL": "sqlite:///x.db"},
        {"KHANYA_DATABASE_URL": "sqlite:///x.db", "KHANYA_HOSTS": "*"},
    ],
)
def test_production_refuses_to_start_half_configured(monkeypatch, env):
    for name in ("KHANYA_HOSTS", "KHANYA_DATABASE_URL", "KHANYA_ENV"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(config.ConfigError):
        config.load()
