"""Classes: a facilitator sets work and sees how it's going, and learners join with a code."""

from __future__ import annotations

import logging
from collections import Counter
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from khanya import progress, security
from khanya.accounts import clean_name
from khanya.catalog import CHALLENGE, LESSON, TRACKS, item_exists, item_title, item_url
from khanya.coursework import KINDS, members, pieces, submissions_in, to_mark, word
from khanya.coursework import owned_class as _owned
from khanya.learning import check_due_date
from khanya.models import Attempt, Class, Deadline, LessonProgress, Membership
from khanya.web import Db, Facilitator, SignedIn, go, page

router = APIRouter()
log = logging.getLogger("khanya.classes")

MAX_CLASSES, MAX_MEMBERS, MAX_ITEMS = 30, 200, 100


@router.get("/classes")
def index(request: Request, db: Db, user: SignedIn, problem: str = ""):
    joined = db.scalars(
        select(Class).join(Membership, Membership.class_id == Class.id).where(Membership.user_id == user.id).order_by(Class.name)
    ).all()
    run = db.scalars(select(Class).where(Class.owner_id == user.id).order_by(Class.name)).all()
    return page(
        request,
        "classes.html",
        joined=joined,
        run=run,
        waiting=Counter(work.class_id for work, _ in to_mark(db, owner_id=user.id)) if run else {},
        problem="That code doesn't match a class. Check it with your facilitator." if problem == "code" else "",
    )


@router.post("/classes/join")
def join(db: Db, user: SignedIn, code: Annotated[str, Form(max_length=40)] = ""):
    security.limit("join", user.id)
    found = db.scalar(select(Class).where(Class.join_code == security.normal_code(code)))
    if found is None or found.owner_id == user.id:
        return go("/classes?problem=code")
    if not db.get(Membership, (found.id, user.id)):
        if len(db.scalars(select(Membership.user_id).where(Membership.class_id == found.id)).all()) >= MAX_MEMBERS:
            raise HTTPException(422, "That class is full.")
        db.add(Membership(class_id=found.id, user_id=user.id))
        db.commit()
    return go("/classes")


@router.post("/classes/{class_id}/leave")
def leave(db: Db, user: SignedIn, class_id: str):
    if row := db.get(Membership, (class_id, user.id)):
        db.delete(row)
        db.commit()
    return go("/classes")


# ── for facilitators ─────────────────────────────────────────────────────────


@router.post("/classes")
def create(db: Db, user: Facilitator, name: Annotated[str, Form(max_length=200)] = ""):
    name = clean_name(name)
    if not name:
        raise HTTPException(422, "Give the class a name.")
    if len(db.scalars(select(Class.id).where(Class.owner_id == user.id)).all()) >= MAX_CLASSES:
        raise HTTPException(422, "You have a lot of classes already. Delete one you no longer use.")
    created = Class(owner_id=user.id, name=name, join_code=security.random_code(8))
    db.add(created)
    db.commit()
    return go(f"/classes/{created.id}")


@router.get("/classes/{class_id}")
def open_class(request: Request, db: Db, user: SignedIn, class_id: str):
    if user.role == "facilitator" and db.scalar(select(Class.id).where(Class.id == class_id, Class.owner_id == user.id)):
        return _manage(request, db, user, class_id)
    if not db.get(Membership, (class_id, user.id)):
        raise HTTPException(404)
    work = [row for row in progress.class_work(db, user.id) if row[0].class_id == class_id]
    return page(
        request,
        "class_home.html",
        c=db.get(Class, class_id),
        work=work,
        building=next(iter(progress.class_buildings(work)), None),
        due=[d for d in progress.deadlines_for(db, user) if d.deadline_id and d.class_id == class_id],
        word=word,
        today=progress.today(),
    )


def _manage(request: Request, db: Db, user: Facilitator, class_id: str):
    owned = _owned(db, user, class_id)
    items = [
        d
        for d in db.scalars(select(Deadline).where(Deadline.class_id == owned.id).order_by(Deadline.due_on, Deadline.item_id))
        if item_exists(d.item_id)
    ]
    ids = [d.item_id for d in items]
    # Only work set in this class. What a learner does on their own stays theirs.
    done = {
        (who, what)
        for who, what in db.execute(
            select(LessonProgress.user_id, LessonProgress.lesson_id)
            .join(Membership, Membership.user_id == LessonProgress.user_id)
            .where(Membership.class_id == owned.id, LessonProgress.lesson_id.in_(ids), LessonProgress.done_at.is_not(None))
        )
    }
    done |= {
        (who, what)
        for who, what in db.execute(
            select(Attempt.user_id, Attempt.challenge_id)
            .join(Membership, Membership.user_id == Attempt.user_id)
            .where(Membership.class_id == owned.id, Attempt.challenge_id.in_(ids), Attempt.passed.is_(True))
            .distinct()
        )
    }
    return page(
        request,
        "class.html",
        c=owned,
        items=items,
        members=members(db, owned.id),
        done=done,
        work=pieces(db, owned.id),
        handed_in=submissions_in(db, owned.id),
        waiting=to_mark(db, class_id=owned.id),
        KINDS=KINDS,
        word=word,
        item_title=item_title,
        item_url=item_url,
        today=progress.today(),
        next_week=progress.today() + timedelta(days=7),
        choices=[
            (t, [x for x in LESSON.values() if x.track == t.id], [x for x in CHALLENGE.values() if x["track"] == t.id])
            for t in TRACKS.values()
        ],
    )


@router.post("/classes/{class_id}/items")
def set_work(
    db: Db, user: Facilitator, class_id: str, item_id: Annotated[str, Form(max_length=20)], due_on: Annotated[date, Form()]
):
    owned = _owned(db, user, class_id)
    if not item_exists(item_id):
        raise HTTPException(404)
    check_due_date(due_on)
    existing = db.scalars(select(Deadline).where(Deadline.class_id == owned.id)).all()
    row = next((d for d in existing if d.item_id == item_id), None)
    if row is None:
        if len(existing) >= MAX_ITEMS:
            raise HTTPException(422, "This class has a lot of work set already. Remove some first.")
        row = Deadline(class_id=owned.id, item_id=item_id)
        db.add(row)
    row.due_on = due_on
    try:
        db.commit()
    except IntegrityError:  # two clicks at once
        db.rollback()
    return go(f"/classes/{owned.id}")


@router.post("/classes/{class_id}/items/{deadline_id}/remove")
def remove_work(db: Db, user: Facilitator, class_id: str, deadline_id: str):
    owned = _owned(db, user, class_id)
    if row := db.scalar(select(Deadline).where(Deadline.id == deadline_id, Deadline.class_id == owned.id)):
        db.delete(row)
        db.commit()
    return go(f"/classes/{owned.id}")


@router.post("/classes/{class_id}/members/{user_id}/remove")
def remove_member(db: Db, user: Facilitator, class_id: str, user_id: str):
    owned = _owned(db, user, class_id)
    if row := db.get(Membership, (owned.id, user_id)):
        db.delete(row)
        db.commit()
        log.info("member removed from class %s", owned.id)
    return go(f"/classes/{owned.id}")


@router.post("/classes/{class_id}/code")
def new_code(db: Db, user: Facilitator, class_id: str):
    owned = _owned(db, user, class_id)
    owned.join_code = security.random_code(8)
    db.commit()
    return go(f"/classes/{owned.id}")


@router.post("/classes/{class_id}/delete")
def delete_class(db: Db, user: Facilitator, class_id: str):
    db.delete(_owned(db, user, class_id))
    db.commit()
    return go("/classes")
