"""What a learner does, in a real browser."""

import re

import pytest
from playwright.sync_api import expect

from khanya.tutor.challenge_bank import CHALLENGES
from khanya.web import PYODIDE_VERSION
from tests.e2e.conftest import faults

BANK = {c["id"]: c for c in CHALLENGES}


def test_a_first_visit_from_sign_up_to_a_lit_window(page, sign_up, shot):
    page.goto("/")
    shot("01-welcome")
    sign_up()
    expect(page.get_by_role("heading", name="Sawubona, Lwazi")).to_be_visible()
    page.get_by_role("link", name="Choose a course").click()
    shot("02-courses")
    page.get_by_role("button", name="Start Python").click()
    page.goto("/lessons/python-1")
    page.get_by_label(re.compile("^Starter code")).fill("print(6 * 7)")
    page.get_by_role("button", name="Run it").click()
    expect(page.locator("#output")).to_have_text("42", timeout=90_000)
    shot("03-lesson")
    page.get_by_role("button", name="I've done this lesson").click()
    page.goto("/")
    expect(page.locator(".win.lit")).to_have_count(1)
    shot("04-home")


def test_python_is_marked_in_the_browser(page, sign_up, shot):
    sign_up()
    page.goto("/practice/py-1")
    page.get_by_label("Your code").fill("def is_palindrome(text):\n    return True\n")
    page.get_by_role("button", name="Run the tests").click()
    expect(page.locator("#result h2")).to_have_text(re.compile(r"^\d of \d tests passed"), timeout=90_000)
    page.get_by_label("Your code").fill(BANK["py-1"]["solution"])
    page.get_by_role("button", name="Run the tests").click()
    expect(page.locator("#result h2")).to_have_text(re.compile("^All .* tests passed"), timeout=30_000)
    shot("05-challenge")


def test_a_loop_that_never_ends_is_stopped(page, sign_up):
    sign_up()
    page.goto("/lessons/python-1")
    page.get_by_label(re.compile("^Starter code")).fill("while True:\n    pass")
    page.get_by_role("button", name="Run it").click()
    expect(page.locator("#status")).to_contain_text("never ends", timeout=120_000)


def test_learner_code_cannot_reach_the_network(page, sign_up, quiet_console):
    """The first address is one Python may load, which shows that the code can ask. The others must be refused."""
    sign_up()
    page.goto("/lessons/python-1")
    code = """
from js import XMLHttpRequest, location
def ask(address):
    x = XMLHttpRequest.new()
    try:
        x.open("GET", address, False)
        x.send()
        return x.status
    except BaseException:
        return "blocked"
site = location.origin
print(ask(site + "/static/pyodide/VERSION/pyodide-lock.json"))
print(ask(site + "/account/export"))
print(ask("https://example.com/"))
""".replace("VERSION", PYODIDE_VERSION)
    page.get_by_label(re.compile("^Starter code")).fill(code)
    page.get_by_role("button", name="Run it").click()
    expect(page.locator("#output")).to_have_text(re.compile(r"^200\s+blocked\s+blocked$"), timeout=90_000)
    quiet_console[:] = [p for p in quiet_console if "Content Security Policy" not in p]  # the refusals we wanted


def test_an_interview_runs_against_the_clock(page, sign_up, shot):
    sign_up()
    page.goto("/practice")
    shot("06-practice")
    page.get_by_role("button", name="Start the clock").click()
    expect(page.locator("#clock")).to_have_text(re.compile(r"^(30:00|29:\d\d)$"))
    shot("07-interview")
    page.get_by_role("button", name="Finish").click()
    shot("08-result")


def test_a_name_with_html_in_it_is_only_text(page, sign_up):
    sign_up("<img src=x onerror=alert(1)>")
    expect(page.get_by_role("heading", level=1)).to_have_text("Sawubona, <img src=x onerror=alert(1)>")


PAGES = [
    "/",
    "/study",
    "/courses",
    "/courses/python",
    "/lessons/python-1",
    "/practice",
    "/practice/py-1",
    "/practice/jv-2",
    "/classes",
    "/account",
    "/privacy",
]


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_every_page_fits_a_small_phone_and_passes_the_accessibility_checks(page, sign_up, shot, scheme):
    page.emulate_media(color_scheme=scheme)
    page.set_viewport_size({"width": 360, "height": 740})
    sign_up()
    page.request.post("/courses/python/start", headers={"Sec-Fetch-Site": "same-origin"})
    problems = []
    for path in PAGES:
        page.goto(path)
        problems += faults(page)
        shot(f"phone-{scheme}{path.replace('/', '-')}")
    assert problems == []


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_pages_before_signing_in_fit_and_pass_too(page, shot, quiet_console, scheme):
    page.emulate_media(color_scheme=scheme)
    page.set_viewport_size({"width": 360, "height": 740})
    problems = []
    for path in ("/", "/signup", "/signin", "/privacy", "/no-such-page"):
        page.goto(path)
        problems += faults(page)
        shot(f"visitor-{scheme}{path.replace('/', '-')}")
    quiet_console[:] = [m for m in quiet_console if "status of 404" not in m]  # the page that isn't there
    assert problems == []


@pytest.mark.parametrize("size", [(1280, 860), (360, 740)])
def test_the_study_helper_plans_teaches_and_starts_a_quiz(page, sign_up, shot, size):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    sign_up()
    page.request.post("/courses/python/start", headers={"Sec-Fetch-Site": "same-origin"})
    page.request.post(
        "/practice/attempts",
        headers={"Sec-Fetch-Site": "same-origin"},
        data={"challenge_id": "py-2", "tests_passed": 1, "tests_total": 4},
    )
    page.get_by_role("link", name="Study").click()
    page.get_by_role("button", name="How am I doing?").click()
    talk = page.get_by_role("log")
    expect(talk).to_contain_text("needs work, 25%")
    page.get_by_label("Your question").fill("explain dictionaries")
    page.keyboard.press("Enter")
    expect(talk).to_contain_text("Watch for:")
    shot(f"study-{size[0]}")
    problems = faults(page)
    talk.get_by_role("button", name="Quiz me: lists and dictionaries").last.click()
    expect(page.get_by_text("You found this hard")).to_be_visible()
    assert problems == []


def test_the_keyboard_reaches_the_content_and_leaves_the_editor(page, sign_up):
    sign_up()
    page.goto("/practice/py-1")
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Skip to the content")).to_be_focused()
    box = page.get_by_label("Your code")
    box.focus()
    page.keyboard.press("Tab")
    expect(box).to_be_focused()
    page.keyboard.press("Escape")
    page.keyboard.press("Tab")
    expect(box).not_to_be_focused()
