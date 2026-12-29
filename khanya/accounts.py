"""Signing up, signing in, recovering an account, and the learner's control over their own data."""

from __future__ import annotations

import logging
import re
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from khanya import security
from khanya.catalog import TRACKS
from khanya.models import (
    Attempt,
    Class,
    Coursework,
    Deadline,
    Enrolment,
    LessonProgress,
    Membership,
    PracticeSet,
    Submission,
    User,
    now,
)
from khanya.web import Db, MaybeUser, SignedIn, go, page, safe_next

router = APIRouter()
log = logging.getLogger("khanya.accounts")

_USERNAME = re.compile(r"[a-z0-9][a-z0-9_.\-]{2,29}")
Text = Annotated[str, Form(max_length=200)]


def clean_name(value: str) -> str:
    return re.sub(r"\s+", " ", "".join(ch for ch in value if ch.isprintable())).strip()[:60]


def create_user(db: Session, username: str, display_name: str, password: str, role: str = "learner") -> tuple[User, str]:
    code = security.new_recovery_code()
    user = User(
        username=username,
        display_name=display_name,
        password_hash=security.hash_password(password),
        recovery_hash=security.digest(security.normal_code(code)),
        role=role,
    )
    db.add(user)
    db.flush()
    return user, code


def user_named(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username.strip().lower()))


@router.get("/signup")
def signup_page(request: Request, user: MaybeUser):
    return go("/") if user else page(request, "signup.html", form={}, errors={})


@router.post("/signup")
def signup(request: Request, db: Db, username: Text = "", display_name: Text = "", password: Text = "", adult: Text = ""):
    username, display_name = username.strip().lower(), clean_name(display_name)
    if adult == "no":  # checked first, and nothing about the visitor is kept
        return page(request, "under18.html")
    errors = {}
    if not _USERNAME.fullmatch(username):
        errors["username"] = "Use 3 to 30 letters, numbers, dots, dashes or underscores, starting with a letter or number."
    if not display_name:
        errors["display_name"] = "Tell us what to call you. A first name or nickname is enough."
    if problem := security.password_problem(password, username):
        errors["password"] = problem
    if adult != "yes":
        errors["adult"] = "Choose one to carry on."
    if not errors:
        security.limit("signup-ip", security.client_ip(request))
        try:
            user, code = create_user(db, username, display_name, password)
            response = page(request, "recovery_code.html", user=user, code=code, new=True)
            security.start_session(db, response, user)
            db.commit()
            log.info("account created: %s", user.id)
            return response
        except IntegrityError:
            db.rollback()
            errors["username"] = "That username is taken. Try another."
    return page(
        request, "signup.html", 422, form={"username": username, "display_name": display_name, "adult": adult}, errors=errors
    )


@router.get("/signin")
def signin_page(request: Request, user: MaybeUser, next: str = "/"):  # noqa: A002 - the name people see in the address
    return go(safe_next(next)) if user else page(request, "signin.html", form={}, error="", next=safe_next(next))


@router.post("/signin")
def signin(request: Request, db: Db, username: Text = "", password: Text = "", next: Text = "/"):  # noqa: A002
    username = username.strip().lower()
    security.limit("auth-ip", security.client_ip(request))
    security.limit("auth-user", username[:30])
    user = user_named(db, username)
    if not security.verify_password(user, password):
        log.warning("sign-in failed for %s", user.id if user else "unknown username")
        return page(
            request,
            "signin.html",
            401,
            form={"username": username},
            error="That username and password don't match.",
            next=safe_next(next),
        )
    security.LIMITS["auth-user"].forget(username[:30])
    response = go(safe_next(next))
    security.start_session(db, response, user)
    user.last_active_at = now()
    db.commit()
    log.info("signed in: %s", user.id)
    return response


@router.post("/signout")
def signout(request: Request, db: Db):
    response = go("/")
    security.end_session(db, request, response)
    db.commit()
    response.headers["Clear-Site-Data"] = '"storage"'  # drops code drafts kept in this browser
    return response


@router.get("/recover")
def recover_page(request: Request):
    return page(request, "recover.html", form={}, errors={})


@router.post("/recover")
def recover(request: Request, db: Db, username: Text = "", code: Text = "", password: Text = ""):
    username = username.strip().lower()
    security.limit("auth-ip", security.client_ip(request))
    security.limit("auth-user", f"recover:{username[:30]}")
    user = user_named(db, username)
    matches = security.check_recovery(user, code)
    errors = {}
    if not matches:
        errors["code"] = "That username and recovery code don't match."
    elif problem := security.password_problem(password, username):
        errors["password"] = problem
    if errors:
        return page(request, "recover.html", 422, form={"username": username, "code": code if matches else ""}, errors=errors)
    fresh = security.new_recovery_code()
    user.password_hash = security.hash_password(password)
    user.recovery_hash = security.digest(security.normal_code(fresh))
    security.end_all_sessions(db, user)
    response = page(request, "recovery_code.html", user=user, code=fresh, new=False)
    security.start_session(db, response, user)
    db.commit()
    log.warning("password reset with recovery code: %s", user.id)
    return response


# ── the account page ─────────────────────────────────────────────────────────


def _account(request: Request, user: User, status: int = 200, **extra):
    return page(request, "account.html", status, **{"saved": "", "errors": {}, **extra})


@router.get("/account")
def account(request: Request, user: SignedIn, saved: str = ""):
    return _account(request, user, saved=saved if saved in {"settings", "password", "sessions"} else "")


@router.post("/account/settings")
def save_settings(request: Request, db: Db, user: SignedIn, display_name: Text = "", level: Text = "", online_ai: Text = ""):
    name = clean_name(display_name)
    if not name:
        return _account(request, user, 422, errors={"display_name": "Tell us what to call you."})
    if level not in {"beginner", "experienced"}:
        raise HTTPException(422)
    user.display_name, user.level, user.online_ai = name, level, online_ai == "on"
    db.commit()
    return go("/account?saved=settings")


@router.post("/account/password")
def change_password(request: Request, db: Db, user: SignedIn, current: Text = "", password: Text = ""):
    security.limit("auth-user", f"change:{user.id}")
    if not security.verify_password(user, current):
        return _account(request, user, 422, errors={"current": "That isn't your current password."})
    if problem := security.password_problem(password, user.username):
        return _account(request, user, 422, errors={"password": problem})
    user.password_hash = security.hash_password(password)
    security.end_all_sessions(db, user)  # anyone else signed in as them is out
    response = go("/account?saved=password")
    security.start_session(db, response, user)
    db.commit()
    log.warning("password changed: %s", user.id)
    return response


@router.post("/account/sessions")
def sign_out_everywhere(request: Request, db: Db, user: SignedIn):
    security.end_all_sessions(db, user)
    response = go("/account?saved=sessions")
    security.start_session(db, response, user)
    db.commit()
    return response


def everything_about(db: Session, user: User) -> dict:
    def rows(model, *fields, where=None):
        found = db.scalars(select(model).where(model.user_id == user.id if where is None else where))
        return [{f: getattr(r, f) for f in fields} for r in found]

    return {
        "account": {
            f: getattr(user, f)
            for f in ("username", "display_name", "role", "level", "online_ai", "created_at", "last_active_at")
        },
        "courses": rows(Enrolment, "track", "started_at"),
        "lessons": rows(LessonProgress, "lesson_id", "opened_at", "done_at"),
        "practice": rows(Attempt, "challenge_id", "passed", "score", "hints", "revealed", "created_at"),
        "quizzes_and_interviews": rows(PracticeSet, "kind", "items", "created_at", "ends_at", "finished_at"),
        "your_deadlines": rows(Deadline, "item_id", "due_on"),
        "classes_joined": [
            {"class": name, "joined_at": joined}
            for name, joined in db.execute(
                select(Class.name, Membership.joined_at)
                .join(Membership, Membership.class_id == Class.id)
                .where(Membership.user_id == user.id)
            )
        ],
        "class_work": [
            {
                "class": name,
                "title": w.title,
                "answer": s.answer,
                "points": s.points,
                "out_of": s.out_of,
                "feedback": s.feedback,
                "handed_in_at": s.handed_in_at,
                "marked_at": s.marked_at,
            }
            for s, w, name in db.execute(
                select(Submission, Coursework, Class.name)
                .join(Coursework, Coursework.id == Submission.coursework_id)
                .join(Class, Class.id == Coursework.class_id)
                .where(Submission.user_id == user.id)
            )
        ],
        "work_you_wrote": [
            {"class": name, "kind": w.kind, "title": w.title, "body": w.body, "due_on": w.due_on}
            for w, name in db.execute(
                select(Coursework, Class.name).join(Class, Class.id == Coursework.class_id).where(Class.owner_id == user.id)
            )
        ],
        "classes_run": rows(Class, "name", "created_at", where=Class.owner_id == user.id),
    }


@router.get("/account/export")
def export(db: Db, user: SignedIn) -> Response:
    from fastapi.encoders import jsonable_encoder

    return JSONResponse(
        jsonable_encoder(everything_about(db, user)),
        headers={"Content-Disposition": 'attachment; filename="khanya-learn-my-data.json"'},
    )


@router.post("/account/delete")
def delete_account(request: Request, db: Db, user: SignedIn, current: Text = ""):
    security.limit("auth-user", f"change:{user.id}")
    if not security.verify_password(user, current):
        return _account(request, user, 422, errors={"delete": "That isn't your password, so nothing was deleted."})
    log.warning("account deleted: %s", user.id)
    db.delete(user)  # every other table follows through ON DELETE CASCADE
    db.commit()
    response = page(request, "goodbye.html", user=None)
    security.clear_cookie(response)
    return response


@router.get("/privacy")
def privacy(request: Request, user: MaybeUser):
    from khanya.config import settings

    return page(request, "privacy.html", contact=settings().privacy_contact)


@router.post("/courses/{track}/start")
def start_course(track: str, db: Db, user: SignedIn):
    if track not in TRACKS:
        raise HTTPException(404)
    if not db.get(Enrolment, (user.id, track)):
        db.add(Enrolment(user_id=user.id, track=track))
        db.commit()
    return go(f"/courses/{track}")


@router.post("/courses/{track}/stop")
def stop_course(track: str, db: Db, user: SignedIn):
    if row := db.get(Enrolment, (user.id, track)):
        db.delete(row)
        db.commit()
    return go("/courses")
