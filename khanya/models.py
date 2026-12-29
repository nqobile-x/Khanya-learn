"""Tables. The only personal details held are a username, a display name and learning activity."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, String, TypeDecorator, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def now() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid.uuid4())


class UTCDateTime(TypeDecorator):
    """SQLite drops time zones, so put UTC back on the way out."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, _dialect):
        return value.replace(tzinfo=UTC) if value is not None and value.tzinfo is None else value


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime, date: Date}


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('learner', 'facilitator')", name="role_known"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(30), unique=True)  # always stored in lower case
    display_name: Mapped[str] = mapped_column(String(60))
    password_hash: Mapped[str] = mapped_column(String(255))
    recovery_hash: Mapped[str] = mapped_column(String(64))
    role: Mapped[str] = mapped_column(String(12), default="learner")
    level: Mapped[str] = mapped_column(String(12), default="beginner")
    online_ai: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=now)
    last_active_at: Mapped[datetime] = mapped_column(default=now, index=True)


class LoginSession(Base):
    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)  # never the token itself
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(default=now)
    last_seen_at: Mapped[datetime] = mapped_column(default=now)


class Enrolment(Base):
    __tablename__ = "enrolments"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    track: Mapped[str] = mapped_column(String(20), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(default=now)


class LessonProgress(Base):
    __tablename__ = "lesson_progress"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    lesson_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    opened_at: Mapped[datetime] = mapped_column(default=now)
    done_at: Mapped[datetime | None] = mapped_column(default=None)


class PracticeSet(Base):
    """A quiz or a timed mock interview: a fixed list of challenges."""

    __tablename__ = "practice_sets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12))  # quiz | interview
    items: Mapped[list] = mapped_column(JSON)  # [{"challenge_id": ..., "reason": ...}]
    created_at: Mapped[datetime] = mapped_column(default=now)
    ends_at: Mapped[datetime | None] = mapped_column(default=None)
    finished_at: Mapped[datetime | None] = mapped_column(default=None)


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (Index("ix_attempts_user_challenge", "user_id", "challenge_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    set_id: Mapped[str | None] = mapped_column(ForeignKey("practice_sets.id", ondelete="SET NULL"), default=None, index=True)
    challenge_id: Mapped[str] = mapped_column(String(20))
    passed: Mapped[bool]
    score: Mapped[float] = mapped_column(Float)  # 0 to 1, after hints
    hints: Mapped[int] = mapped_column(default=0)
    revealed: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=now)


class Class(Base):
    __tablename__ = "classes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    join_code: Mapped[str] = mapped_column(String(12), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=now)
    owner: Mapped[User] = relationship()


class Membership(Base):
    __tablename__ = "memberships"

    class_id: Mapped[str] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    joined_at: Mapped[datetime] = mapped_column(default=now)


class Coursework(Base):
    """A lesson, quiz or assignment that a facilitator wrote for one class. Learners see it once it's published."""

    __tablename__ = "coursework"
    __table_args__ = (CheckConstraint("kind IN ('lesson', 'quiz', 'assignment')", name="kind_known"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    class_id: Mapped[str] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12))
    title: Mapped[str] = mapped_column(String(120))
    position: Mapped[int]
    body: Mapped[dict] = mapped_column(JSON)  # its shape depends on the kind: see khanya/coursework.py
    due_on: Mapped[date | None] = mapped_column(default=None)
    published_at: Mapped[datetime | None] = mapped_column(default=None)
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)


class Submission(Base):
    """What one learner did with one piece of class work: finished a lesson, answered a quiz, handed in an assignment."""

    __tablename__ = "submissions"

    coursework_id: Mapped[str] = mapped_column(ForeignKey("coursework.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    answer: Mapped[dict] = mapped_column(JSON)  # {} for a lesson, {"choices": [...]} or {"text": "..."}
    points: Mapped[int | None] = mapped_column(default=None)
    out_of: Mapped[int | None] = mapped_column(default=None)
    feedback: Mapped[str] = mapped_column(String(4000), default="")
    returned: Mapped[bool] = mapped_column(default=False)  # handed back to do again
    handed_in_at: Mapped[datetime] = mapped_column(default=now)
    marked_at: Mapped[datetime | None] = mapped_column(default=None)


class Deadline(Base):
    """Something due: set by a facilitator for a class, or by a learner for themself."""

    __tablename__ = "deadlines"
    __table_args__ = (
        CheckConstraint("(class_id IS NULL) <> (user_id IS NULL)", name="one_owner"),
        UniqueConstraint("class_id", "item_id", name="once_per_class"),
        UniqueConstraint("user_id", "item_id", name="once_per_user"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    class_id: Mapped[str | None] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"), default=None)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), default=None)
    item_id: Mapped[str] = mapped_column(String(20))  # a lesson id or a challenge id; the two never overlap
    due_on: Mapped[date]
