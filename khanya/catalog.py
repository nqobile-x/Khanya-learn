"""Courses, lessons and challenges in one place, so the rest of the app never reaches into the tutor's data."""

from __future__ import annotations

from dataclasses import dataclass

from khanya.lesson_notes import NOTES, Notes
from khanya.tutor.challenge_bank import CHALLENGES
from khanya.tutor.engine import LESSONS


@dataclass(frozen=True)
class Track:
    id: str
    name: str
    blurb: str
    runs_in_browser: bool


@dataclass(frozen=True)
class Lesson:
    id: str
    track: str
    number: int
    title: str
    goal: str
    starter: str
    notes: Notes
    runnable: bool


TRACKS: dict[str, Track] = {
    t.id: t
    for t in (
        Track("python", "Python", "Start here if you're new. From your first function to tests and type hints.", True),
        Track("java", "Java", "Objects, collections, exceptions and testing, the way teams write them.", False),
        Track("spring", "Spring Boot", "Build an API, save data, secure it and test it. Know some Java first.", False),
        Track("datascience", "Data science", "Ask a good question, clean the data, and say honestly what it shows.", True),
    )
}

# Lessons whose starter code needs only what the in-browser Python has (no files, network, plotting or scikit-learn).
_RUNNABLE = {"python-1", "python-2", "python-4", "python-8", "ds-1", "ds-2", "ds-3", "ds-4", "ds-7", "ds-10"}


def _build() -> dict[str, Lesson]:
    counts: dict[str, int] = {}
    out = {}
    for raw in LESSONS:
        track = raw["language"]
        counts[track] = counts.get(track, 0) + 1
        out[raw["id"]] = Lesson(
            raw["id"],
            track,
            counts[track],
            raw["title"],
            raw["goal"],
            raw["starter"],
            NOTES[raw["id"]],
            raw["id"] in _RUNNABLE,
        )
    return out


LESSON: dict[str, Lesson] = _build()
CHALLENGE: dict[str, dict] = {c["id"]: c for c in CHALLENGES}


def lessons_in(track: str) -> list[Lesson]:
    return [lesson for lesson in LESSON.values() if lesson.track == track]


def item_exists(item_id: str) -> bool:
    return item_id in LESSON or item_id in CHALLENGE


def item_title(item_id: str) -> str:
    return LESSON[item_id].title if item_id in LESSON else CHALLENGE[item_id]["title"]


def item_track(item_id: str) -> str:
    return LESSON[item_id].track if item_id in LESSON else CHALLENGE[item_id]["track"]


def item_url(item_id: str) -> str:
    return f"/lessons/{item_id}" if item_id in LESSON else f"/practice/{item_id}"
