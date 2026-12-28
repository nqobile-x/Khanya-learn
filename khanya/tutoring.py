"""The coding tutor: explain, review or teach, streamed as it is written."""

from __future__ import annotations

import json
import logging
import threading
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from khanya import security
from khanya.privacy import redact
from khanya.tutor import engine
from khanya.web import SignedIn

router = APIRouter()
log = logging.getLogger("khanya.tutor")
_slots = threading.BoundedSemaphore(8)  # answers being written at once; the rest get built-in guidance


class Ask(BaseModel):
    track: Literal["python", "java", "spring", "datascience"]
    mode: Literal["explain", "review", "teach"]
    lesson_id: str | None = Field(default=None, max_length=20)
    code: str = Field(default="", max_length=10_000)
    question: str = Field(default="", max_length=engine.MAX_QUESTION_CHARS)


@router.post("/tutor")
def tutor(ask: Ask, user: SignedIn) -> StreamingResponse:
    security.limit("tutor", user.id)
    lesson = engine.get_lesson(ask.lesson_id, ask.track)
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


def _event(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"
