"""Starts the real site on a spare port with an empty database, and fails a test if the page logs any error."""

import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "reports" / "screenshots"
PASSWORD = "maize tractor violin"


@pytest.fixture(autouse=True)
def fresh_database():
    """These tests talk to a separate server, so the in-process database from tests/conftest.py isn't needed."""


@pytest.fixture(scope="session")
def base_url(tmp_path_factory):
    folder = tmp_path_factory.mktemp("site")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = os.environ | {
        "KHANYA_ENV": "development",
        "KHANYA_DATABASE_URL": f"sqlite:///{(folder / 'e2e.db').as_posix()}",
        "KHANYA_HOSTS": "localhost",
    }
    subprocess.run([sys.executable, "-m", "khanya", "migrate"], cwd=ROOT, env=env, check=True)
    log = (folder / "server.log").open("w+")
    server = subprocess.Popen([sys.executable, "-m", "tests.open_server", str(port)], cwd=ROOT, env=env, stdout=log, stderr=log)
    url = f"http://localhost:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(f"{url}/health", timeout=2).close()  # noqa: S310 - our own server
            break
        except OSError:
            time.sleep(0.2)
    else:
        server.kill()
        log.seek(0)
        pytest.fail(f"The site didn't start:\n{log.read()}")
    yield url
    server.terminate()
    server.wait(10)


@pytest.fixture(autouse=True)
def quiet_console(page):
    """A blocked script, a broken file or a crash in our JavaScript shows up here, and so do CSP violations."""
    problems = []
    page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: problems.append(str(e)))
    yield problems
    assert problems == []


@pytest.fixture
def shot(page):
    def take(name: str) -> None:
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=SHOTS / f"{name}.png", full_page=True)

    return take


@pytest.fixture
def sign_up(page, request):
    """Creates an account through the pages, the way a person does."""

    def make(display_name: str = "Lwazi") -> str:
        username = "e2e-" + re.sub(r"[^a-z0-9]", "", request.node.name.lower())[-20:]
        page.goto("/signup")
        page.get_by_label("Username").fill(username)
        page.get_by_label("What should we call you?").fill(display_name)
        page.get_by_label("Password", exact=True).fill(PASSWORD)
        page.get_by_label("Yes").check()
        page.get_by_role("main").get_by_role("button", name="Create account").click()
        page.get_by_role("heading", name="Save this code").wait_for()
        page.get_by_role("link", name="I've saved it").click()
        return username

    return make
