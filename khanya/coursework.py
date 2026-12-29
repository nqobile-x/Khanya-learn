"""Work a facilitator writes for a class: lessons, quizzes and assignments, from draft to feedback.

Everything is plain text. `code` in backticks is the only formatting, the same as the built-in lessons.

What `Coursework.body` holds:
    lesson      goal, idea, points [..], watch, starter, track
    quiz        questions [{prompt, options [..], answer (index), why}]
    assignment  instructions, starter, code (true or false), out_of
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from khanya import progress, security
from khanya.catalog import TRACKS, Lesson
from khanya.learning import check_due_date
from khanya.lesson_notes import Notes
from khanya.models import Class, Coursework, Membership, Submission, User, now
from khanya.web import Db, Facilitator, SignedIn, go, page

router = APIRouter()
log = logging.getLogger("khanya.coursework")

KINDS = {"lesson": "Lesson", "quiz": "Quiz", "assignment": "Assignment"}
MAX_PIECES, MAX_QUESTIONS, OPTIONS = 100, 20, 4
MAX_ANSWER = 10_000


async def _typed(request: Request) -> FormData:
    """The whole form, for pages whose fields depend on what was written. Files are refused."""
    return await request.form(max_files=0)


Typed = Annotated[FormData, Depends(_typed)]


# ── who may see what ─────────────────────────────────────────────────────────


def owned_class(db: Session, user: User, class_id: str) -> Class:
    """Someone else's class looks exactly like one that doesn't exist."""
    found = db.scalar(select(Class).where(Class.id == class_id, Class.owner_id == user.id))
    if found is None:
        raise HTTPException(404)
    return found


def _owned(db: Session, user: User, work_id: str) -> Coursework:
    found = db.scalar(
        select(Coursework).join(Class, Class.id == Coursework.class_id).where(Coursework.id == work_id, Class.owner_id == user.id)
    )
    if found is None:
        raise HTTPException(404)
    return found


def open_to(db: Session, user: User, work_id: str) -> Coursework | None:
    """A published piece, for someone in its class."""
    return db.scalar(
        select(Coursework)
        .join(Membership, Membership.class_id == Coursework.class_id)
        .where(Coursework.id == work_id, Membership.user_id == user.id, Coursework.published_at.is_not(None))
    )


def _for_learner(db: Session, user: User, work_id: str, kind: str) -> Coursework:
    found = open_to(db, user, work_id)
    if found is None or found.kind != kind:
        raise HTTPException(404)
    return found


def pieces(db: Session, class_id: str, published_only: bool = False) -> list[Coursework]:
    query = select(Coursework).where(Coursework.class_id == class_id).order_by(Coursework.position, Coursework.id)
    if published_only:
        query = query.where(Coursework.published_at.is_not(None))
    return list(db.scalars(query))


def as_lesson(work: Coursework) -> Lesson:
    """A class lesson in the shape of a built-in one, so the same page and the same tutor can use it."""
    b = work.body
    return Lesson(
        work.id,
        b["track"],
        work.position,
        work.title,
        f"After this lesson, you can {b['goal'].rstrip('.')}.",
        b["starter"],
        Notes(b["idea"], tuple(b["points"]), b["watch"]),
        TRACKS[b["track"]].runs_in_browser,
    )


def word(submission: Submission | None) -> str:
    """One learner's state on one piece, in a word or two."""
    if submission is None:
        return "Not yet"
    if submission.returned:
        return "To do again"
    if submission.out_of is not None and submission.marked_at:
        return f"{submission.points} of {submission.out_of}"
    return "Handed in" if "text" in submission.answer else "Done"


def finished(submission: Submission | None) -> bool:
    return submission is not None and not submission.returned


# ── reading the form ─────────────────────────────────────────────────────────


class Draft:
    """What the facilitator typed, checked. Problems are kept beside the field they belong to."""

    def __init__(self, kind: str, form) -> None:
        self.kind, self.form, self.errors = kind, form, {}
        self.title = self._line("title", 120, "Give it a title.")
        self.due_on = self._date()
        self.body = getattr(self, f"_{kind}")()

    def _text(self, name: str, limit: int, missing: str = "") -> str:
        value = str(self.form.get(name) or "").replace("\r\n", "\n").replace("\x00", "")
        value = value.strip("\n") if name == "starter" else value.strip()
        if missing and not value:
            self.errors[name] = missing
        elif len(value) > limit:
            self.errors[name] = f"Keep this under {limit} characters. It has {len(value)}."
        return value

    def _line(self, name: str, limit: int, missing: str = "") -> str:
        return " ".join(self._text(name, limit, missing).split())

    def _date(self) -> date | None:
        value = str(self.form.get("due_on") or "")
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError:
            self.errors["due_on"] = "Pick a date, or leave it empty."
            return None

    def _lesson(self) -> dict:
        track = str(self.form.get("track") or "python")
        if track not in TRACKS:
            raise HTTPException(422, "Pick a language from the list.")
        points = [" ".join(p.split()) for p in self._text("points", 3000, "Write at least one point.").split("\n") if p.strip()]
        return {
            "goal": self._line("goal", 300, "Say what learners will be able to do."),
            "idea": self._text("idea", 2000, "Explain the main idea."),
            "points": points[:12],
            "watch": self._text("watch", 1000),
            "starter": self._text("starter", 10_000),
            "track": track,
        }

    def _assignment(self) -> dict:
        out_of = str(self.form.get("out_of") or "10")
        if not (out_of.isdecimal() and out_of.isascii() and len(out_of) <= 3 and 1 <= int(out_of) <= 100):
            self.errors["out_of"] = "Pick a whole number from 1 to 100."
            out_of = "10"
        return {
            "instructions": self._text("instructions", 5000, "Say what learners must do."),
            "starter": self._text("starter", 10_000),
            "code": self.form.get("code") == "on",
            "out_of": int(out_of),
        }

    def _quiz(self) -> dict:
        questions = []
        for n in range(MAX_QUESTIONS):
            prompt = self._text(f"q{n}", 1000)
            options = [self._line(f"q{n}-{i}", 300) for i in range(OPTIONS)]
            if not prompt and not any(options):
                continue  # an empty block is one they didn't need
            answer = str(self.form.get(f"q{n}-answer") or "")
            filled = [o for o in options if o]
            if not prompt:
                self.errors[f"q{n}"] = "Write the question."
            elif len(filled) < 2:
                self.errors[f"q{n}"] = "Give at least two answers to choose from."
            elif len(set(filled)) < len(filled):
                self.errors[f"q{n}"] = "Two of these answers are the same."
            elif answer not in {str(i) for i, o in enumerate(options) if o}:
                self.errors[f"q{n}"] = "Mark which answer is right."
            right = options[int(answer)] if answer in {str(i) for i in range(OPTIONS)} else ""
            questions.append(
                {
                    "prompt": prompt,
                    "options": filled,
                    "answer": filled.index(right) if right in filled else -1,
                    "why": self._text(f"q{n}-why", 1000),
                }
            )
        if not questions:
            self.errors["q0"] = "Write at least one question."
        return {"questions": questions}


def _editor(request: Request, owned: Class, kind: str, work: Coursework | None, draft: Draft | None = None, blanks: int = 0):
    body = draft.body if draft else work.body if work else {}
    questions = body.get("questions", [])
    return page(
        request,
        "work_edit.html",
        422 if draft and draft.errors else 200,
        c=owned,
        kind=kind,
        kind_name=KINDS[kind],
        work=work,
        title=draft.title if draft else work.title if work else "",
        due_on=draft.due_on if draft else work.due_on if work else None,
        body=body,
        questions=(questions + [None] * (blanks or (1 if questions else 3)))[:MAX_QUESTIONS],
        errors=draft.errors if draft else {},
        today=progress.today(),
        OPTIONS=OPTIONS,
        MAX_QUESTIONS=MAX_QUESTIONS,
    )


def _answered(db: Session, work: Coursework) -> int:
    return db.scalar(select(func.count()).select_from(Submission).where(Submission.coursework_id == work.id)) or 0


# ── facilitators: write, publish, arrange ────────────────────────────────────


@router.get("/classes/{class_id}/new/{kind}")
def new_piece(request: Request, db: Db, user: Facilitator, class_id: str, kind: Literal["lesson", "quiz", "assignment"]):
    return _editor(request, owned_class(db, user, class_id), kind, None)


@router.post("/classes/{class_id}/new/{kind}")
def create_piece(
    request: Request, db: Db, user: Facilitator, class_id: str, kind: Literal["lesson", "quiz", "assignment"], form: Typed
):
    return _save(request, db, user, owned_class(db, user, class_id), kind, None, form)


@router.get("/work/{work_id}/edit")
def edit_piece(request: Request, db: Db, user: Facilitator, work_id: str):
    work = _owned(db, user, work_id)
    return _editor(request, db.get(Class, work.class_id), work.kind, work)


@router.post("/work/{work_id}/edit")
def save_piece(request: Request, db: Db, user: Facilitator, work_id: str, form: Typed):
    work = _owned(db, user, work_id)
    return _save(request, db, user, db.get(Class, work.class_id), work.kind, work, form)


def _save(request: Request, db: Session, user: User, owned: Class, kind: str, work: Coursework | None, form):
    security.limit("write", user.id)
    draft = Draft(kind, form)
    if form.get("then") == "more":  # one more empty question, keeping what's typed
        draft.errors = {}
        return _editor(request, owned, kind, work, draft, blanks=3)
    if draft.due_on and draft.due_on != (work.due_on if work else None):
        try:
            check_due_date(draft.due_on)
        except HTTPException as problem:
            draft.errors["due_on"] = str(problem.detail)
    if work and kind == "quiz" and draft.body != work.body and _answered(db, work):
        draft.errors["q0"] = "Learners have answered this quiz, so its questions can't change. Copy it and change the copy."
    if draft.errors:
        return _editor(request, owned, kind, work, draft)
    if work is None:
        if len(pieces(db, owned.id)) >= MAX_PIECES:
            raise HTTPException(422, "This class has a lot of work already. Delete some first.")
        work = Coursework(class_id=owned.id, kind=kind, position=_last(db, owned.id) + 1)
        db.add(work)
    work.title, work.body, work.due_on = draft.title, draft.body, draft.due_on
    if form.get("then") == "publish" and work.published_at is None:
        work.published_at = now()
    db.commit()
    return go(f"/work/{work.id}")


def _last(db: Session, class_id: str) -> int:
    return db.scalar(select(func.max(Coursework.position)).where(Coursework.class_id == class_id)) or 0


@router.post("/work/{work_id}/publish")
def publish(db: Db, user: Facilitator, work_id: str, show: Annotated[Literal["yes", "no"], Form()]):
    work = _owned(db, user, work_id)
    work.published_at = (work.published_at or now()) if show == "yes" else None
    db.commit()
    return go(f"/work/{work.id}")


@router.post("/work/{work_id}/move")
def move(db: Db, user: Facilitator, work_id: str, to: Annotated[Literal["up", "down"], Form()]):
    work = _owned(db, user, work_id)
    row = pieces(db, work.class_id)
    here = row.index(work)
    there = here + (-1 if to == "up" else 1)
    if 0 <= there < len(row):
        row[here], row[there] = row[there], row[here]
        for number, piece in enumerate(row, 1):
            piece.position = number
        db.commit()
    return go(f"/classes/{work.class_id}#work")


@router.post("/work/{work_id}/copy")
def copy(db: Db, user: Facilitator, work_id: str, class_id: Annotated[str, Form(max_length=36)]):
    """A fresh draft with nobody's answers, in this class or another one they run."""
    security.limit("write", user.id)
    work, target = _owned(db, user, work_id), owned_class(db, user, class_id)
    if len(pieces(db, target.id)) >= MAX_PIECES:
        raise HTTPException(422, "That class has a lot of work already. Delete some first.")
    title = work.title if target.id != work.class_id else f"{work.title[:113]} (copy)"
    fresh = Coursework(class_id=target.id, kind=work.kind, title=title, body=work.body, position=_last(db, target.id) + 1)
    db.add(fresh)
    db.commit()
    return go(f"/work/{fresh.id}/edit")


@router.post("/work/{work_id}/delete")
def delete(db: Db, user: Facilitator, work_id: str):
    work = _owned(db, user, work_id)
    class_id = work.class_id
    db.delete(work)
    db.commit()
    return go(f"/classes/{class_id}#work")


# ── facilitators: mark and give feedback ─────────────────────────────────────


def _member_submission(db: Session, work: Coursework, user_id: str) -> tuple[User, Submission]:
    """Only while the learner is in the class. Leaving it closes this door."""
    found = db.execute(
        select(User, Submission)
        .join(Submission, Submission.user_id == User.id)
        .join(Membership, (Membership.user_id == User.id) & (Membership.class_id == work.class_id))
        .where(Submission.coursework_id == work.id, User.id == user_id)
    ).first()
    if found is None:
        raise HTTPException(404)
    return found._tuple()


@router.get("/work/{work_id}/learners/{user_id}")
def marking(request: Request, db: Db, user: Facilitator, work_id: str, user_id: str):
    work = _owned(db, user, work_id)
    learner, submission = _member_submission(db, work, user_id)
    return _marking_page(request, db, work, learner, submission)


def _marking_page(
    request: Request,
    db: Session,
    work: Coursework,
    learner: User,
    submission: Submission,
    error: str = "",
    typed: dict | None = None,
):
    return page(
        request,
        "work_mark.html",
        422 if error else 200,
        work=work,
        c=db.get(Class, work.class_id),
        learner=learner,
        s=submission,
        late=was_late(work, submission),
        waiting=[row for row in to_mark(db, class_id=work.class_id) if (row[0].id, row[1].id) != (work.id, learner.id)],
        error=error,
        typed=typed or {"points": submission.points, "feedback": submission.feedback if submission.marked_at else ""},
        word=word,
    )


@router.post("/work/{work_id}/learners/{user_id}")
def mark(
    request: Request,
    db: Db,
    user: Facilitator,
    work_id: str,
    user_id: str,
    then: Annotated[Literal["mark", "return"], Form()],
    points: Annotated[str, Form(max_length=5)] = "",
    feedback: Annotated[str, Form(max_length=5000)] = "",
    read: Annotated[str, Form(max_length=40)] = "",
):
    work = _owned(db, user, work_id)
    learner, submission = _member_submission(db, work, user_id)
    feedback = feedback.replace("\r\n", "\n").replace("\x00", "").strip()
    problem = ""
    if len(feedback) > 4000:
        problem = "Keep the feedback under 4000 characters."
    newer = read and read != submission.handed_in_at.isoformat()
    if then == "return":
        if not feedback:
            problem = "Say what to change before you hand it back."
        submission.returned, submission.marked_at = True, now()
        if work.kind == "assignment":
            submission.points = submission.out_of = None
    elif work.kind == "assignment":
        out_of = work.body["out_of"]
        if points.isascii() and points.isdecimal() and int(points) <= out_of:
            submission.points, submission.out_of = int(points), out_of
        else:
            problem = f"Give a whole number from 0 to {out_of}."
        submission.returned, submission.marked_at = False, now()
    if newer:
        problem = f"{learner.display_name} handed in a newer version while this page was open. Read it, then mark it."
    submission.feedback = feedback[:4000]
    if problem:
        db.rollback()
        return _marking_page(request, db, work, learner, submission, problem, {"points": points, "feedback": feedback})
    db.commit()
    waiting = to_mark(db, class_id=work.class_id)
    return go(f"/work/{waiting[0][0].id}/learners/{waiting[0][1].id}" if waiting else f"/classes/{work.class_id}#progress")


def to_mark(db: Session, *, class_id: str | None = None, owner_id: str | None = None) -> list[tuple[Coursework, User]]:
    """Assignments handed in and not marked yet, oldest first."""
    query = (
        select(Coursework, User)
        .join(Submission, Submission.coursework_id == Coursework.id)
        .join(User, User.id == Submission.user_id)
        .join(Membership, (Membership.user_id == User.id) & (Membership.class_id == Coursework.class_id))
        .where(Coursework.kind == "assignment", Submission.marked_at.is_(None))
        .order_by(Submission.handed_in_at)
    )
    if class_id:
        query = query.where(Coursework.class_id == class_id)
    if owner_id:
        query = query.join(Class, Class.id == Coursework.class_id).where(Class.owner_id == owner_id)
    return [row._tuple() for row in db.execute(query)]


def was_late(work: Coursework, submission: Submission) -> bool:
    return bool(work.due_on and submission.handed_in_at.astimezone(progress.zone()).date() > work.due_on)


@router.get("/classes/{class_id}/marks.csv")
def marks_file(db: Db, user: Facilitator, class_id: str) -> Response:
    owned = owned_class(db, user, class_id)
    row = pieces(db, owned.id, published_only=True)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Name", "Username", *(_cell(f"{w.title} ({KINDS[w.kind].lower()})") for w in row)])
    done = submissions_in(db, owned.id)
    for m in members(db, owned.id):
        writer.writerow([_cell(m.display_name), _cell(m.username), *(word(done.get((w.id, m.id))) for w in row)])
    return Response(
        "\ufeff" + out.getvalue(),  # the mark at the front tells Excel that names may have accents
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="marks.csv"'},
    )


def _cell(text: str) -> str:
    """A name such as =HYPERLINK(...) would run as a formula in Excel. A quote in front keeps it as text."""
    return f"'{text}" if text[:1] in "=+-@\t\r" else text


def members(db: Session, class_id: str):
    return db.execute(
        select(User.id, User.display_name, User.username)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.class_id == class_id)
        .order_by(User.display_name, User.username)
    ).all()


def submissions_in(db: Session, class_id: str) -> dict[tuple[str, str], Submission]:
    rows = db.scalars(
        select(Submission)
        .join(Coursework, Coursework.id == Submission.coursework_id)
        .join(Membership, (Membership.class_id == Coursework.class_id) & (Membership.user_id == Submission.user_id))
        .where(Coursework.class_id == class_id)
    )
    return {(s.coursework_id, s.user_id): s for s in rows}


# ── everyone: open it ────────────────────────────────────────────────────────


@router.get("/work/{work_id}")
def show(request: Request, db: Db, user: SignedIn, work_id: str):
    work = open_to(db, user, work_id)
    owner = work is None and user.role == "facilitator"
    if work is None:
        if not owner:
            raise HTTPException(404)
        work = _owned(db, user, work_id)
    mine = None if owner else db.get(Submission, (work.id, user.id))
    context = {
        "work": work,
        "c": db.get(Class, work.class_id),
        "owner": owner,
        "mine": mine,
        "kind_name": KINDS[work.kind],
        "error": "",
        "typed": None,
    }
    if owner:
        row = pieces(db, work.class_id)
        context |= {
            "answered": _answered(db, work),
            "classes": db.scalars(select(Class).where(Class.owner_id == user.id).order_by(Class.name)).all(),
            "first": row[0] is work,
            "last": row[-1] is work,
        }
    if work.kind == "lesson":
        item = as_lesson(work)
        following = [w for w in pieces(db, work.class_id, published_only=True) if w.position > work.position]
        context |= {
            "lesson": item,
            "track": TRACKS[item.track],
            "done": finished(mine),
            "next": following[0] if following else None,
        }
        return page(request, "work_lesson.html", **context)
    return _task_page(request, context)


def _task_page(request: Request, context: dict, error: str = "", typed: dict | None = None):
    mine, work = context["mine"], context["work"]
    return page(
        request,
        "work_task.html",
        422 if error else 200,
        **(context | {"error": error, "typed": typed}),
        open=mine is None or mine.returned or (work.kind == "assignment" and mine.marked_at is None),
        late=bool(work.due_on and work.due_on < progress.today()),
        word=word,
        MAX_ANSWER=MAX_ANSWER,
    )


# ── learners: do it and hand it in ───────────────────────────────────────────


@router.post("/work/{work_id}/done")
def lesson_done(db: Db, user: SignedIn, work_id: str, done: Annotated[Literal["yes", "no"], Form()]):
    work = _for_learner(db, user, work_id, "lesson")
    row = db.get(Submission, (work.id, user.id))
    if done == "yes" and row is None:
        db.add(Submission(coursework_id=work.id, user_id=user.id, answer={}))
    elif done == "no" and row:
        db.delete(row)
    _commit_once(db)
    return go(f"/work/{work.id}")


@router.post("/work/{work_id}/hand-in")
def hand_in(request: Request, db: Db, user: SignedIn, work_id: str, form: Typed):
    security.limit("write", user.id)
    work = open_to(db, user, work_id)
    if work is None or work.kind == "lesson":
        raise HTTPException(404)
    mine = db.get(Submission, (work.id, user.id))
    context = {
        "work": work,
        "c": db.get(Class, work.class_id),
        "owner": False,
        "mine": mine,
        "kind_name": KINDS[work.kind],
    }
    if work.kind == "quiz":
        if mine and not mine.returned:
            raise HTTPException(409, "You've already answered this quiz.")
        questions = work.body["questions"]
        choices = [_choice(form.get(f"q{n}"), len(q["options"])) for n, q in enumerate(questions)]
        if None in choices:
            left = choices.count(None)
            text = f"{left} question{'s' if left > 1 else ''} still need{'' if left > 1 else 's'} an answer."
            return _task_page(request, context, text, {"choices": choices})
        values = {
            "answer": {"choices": choices},
            "points": sum(c == q["answer"] for c, q in zip(choices, questions, strict=True)),
            "out_of": len(questions),
            "marked_at": now(),
        }
    else:
        if mine and mine.marked_at and not mine.returned:
            raise HTTPException(409, "This has been marked, so it can't change now.")
        text = str(form.get("text") or "").replace("\r\n", "\n").replace("\x00", "").strip("\n")
        if not text.strip() or text.strip() == work.body["starter"].strip():
            return _task_page(request, context, "Write your answer before you hand it in.", {"text": text})
        if len(text) > MAX_ANSWER:
            return _task_page(
                request,
                context,
                f"Keep it under {MAX_ANSWER} characters. This has {len(text)}.",
                {"text": text[: MAX_ANSWER * 2]},
            )
        values = {"answer": {"text": text}, "points": None, "out_of": None, "marked_at": None}
    row = mine or Submission(coursework_id=work.id, user_id=user.id)
    for name, value in values.items():
        setattr(row, name, value)
    row.returned, row.handed_in_at = False, now()
    db.add(row)
    _commit_once(db)
    return go(f"/work/{work.id}")


def _commit_once(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:  # sent twice at the same moment, so the first one counts
        db.rollback()


def _choice(value, options: int) -> int | None:
    text = str(value or "")
    return int(text) if len(text) == 1 and text.isascii() and text.isdecimal() and int(text) < options else None
