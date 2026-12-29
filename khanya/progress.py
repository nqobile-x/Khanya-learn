"""What's due, what's weak, and what to be quizzed on. Plain rules the learner can be told in a sentence."""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from khanya.catalog import CHALLENGE, LESSON, TRACKS, item_exists, item_title, item_track, item_url, lessons_in
from khanya.config import settings
from khanya.models import Attempt, Class, Coursework, Deadline, Enrolment, LessonProgress, Membership, Submission, User, now
from khanya.tutor.topics import TOPICS, Topic, topic_of

HINT_COST = 0.25  # each hint used takes a quarter off the score
REVIEW_AFTER_DAYS = (1, 3, 7, 21, 60)  # longer gaps each time it's answered well
GOOD, SHAKY = 0.8, 0.5
QUIZ_SIZE = 5
_DIFFICULTY = {"easy": 0, "medium": 1, "hard": 2}


def zone() -> ZoneInfo:
    return ZoneInfo(settings().timezone)


def today() -> date:
    return now().astimezone(zone()).date()


def score(fraction: float, hints: int, revealed: bool) -> float:
    if revealed:
        return 0.0
    return round(max(0.0, min(1.0, fraction)) * max(0.0, 1 - HINT_COST * hints), 4)


# ── what the learner has done ────────────────────────────────────────────────


@dataclass(frozen=True)
class Record:
    """One challenge's history: how the latest try went, and how many good tries in a row."""

    challenge_id: str
    latest: float
    at: datetime
    streak: int

    @property
    def review_on(self) -> datetime:
        if self.streak == 0:
            return self.at
        return self.at + timedelta(days=REVIEW_AFTER_DAYS[min(self.streak, len(REVIEW_AFTER_DAYS)) - 1])


def records(db: Session, user_id: str) -> dict[str, Record]:
    rows = db.execute(
        select(Attempt.challenge_id, Attempt.score, Attempt.created_at)
        .where(Attempt.user_id == user_id)
        .order_by(Attempt.created_at, Attempt.id)
    ).all()
    out: dict[str, Record] = {}
    for challenge_id, value, at in rows:
        if challenge_id not in CHALLENGE:
            continue  # retired from the bank since
        before = out.get(challenge_id)
        # Answering the same thing twice in one sitting isn't remembering it, so the streak grows once a day at most.
        if value < GOOD:
            streak = 0
        elif before and before.streak and at - before.at < timedelta(hours=12):
            streak = before.streak
        else:
            streak = (before.streak if before else 0) + 1
        out[challenge_id] = Record(challenge_id, value, at, streak)
    return out


@dataclass(frozen=True)
class TopicState:
    topic: Topic
    tried: int
    average: float

    @property
    def word(self) -> str:
        if not self.tried:
            return "Not tried yet"
        return "Solid" if self.average >= GOOD else "Getting there" if self.average >= SHAKY else "Needs work"


def topic_states(done: dict[str, Record], tracks: set[str]) -> list[TopicState]:
    out = []
    for topic in TOPICS:
        if topic.track in tracks:
            tried = [done[c].latest for c in topic.challenges if c in done]
            out.append(TopicState(topic, len(tried), sum(tried) / len(tried) if tried else 0.0))
    return out


def weakest(states: list[TopicState], n: int = 3) -> list[TopicState]:
    return sorted((s for s in states if s.tried and s.average < GOOD), key=lambda s: (s.average, s.topic.id))[:n]


# ── picking questions ────────────────────────────────────────────────────────


def pick_quiz(
    done: dict[str, Record], tracks: set[str], at: datetime, size: int = QUIZ_SIZE, only: Topic | None = None
) -> list[dict]:
    """Missed first, then due for review, then new, then the rest. Each pick says why it's there."""
    weak = {s.topic.id for s in weakest(topic_states(done, tracks), n=len(TOPICS))}
    ranked = []
    for cid, challenge in CHALLENGE.items():
        if cid not in only.challenges if only else challenge["track"] not in tracks:
            continue
        record, hard = done.get(cid), _DIFFICULTY[challenge["difficulty"]]
        if record and record.latest < GOOD:
            when = "earlier today" if at - record.at < timedelta(hours=12) else f"on {short_date(record.at)}"
            ranked.append((0, record.latest, hard, cid, f"You found this hard {when}."))
        elif record and record.review_on <= at:
            ranked.append(
                (1, record.review_on.timestamp(), hard, cid, f"You got this right on {short_date(record.at)}. Did it stick?")
            )
        elif not record and topic_of(cid).id in weak:
            ranked.append((2, 0, hard, cid, f"New, and {topic_of(cid).label.lower()} needs work."))
        elif not record:
            ranked.append((3, 0, hard, cid, "New to you."))
        else:
            ranked.append((4, record.review_on.timestamp(), hard, cid, "Extra practice."))
    ranked.sort()

    chosen, per_topic = [], defaultdict(int)
    for pool_limit in (2, len(CHALLENGE)):  # mix topics first, then relax if there aren't enough
        for *_, cid, reason in ranked:
            topic = topic_of(cid).id
            if len(chosen) < size and per_topic[topic] < pool_limit and cid not in {c["challenge_id"] for c in chosen}:
                chosen.append({"challenge_id": cid, "reason": reason})
                per_topic[topic] += 1
    return chosen


def pick_interview(track: str) -> list[dict]:
    """Two easy, two medium, one hard, in that order."""
    out = []
    for difficulty, count in (("easy", 2), ("medium", 2), ("hard", 1)):
        pool = [c["id"] for c in CHALLENGE.values() if c["track"] == track and c["difficulty"] == difficulty]
        out += random.sample(pool, min(count, len(pool)))  # noqa: S311 - choosing questions, not secrets
    return [{"challenge_id": cid, "reason": ""} for cid in out]


# ── what's due ───────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Due:
    deadline_id: str
    item_id: str
    due_on: date
    class_name: str | None  # None when the learner set it
    done: bool
    title: str
    url: str
    what: str  # "Python lesson", "Assignment"
    class_id: str | None = None

    @property
    def when(self) -> str:
        days = (self.due_on - today()).days
        if days < 0:
            return "1 day late" if days == -1 else f"{-days} days late"
        return "Today" if days == 0 else "Tomorrow" if days == 1 else short_date(self.due_on)

    @property
    def late(self) -> bool:
        return not self.done and self.due_on < today()


def finished_items(db: Session, user_id: str) -> set[str]:
    lessons = db.scalars(
        select(LessonProgress.lesson_id).where(LessonProgress.user_id == user_id, LessonProgress.done_at.is_not(None))
    )
    challenges = db.scalars(select(Attempt.challenge_id).where(Attempt.user_id == user_id, Attempt.passed.is_(True)).distinct())
    return set(lessons) | set(challenges)


def deadlines_for(db: Session, user: User) -> list[Due]:
    rows = db.execute(
        select(Deadline, Class.name)
        .outerjoin(Class, Class.id == Deadline.class_id)
        .outerjoin(Membership, (Membership.class_id == Deadline.class_id) & (Membership.user_id == user.id))
        .where(or_(Deadline.user_id == user.id, Membership.user_id == user.id))
        .order_by(Deadline.due_on, Deadline.item_id)
    ).all()
    done = finished_items(db, user.id)
    out = []
    for d, name in rows:
        if item_exists(d.item_id):
            what = f"{TRACKS[item_track(d.item_id)].name} {'lesson' if d.item_id in LESSON else 'challenge'}"
            out.append(
                Due(
                    d.id,
                    d.item_id,
                    d.due_on,
                    name,
                    d.item_id in done,
                    item_title(d.item_id),
                    item_url(d.item_id),
                    what,
                    d.class_id,
                )
            )
    for work, submission, name in class_work(db, user.id):
        if work.due_on:
            done_it = submission is not None and not submission.returned
            out.append(
                Due(
                    "", work.id, work.due_on, name, done_it, work.title, f"/work/{work.id}", work.kind.capitalize(), work.class_id
                )
            )
    return sorted(out, key=lambda d: (d.due_on, d.title))


def class_work(db: Session, user_id: str) -> list[tuple[Coursework, Submission | None, str]]:
    """Everything published in this person's classes, with what they did about it and the class's name."""
    rows = db.execute(
        select(Coursework, Submission, Class.name)
        .join(Class, Class.id == Coursework.class_id)
        .join(Membership, Membership.class_id == Class.id)
        .outerjoin(Submission, (Submission.coursework_id == Coursework.id) & (Submission.user_id == Membership.user_id))
        .where(Membership.user_id == user_id, Coursework.published_at.is_not(None))
        .order_by(Class.name, Class.id, Coursework.position, Coursework.id)
    )
    return [row._tuple() for row in rows]


def feedback_for(db: Session, user_id: str) -> list[tuple[Coursework, Submission, str]]:
    """Work a facilitator marked or handed back in the last two weeks, newest first."""
    edge = now() - timedelta(days=14)
    back = [
        (w, s, name)
        for w, s, name in class_work(db, user_id)
        if s and s.marked_at and s.marked_at > edge and (s.returned or s.feedback or w.kind == "assignment")
    ]
    return sorted(back, key=lambda row: row[1].marked_at, reverse=True)


def due_soon(items: list[Due]) -> tuple[list[Due], list[Due]]:
    """(late or due within 7 days, later). Finished work drops off."""
    edge = today() + timedelta(days=7)
    open_items = [i for i in items if not i.done]
    return [i for i in open_items if i.due_on <= edge], [i for i in open_items if i.due_on > edge]


# ── courses ──────────────────────────────────────────────────────────────────


def enrolled(db: Session, user_id: str) -> list[str]:
    chosen = set(db.scalars(select(Enrolment.track).where(Enrolment.user_id == user_id)))
    return [t for t in TRACKS if t in chosen]


@dataclass(frozen=True)
class Window:
    """One lesson, drawn as a window in the course's building."""

    number: int
    title: str
    state: str  # lit | half | dark
    late: bool
    url: str
    kind: str = "Lesson"

    @property
    def label(self) -> str:
        words = {"lit": "done", "half": "started", "dark": "not started"}[self.state]
        return f"{self.kind} {self.number}, {self.title}: {words}{', late' if self.late else ''}"


@dataclass(frozen=True)
class Building:
    id: str
    name: str
    url: str
    windows: list[Window]

    @property
    def lit(self) -> int:
        return sum(w.state == "lit" for w in self.windows)

    @property
    def next_lesson(self) -> Window | None:
        return next((w for w in self.windows if w.state != "lit"), None)


def buildings(db: Session, user_id: str, tracks: list[str], due: list[Due]) -> list[Building]:
    progress = {p.lesson_id: p for p in db.scalars(select(LessonProgress).where(LessonProgress.user_id == user_id))}
    late = {d.item_id for d in due if d.late}

    def state(lesson_id: str) -> str:
        row = progress.get(lesson_id)
        return "dark" if row is None else "lit" if row.done_at else "half"

    return [
        Building(
            t,
            TRACKS[t].name,
            f"/courses/{t}",
            [Window(x.number, x.title, state(x.id), x.id in late, item_url(x.id)) for x in lessons_in(t)],
        )
        for t in tracks
    ]


def class_buildings(work: list[tuple[Coursework, Submission | None, str]]) -> list[Building]:
    """One building for each class that has written work, drawn the same way as a course."""
    out: dict[str, Building] = {}
    for piece, submission, name in work:
        building = out.setdefault(piece.class_id, Building(piece.class_id, name, f"/classes/{piece.class_id}", []))
        state = "dark" if submission is None else "half" if submission.returned else "lit"
        late = bool(state != "lit" and piece.due_on and piece.due_on < today())
        building.windows.append(
            Window(len(building.windows) + 1, piece.title, state, late, f"/work/{piece.id}", piece.kind.capitalize())
        )
    return list(out.values())


def short_date(value: date | datetime) -> str:
    if isinstance(value, datetime):
        value = value.astimezone(zone()).date()
    text = f"{value.day} {value:%b}"
    return text if value.year == today().year else f"{text} {value.year}"
