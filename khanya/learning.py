"""The learner's pages: home, courses, lessons, practice, quizzes and mock interviews."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from khanya import progress, security
from khanya.catalog import CHALLENGE, LESSON, TRACKS, item_exists, lessons_in
from khanya.models import Attempt, Deadline, LessonProgress, PracticeSet, User, now
from khanya.tutor import challenges
from khanya.web import STATIC, Db, MaybeUser, SignedIn, go, page

router = APIRouter()

INTERVIEW_MINUTES = 30
MAX_OWN_DEADLINES = 100


@router.get("/")
def home(request: Request, db: Db, user: MaybeUser):
    if user is None:
        return page(request, "welcome.html")
    tracks = progress.enrolled(db, user.id)
    due = progress.deadlines_for(db, user)
    soon, later = progress.due_soon(due)
    done = progress.records(db, user.id)
    states = progress.topic_states(done, set(tracks))
    buildings = progress.buildings(db, user.id, tracks, due) + progress.class_buildings(progress.class_work(db, user.id))
    total = sum(len(b.windows) for b in buildings)
    return page(
        request,
        "home.html",
        buildings=buildings,
        tracks=tracks,
        feedback=progress.feedback_for(db, user.id),
        soon=soon,
        later=later,
        weak=progress.weakest(states),
        practised=bool(done),
        sun=round(sum(b.lit for b in buildings) / total, 2) if total else 0,
    )


@router.get("/courses")
def courses(request: Request, db: Db, user: MaybeUser):
    tracks = progress.enrolled(db, user.id) if user else []
    return page(request, "courses.html", mine=set(tracks), counts={t: len(lessons_in(t)) for t in TRACKS})


@router.get("/courses/{track}")
def course(request: Request, db: Db, user: MaybeUser, track: str):
    if track not in TRACKS:
        raise HTTPException(404)
    building, states, mine = None, [], False
    if user:
        building = progress.buildings(db, user.id, [track], progress.deadlines_for(db, user))[0]
        states = progress.topic_states(progress.records(db, user.id), {track})
        mine = track in progress.enrolled(db, user.id)
    return page(
        request,
        "course.html",
        track=TRACKS[track],
        lessons=lessons_in(track),
        building=building,
        states=states,
        mine=mine,
        challenges=challenges.list_public(track),
        finished=progress.finished_items(db, user.id) if user else set(),
    )


# ── lessons ──────────────────────────────────────────────────────────────────


@router.get("/lessons/{lesson_id}")
def lesson(request: Request, db: Db, user: MaybeUser, lesson_id: str):
    item = LESSON.get(lesson_id)
    if item is None:
        raise HTTPException(404)
    row = None
    if user:
        row = db.get(LessonProgress, (user.id, lesson_id))
        if row is None:
            row = LessonProgress(user_id=user.id, lesson_id=lesson_id)
            db.add(row)
            try:
                db.commit()
            except IntegrityError:  # the same page opened twice at once
                db.rollback()
                row = db.get(LessonProgress, (user.id, lesson_id))
    siblings = lessons_in(item.track)
    return page(
        request,
        "lesson.html",
        lesson=item,
        track=TRACKS[item.track],
        done=bool(row and row.done_at),
        next=siblings[item.number] if item.number < len(siblings) else None,
        own_deadline=_own_deadline(db, user, lesson_id),
        tomorrow=progress.today() + timedelta(days=1),
    )


@router.post("/lessons/{lesson_id}/done")
def mark_done(db: Db, user: SignedIn, lesson_id: str, done: Annotated[Literal["yes", "no"], Form()]):
    if lesson_id not in LESSON:
        raise HTTPException(404)
    row = db.get(LessonProgress, (user.id, lesson_id)) or LessonProgress(user_id=user.id, lesson_id=lesson_id)
    row.done_at = now() if done == "yes" else None
    db.add(row)
    db.commit()
    return go(f"/lessons/{lesson_id}")


# ── the learner's own due dates ──────────────────────────────────────────────


def _own_deadline(db: Session, user: User | None, item_id: str) -> Deadline | None:
    return db.scalar(select(Deadline).where(Deadline.user_id == user.id, Deadline.item_id == item_id)) if user else None


def check_due_date(due_on: date) -> None:
    if not progress.today() <= due_on <= progress.today() + timedelta(days=366):
        raise HTTPException(422, "Pick a date from today up to a year ahead.")


@router.post("/deadlines")
def set_own_deadline(db: Db, user: SignedIn, item_id: Annotated[str, Form(max_length=20)], due_on: Annotated[date, Form()]):
    if not item_exists(item_id):
        raise HTTPException(404)
    check_due_date(due_on)
    row = _own_deadline(db, user, item_id)
    if row is None:
        if len(db.scalars(select(Deadline.id).where(Deadline.user_id == user.id)).all()) >= MAX_OWN_DEADLINES:
            raise HTTPException(422, "You have a lot of due dates already. Clear some first.")
        row = Deadline(user_id=user.id, item_id=item_id)
        db.add(row)
    row.due_on = due_on
    db.commit()
    return go(progress.item_url(item_id))


@router.post("/deadlines/{deadline_id}/remove")
def remove_own_deadline(db: Db, user: SignedIn, deadline_id: str):
    row = db.scalar(select(Deadline).where(Deadline.id == deadline_id, Deadline.user_id == user.id))
    if row is None:
        raise HTTPException(404)
    db.delete(row)
    db.commit()
    return go("/")


# ── practice ─────────────────────────────────────────────────────────────────


@router.get("/practice")
def practice(request: Request, db: Db, user: SignedIn):
    tracks = progress.enrolled(db, user.id)
    done = progress.records(db, user.id)
    recent = db.scalars(
        select(PracticeSet).where(PracticeSet.user_id == user.id).order_by(PracticeSet.created_at.desc()).limit(5)
    ).all()
    return page(
        request,
        "practice.html",
        tracks=tracks,
        groups=[(TRACKS[t], challenges.list_public(t)) for t in (tracks or TRACKS)],
        records=done,
        states=progress.topic_states(done, set(tracks)),
        recent=[(s, _tally(db, s)) for s in recent],
        minutes=INTERVIEW_MINUTES,
        GOOD=progress.GOOD,
    )


@router.get("/practice/{challenge_id}")
def challenge(request: Request, db: Db, user: SignedIn, challenge_id: str):
    return _challenge_page(request, db, user, _challenge(challenge_id))


def _challenge(challenge_id: str) -> dict:
    item = CHALLENGE.get(challenge_id)
    if item is None:
        raise HTTPException(404)
    return item


def _challenge_page(
    request: Request, db: Session, user: User, item: dict, practice_set: PracticeSet | None = None, position: int = 0
):
    view = challenges.public_view(item)
    entry = practice_set.items[position] if practice_set else None
    data = {k: view.get(k) for k in ("id", "type", "graded", "starter", "tests", "packages", "hints")}
    data |= {
        "set": practice_set.id if practice_set else None,
        "endsAt": practice_set.ends_at.isoformat() if practice_set and practice_set.ends_at else None,
        "pyodide": f"/static/pyodide/{_pyodide_version()}/",
        "pythonReady": python_ready(),
    }
    return page(
        request,
        "challenge.html",
        c=view,
        track=TRACKS[item["track"]],
        review=LESSON[view["review_lesson"]],
        data=data,
        set=practice_set,
        position=position,
        reason=entry["reason"] if entry else "",
        own_deadline=None if practice_set else _own_deadline(db, user, item["id"]),
        tomorrow=progress.today() + timedelta(days=1),
    )


def _pyodide_version() -> str:
    from khanya.web import PYODIDE_VERSION

    return PYODIDE_VERSION


def python_ready() -> bool:
    return (STATIC / "pyodide" / _pyodide_version() / "pyodide.mjs").is_file()


class Submission(BaseModel):
    challenge_id: str = Field(max_length=20)
    set_id: str | None = Field(default=None, max_length=36)
    hints: int = Field(default=0, ge=0, le=9)
    choice: int | None = Field(default=None, ge=0, le=9)
    code: str = Field(default="", max_length=challenges.MAX_SUBMISSION_CHARS)
    tests_passed: int | None = Field(default=None, ge=0, le=50)
    tests_total: int | None = Field(default=None, ge=1, le=50)


def _open_set(db: Session, user: User, set_id: str, challenge_id: str) -> PracticeSet:
    found = db.scalar(select(PracticeSet).where(PracticeSet.id == set_id, PracticeSet.user_id == user.id))
    if found is None or challenge_id not in {i["challenge_id"] for i in found.items}:
        raise HTTPException(404)
    if _close_if_over(db, found):
        raise HTTPException(409, "This one is finished, so new answers don't count.")
    return found


def _live_interview_with(db: Session, user: User, challenge_id: str) -> bool:
    live = db.scalars(
        select(PracticeSet).where(
            PracticeSet.user_id == user.id,
            PracticeSet.kind == "interview",
            PracticeSet.finished_at.is_(None),
            PracticeSet.ends_at > now(),
        )
    )
    return any(challenge_id in {i["challenge_id"] for i in s.items} for s in live)


@router.post("/practice/attempts")
def attempt(body: Submission, db: Db, user: SignedIn) -> dict:
    """Grade an answer and remember how it went. The code itself is never stored."""
    security.limit("practice", user.id)
    item = _challenge(body.challenge_id)
    current = _open_set(db, user, body.set_id, body.challenge_id) if body.set_id else None
    interview = current is not None and current.kind == "interview"
    if not interview and _live_interview_with(db, user, body.challenge_id):
        raise HTTPException(409, "This question is in your interview right now. Finish that first.")

    if item["type"] == "mcq":
        if body.choice is None or body.choice >= len(item["options"]):
            raise HTTPException(422, "Choose an answer first.")
        result = challenges.grade_mcq(item, body.choice)
        fraction = float(result["passed"])
        if interview:
            result = {"passed": result["passed"], "held_back": True}
    elif item["type"] == "rubric":
        if not body.code.strip():
            raise HTTPException(422, "Write some code first.")
        result = challenges.grade_rubric(item, body.code)
        if body.code.strip() == item["starter"].strip():
            result |= {"passed": False, "score": 0.0}
        fraction = result["score"]
    else:  # Python: the tests ran in the learner's browser, and the server takes their word for it
        if body.tests_total is None or body.tests_passed is None or body.tests_passed > body.tests_total:
            raise HTTPException(422, "Run the tests first.")
        fraction = body.tests_passed / body.tests_total
        result = {"passed": fraction == 1.0}

    hints = min(body.hints, len(item.get("hints", [])))
    value = progress.score(fraction, hints, revealed=False)
    db.add(
        Attempt(user_id=user.id, set_id=body.set_id, challenge_id=item["id"], passed=result["passed"], score=value, hints=hints)
    )
    db.commit()
    return result | {"saved_score": value}


class Reveal(BaseModel):
    challenge_id: str = Field(max_length=20)
    set_id: str | None = Field(default=None, max_length=36)


@router.post("/practice/solution")
def solution(body: Reveal, db: Db, user: SignedIn) -> dict:
    security.limit("practice", user.id)
    item = _challenge(body.challenge_id)
    if _live_interview_with(db, user, item["id"]):
        raise HTTPException(409, "Solutions open when your interview ends.")
    if body.set_id:
        _open_set(db, user, body.set_id, body.challenge_id)
    already = db.scalar(
        select(Attempt.id)
        .where(Attempt.user_id == user.id, Attempt.challenge_id == item["id"], Attempt.passed.is_(True))
        .limit(1)
    )
    if not already:  # looking after you've solved it costs nothing
        db.add(Attempt(user_id=user.id, set_id=body.set_id, challenge_id=item["id"], passed=False, score=0.0, revealed=True))
        db.commit()
    return challenges.solution_view(item)


# ── quizzes and mock interviews ──────────────────────────────────────────────


@router.post("/quiz")
def start_quiz(db: Db, user: SignedIn, topic: Annotated[str, Form(max_length=40)] = ""):
    security.limit("write", user.id)
    only = next((t for t in progress.TOPICS if t.id == topic), None)
    if topic and not only:
        raise HTTPException(404)
    tracks = set(progress.enrolled(db, user.id))
    if not tracks and not only:
        return go("/courses")
    items = progress.pick_quiz(progress.records(db, user.id), tracks, now(), only=only)
    return _start(db, PracticeSet(user_id=user.id, kind="quiz", items=items))


@router.post("/interview")
def start_interview(db: Db, user: SignedIn, track: Annotated[str, Form(max_length=20)]):
    security.limit("write", user.id)
    if track not in TRACKS:
        raise HTTPException(404)
    began = now()
    return _start(
        db,
        PracticeSet(
            user_id=user.id,
            kind="interview",
            items=progress.pick_interview(track),
            created_at=began,
            ends_at=began + timedelta(minutes=INTERVIEW_MINUTES),
        ),
    )


def _start(db: Session, practice_set: PracticeSet):
    db.add(practice_set)
    db.commit()
    return go(f"/sets/{practice_set.id}")


def _own_set(db: Session, user: User, set_id: str) -> PracticeSet:
    found = db.scalar(select(PracticeSet).where(PracticeSet.id == set_id, PracticeSet.user_id == user.id))
    if found is None:
        raise HTTPException(404)
    return found


def _close_if_over(db: Session, practice_set: PracticeSet) -> bool:
    if practice_set.finished_at is None and practice_set.ends_at and practice_set.ends_at <= now():
        practice_set.finished_at = practice_set.ends_at
        db.commit()
    return practice_set.finished_at is not None


def _best(db: Session, practice_set: PracticeSet) -> dict[str, Attempt]:
    """The last answer given to each question in the set."""
    rows = db.scalars(select(Attempt).where(Attempt.set_id == practice_set.id).order_by(Attempt.created_at, Attempt.id))
    return {a.challenge_id: a for a in rows}


def _tally(db: Session, practice_set: PracticeSet) -> dict:
    answers = _best(db, practice_set)
    points = [challenges.POINTS[CHALLENGE[i["challenge_id"]]["difficulty"]] for i in practice_set.items]
    earned = sum(
        p * (answers[i["challenge_id"]].score if i["challenge_id"] in answers else 0)
        for p, i in zip(points, practice_set.items, strict=True)
    )
    return {
        "percent": round(100 * earned / sum(points)) if points else 0,
        "right": sum(a.passed for a in answers.values()),
        "of": len(practice_set.items),
    }


@router.get("/sets/{set_id}")
def show_set(request: Request, db: Db, user: SignedIn, set_id: str, q: int = 1):
    practice_set = _own_set(db, user, set_id)
    if _close_if_over(db, practice_set):
        answers = _best(db, practice_set)
        rows = [(CHALLENGE[i["challenge_id"]], answers.get(i["challenge_id"])) for i in practice_set.items]
        return page(
            request,
            "result.html",
            set=practice_set,
            rows=rows,
            tally=_tally(db, practice_set),
            review=sorted({progress.topic_of(c["id"]).lesson_id for c, a in rows if not (a and a.passed)}),
            LESSON=LESSON,
        )
    position = max(1, min(q, len(practice_set.items))) - 1
    return _challenge_page(request, db, user, CHALLENGE[practice_set.items[position]["challenge_id"]], practice_set, position)


@router.post("/sets/{set_id}/finish")
def finish_set(db: Db, user: SignedIn, set_id: str):
    practice_set = _own_set(db, user, set_id)
    if practice_set.finished_at is None:
        practice_set.finished_at = now()
        db.commit()
    return go(f"/sets/{set_id}")


@router.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(STATIC / "img" / "icon.svg", media_type="image/svg+xml")
