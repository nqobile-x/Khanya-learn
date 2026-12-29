"""The coding tutor and the study helper. Both stream their answers, and neither keeps what was said."""

from __future__ import annotations

import json
import logging
import threading
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from khanya import agent, security
from khanya.coursework import open_to
from khanya.models import User
from khanya.privacy import redact
from khanya.tutor import engine
from khanya.web import Db, SignedIn, page

router = APIRouter()
log = logging.getLogger("khanya.tutor")
_slots = threading.BoundedSemaphore(8)  # answers being written at once; the rest get built-in guidance


class Ask(BaseModel):
    track: Literal["python", "java", "spring", "datascience"]
    mode: Literal["explain", "review", "teach"]
    lesson_id: str | None = Field(default=None, max_length=36)
    code: str = Field(default="", max_length=10_000)
    question: str = Field(default="", max_length=engine.MAX_QUESTION_CHARS)


@router.post("/tutor")
def tutor(ask: Ask, db: Db, user: SignedIn) -> StreamingResponse:
    security.limit("tutor", user.id)
    lesson = engine.get_lesson(ask.lesson_id, ask.track) or _class_lesson(db, user, ask)
    if ask.lesson_id and lesson is None:
        raise HTTPException(404)
    if ask.mode == "teach" and lesson is None:
        raise HTTPException(422, "Pick a lesson first.")
    if ask.mode != "teach" and not ask.code.strip():
        raise HTTPException(422, "Write or paste some code first.")

    findings = engine.lint_code(ask.code, ask.track) if ask.code.strip() and ask.mode != "teach" else []
    messages = engine.build_messages(
        language=ask.track,
        level=user.level,
        mode=ask.mode,
        code=redact(ask.code),
        lesson=lesson,
        question=redact(ask.question.strip()),
        findings=findings,
    )
    online = user.online_ai

    def offline() -> str:
        return engine.offline_for(
            language=ask.track, level=user.level, mode=ask.mode, code=ask.code, lesson=lesson, findings=findings
        )

    def stream():
        if findings:
            yield _event({"type": "checks", "items": findings})
        try:
            for event in engine.tutor_events(messages, offline, allow_online=online, slots=_slots):
                yield _event(event)
        except Exception:
            log.exception("tutor failed")
            yield _event({"type": "notice", "text": "Something went wrong on our side. Try again."})
        yield _event({"type": "done"})

    log.info("tutor asked: mode=%s track=%s online=%s", ask.mode, ask.track, online)  # never the code or the question
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class Study(BaseModel):
    message: str = Field(max_length=agent.MAX_MESSAGE)
    before: list[Turn] = Field(default=[], max_length=agent.MAX_TURNS)  # kept in the learner's page, not here


@router.get("/study")
def study(request: Request, db: Db, user: SignedIn):
    return page(request, "study.html", steps=agent.plan(agent.desk_for(db, user)), MAX_MESSAGE=agent.MAX_MESSAGE)


@router.post("/study/ask")
def study_ask(ask: Study, db: Db, user: SignedIn) -> StreamingResponse:
    security.limit("study", user.id)
    if not ask.message.strip():
        raise HTTPException(422, "Write a question first.")
    desk, online = agent.desk_for(db, user), user.online_ai  # read now: the answer never touches the database
    turns = [*(t.model_dump() for t in ask.before), {"role": "user", "content": ask.message.strip()}]

    def stream():
        try:
            for event in agent.answer(desk, turns, online=online, slots=_slots):
                yield _event(event)
        except Exception as exc:  # noqa: BLE001
            log.error("study helper failed: %s", type(exc).__name__)  # a traceback could carry the question
            yield _event({"type": "notice", "text": "Something went wrong on our side. Try again."})
        yield _event({"type": "done"})

    log.info("study helper asked: online=%s", online)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


def _class_lesson(db: Session, user: User, ask: Ask) -> dict | None:
    """A lesson their facilitator wrote, as the engine expects it. What a facilitator typed is redacted like the rest."""
    work = open_to(db, user, ask.lesson_id) if ask.lesson_id else None
    if work is None or work.kind != "lesson" or work.body["track"] != ask.track:
        return None
    return {"title": redact(work.title), "goal": redact(work.body["goal"]), "starter": redact(work.body["starter"])}


def _event(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"
