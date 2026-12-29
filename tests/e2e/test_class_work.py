"""A class from start to end with two people in two browsers: written, done, marked, handed back, finished."""

import re

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import expect

SIZES = {"desktop": {"width": 1280, "height": 860}, "phone": {"width": 360, "height": 740}}


def faults(page) -> list[str]:
    """Sideways scrolling and accessibility mistakes on the page that is open now."""
    wide = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    found = [f"{page.url} scrolls sideways by {wide}px"] if wide > 0 else []
    return found + [
        f"{page.url}: {v['id']} {[n['target'] for n in v['nodes']][:3]}" for v in Axe().run(page).response["violations"]
    ]


@pytest.mark.parametrize("size", SIZES)
def test_a_class_from_first_lesson_to_final_mark(page, sign_up, facilitator, shot, size):
    problems = []

    def look(who, name):
        shot(f"class-{size}-{name}", who)
        problems.extend(faults(who))

    page.set_viewport_size(SIZES[size])
    teacher = facilitator(viewport=SIZES[size])

    # The facilitator opens a class and writes a lesson, a quiz and an assignment.
    teacher.get_by_label("Class name").fill("Saturday coders")
    teacher.get_by_role("button", name="Create class").click()
    code = re.search(r"\b[A-Z0-9]{4}-[A-Z0-9]{4}\b", teacher.get_by_role("main").inner_text()).group()
    look(teacher, "01-empty-class")

    teacher.get_by_role("link", name="Write a lesson").click()
    teacher.get_by_label("Title").fill("Counting taxis with a loop")
    teacher.get_by_label("After this lesson, learners can").fill("count things in a list")
    teacher.get_by_label("The main idea").fill("A counter starts at zero.\n\nEach time round, `count += 1` adds one.")
    teacher.get_by_label("What to remember").fill("Start the counter before the loop\nRead it after the loop")
    teacher.get_by_label("Starter code").fill('taxis = ["Soweto", "Sandton", "Soweto"]\nprint(taxis.count("Soweto"))')
    look(teacher, "02-write-lesson")
    teacher.get_by_role("button", name="Save and publish").click()
    expect(teacher.get_by_text("Learners can see it")).to_be_visible()
    look(teacher, "03-lesson-as-facilitator")

    teacher.get_by_role("link", name="Saturday coders").click()
    teacher.get_by_role("link", name="Make a quiz").click()
    teacher.get_by_label("Title").fill("Loop check")
    first = teacher.get_by_role("group", name="Question 1")
    first.get_by_label("Question", exact=True).fill("Where should `count = 0` go?")
    first.get_by_label("Answer 1", exact=True).fill("Before the loop")
    first.get_by_label("Answer 2", exact=True).fill("Inside the loop")
    teacher.get_by_role("button", name="Save and publish").click()
    expect(teacher.get_by_text("Mark which answer is right.")).to_be_visible()
    look(teacher, "04-quiz-mistake")
    first.get_by_label("Answer 1 is right").check()
    teacher.get_by_role("button", name="Save and publish").click()
    expect(teacher.get_by_text("Learners can see it")).to_be_visible()

    teacher.get_by_role("link", name="Saturday coders").click()
    teacher.get_by_role("link", name="Set an assignment").click()
    teacher.get_by_label("Title").fill("Count your own list")
    teacher.get_by_label("What learners must do").fill(
        "Make a list of five things you saw today.\n\nPrint how many times one appears."
    )
    teacher.get_by_label("They hand in code").check()
    teacher.get_by_role("button", name="Save as a draft").click()
    expect(teacher.get_by_text("Draft, only you can see it")).to_be_visible()

    # The learner joins, and sees only what is published.
    sign_up("Lwazi")
    page.goto("/classes")
    page.get_by_label("Class code").fill(code)
    page.get_by_role("button", name="Join").click()
    page.get_by_role("link", name="Saturday coders").click()
    expect(page.get_by_text("Loop check")).to_be_visible()
    expect(page.get_by_text("Count your own list")).to_have_count(0)
    look(page, "05-class-as-learner")
    page.get_by_role("link", name="Counting taxis").click()
    page.get_by_role("button", name="Run it").click()
    expect(page.locator("#output")).to_have_text("2", timeout=90_000)
    look(page, "06-lesson-as-learner")
    page.get_by_role("button", name="I've done this lesson").click()
    expect(page.get_by_text("This window is lit.")).to_be_visible()
    page.get_by_role("link", name="Loop check").click()
    look(page, "07-quiz")
    page.get_by_label("Inside the loop").check()
    page.get_by_role("button", name="Hand in my answers").click()
    expect(page.get_by_text("0 of 1")).to_be_visible()
    look(page, "08-quiz-result")

    # Published now, handed in, handed back, handed in again, marked.
    teacher.get_by_role("button", name="Publish to learners").click()
    page.goto("/")
    page.get_by_role("link", name="Count your own list").first.click()
    page.get_by_label("Your code").fill('seen = ["dog", "bus"]\nprint(seen)')
    look(page, "09-assignment")
    page.get_by_role("button", name="Hand it in").click()
    expect(page.get_by_role("status").filter(has_text="Handed in")).to_be_visible()

    teacher.get_by_role("link", name="Saturday coders").click()
    look(teacher, "10-class-with-work")
    teacher.get_by_role("region", name="Progress").scroll_into_view_if_needed()
    teacher.locator("section", has=teacher.get_by_role("heading", name="Waiting for you to mark")).get_by_role("link").click()
    teacher.get_by_label("Feedback").fill("Good start. Your list needs five things.")
    teacher.get_by_role("button", name="Hand back to do again").click()

    page.goto("/")
    expect(page.get_by_text("Good start.")).to_be_visible()
    look(page, "11-home-with-feedback")
    page.get_by_role("link", name="Count your own list").first.click()
    page.get_by_label("Your code").fill('seen = ["dog", "bus", "dog", "tree", "dog"]\nprint("I saw", seen.count("dog"), "dogs")')
    page.get_by_role("button", name="Hand it in again").click()

    teacher.goto("/classes")
    look(teacher, "12-classes")
    teacher.get_by_role("link", name="Saturday coders").click()
    teacher.locator("section", has=teacher.get_by_role("heading", name="Waiting for you to mark")).get_by_role("link").click()
    teacher.get_by_label("Points out of 10").fill("11")
    teacher.get_by_role("button", name="Save mark").click()
    expect(teacher.get_by_role("alert")).to_be_visible()
    teacher.get_by_label("Points out of 10").fill("9")
    teacher.get_by_label("Feedback").fill("Clear and correct. Next, count every item with a dictionary.")
    look(teacher, "13-marking")
    teacher.get_by_role("button", name="Save mark").click()

    page.reload()
    expect(page.get_by_text("9 of 10")).to_be_visible()
    look(page, "14-marked")
    teacher.get_by_role("link", name="Saturday coders").click()
    with teacher.expect_download() as download:
        teacher.get_by_role("link", name="Download the marks").click()
    assert "9 of 10" in download.value.path().read_text("utf-8-sig")
    assert problems == []


def test_class_pages_in_dark_mode(browser, base_url, facilitator, shot):
    teacher = facilitator(viewport=SIZES["phone"], color_scheme="dark")
    teacher.get_by_label("Class name").fill("Night school")
    teacher.get_by_role("button", name="Create class").click()
    problems = []
    for name in ("Write a lesson", "Make a quiz", "Set an assignment"):
        teacher.get_by_role("link", name=name).click()
        shot(f"dark-{name.split()[-1]}", teacher)
        problems += faults(teacher)
        teacher.get_by_role("link", name="Night school").click()
    assert problems == []
