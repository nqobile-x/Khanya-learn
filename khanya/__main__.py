"""Command line: python -m khanya <command>"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import logging
import os
import re
import shutil
import sys
import urllib.request
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ("numpy", "pandas", "python-dateutil", "pytz", "six")  # what the challenges import
CDN = "https://cdn.jsdelivr.net/pyodide/v{version}/full/"
# SHA-256 of the Pyodide 314.0.8 release files. pyodide-lock.json then vouches for the packages.
CORE = {
    "pyodide.mjs": "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70",
    "pyodide.asm.mjs": "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972",
    "pyodide.asm.wasm": "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329",
    "python_stdlib.zip": "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28",
    "pyodide-lock.json": "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010",
}


def migrate() -> None:
    from alembic import command
    from alembic.config import Config

    config = Config()
    config.set_main_option("script_location", str(ROOT / "migrations"))
    command.upgrade(config, "head")


def get_python(source: str | None) -> None:
    """Fetch the in-browser Python once, checking every file, so learners load it from this site and no other."""
    from khanya.web import PYODIDE_VERSION, STATIC

    folder = STATIC / "pyodide" / PYODIDE_VERSION
    folder.mkdir(parents=True, exist_ok=True)

    def fetch(name: str, expected: str) -> None:
        target = folder / name
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
            return
        if source:
            data = (Path(source) / name).read_bytes()
        else:
            print(f"Downloading {name}")
            with urllib.request.urlopen(CDN.format(version=PYODIDE_VERSION) + name, timeout=120) as response:  # noqa: S310 - fixed https address
                data = response.read()
        if hashlib.sha256(data).hexdigest() != expected:
            sys.exit(
                f"{name} is not the file we expected, so nothing was installed. Try again, and don't use it if this keeps happening."
            )
        target.write_bytes(data)
        if name.endswith((".wasm", ".mjs", ".json")):  # the rest is already compressed
            Path(f"{target}.gz").write_bytes(gzip.compress(data, 9, mtime=0))

    for name, digest in CORE.items():
        fetch(name, digest)
    lock = json.loads((folder / "pyodide-lock.json").read_text("utf-8"))["packages"]
    for name in PACKAGES:
        fetch(lock[name]["file_name"], lock[name]["sha256"])
    for old in (STATIC / "pyodide").iterdir():
        if old.is_dir() and old.name != PYODIDE_VERSION and re.fullmatch(r"\d+\.\d+\.\d+", old.name):
            shutil.rmtree(old)
    print(f"Python {PYODIDE_VERSION} is ready in {folder}")


def dev(port: int) -> None:
    import uvicorn

    os.environ["KHANYA_ENV"] = "development"
    migrate()
    print(f"\nOpen http://localhost:{port}\n")
    uvicorn.run(
        "khanya.app:create_app", factory=True, host="127.0.0.1", port=port, reload=True, reload_dirs=[str(ROOT / "khanya")]
    )


def make_facilitator(username: str) -> None:
    from khanya.accounts import user_named
    from khanya.db import new_session

    with new_session() as db:
        user = user_named(db, username)
        if user is None:
            sys.exit("Nobody has that username. They need to create their account first.")
        user.role = "facilitator"
        db.commit()
    print(f"{username} can now run classes.")


def purge(months: int) -> None:
    """Delete accounts nobody has used for a while. POPIA says not to keep people's information longer than needed."""
    from sqlalchemy import delete

    from khanya.db import new_session
    from khanya.models import LoginSession, User, now
    from khanya.security import ABSOLUTE

    with new_session() as db:
        db.execute(delete(LoginSession).where(LoginSession.created_at < now() - ABSOLUTE))
        removed = db.execute(delete(User).where(User.last_active_at < now() - timedelta(days=round(months * 30.44)))).rowcount
        db.commit()
    print(f"Removed {removed} account(s) unused for {months} months.")


def demo() -> None:
    """Made-up people, for trying things out on your own machine."""
    import secrets

    from khanya.accounts import create_user
    from khanya.db import new_session
    from khanya.models import Attempt, Class, Coursework, Deadline, Enrolment, LessonProgress, Membership, Submission, now
    from khanya.progress import today
    from khanya.security import random_code

    if os.getenv("KHANYA_ENV") != "development":
        sys.exit("Demo data is for development only. Set KHANYA_ENV=development first.")
    tag, password = secrets.token_hex(2), secrets.token_urlsafe(12)
    with new_session() as db:
        teacher, _ = create_user(db, f"demo-facilitator-{tag}", "Naledi (demo)", password, role="facilitator")
        group = Class(owner_id=teacher.id, name="Saturday coders (demo)", join_code=random_code(8))
        db.add(group)
        db.flush()
        learners = []
        for index, name in enumerate(("Lwazi", "Aisha", "Pieter")):
            learner, _ = create_user(db, f"demo-{name.lower()}-{tag}", f"{name} (demo)", password)
            learners.append(learner)
            db.add(Membership(class_id=group.id, user_id=learner.id))
            db.add_all(Enrolment(user_id=learner.id, track=t) for t in ("python", "java")[: 2 - index % 2])
            for n in range(1, 6 - index):
                opened = now() - timedelta(days=9 - n)
                db.add(
                    LessonProgress(
                        user_id=learner.id, lesson_id=f"python-{n}", opened_at=opened, done_at=None if n == 5 - index else opened
                    )
                )
            for days, challenge, value in ((8, "py-1", 1.0), (6, "py-3", 0.25), (5, "py-9", 1.0), (2, "jv-2", 0.0)):
                db.add(
                    Attempt(
                        user_id=learner.id,
                        challenge_id=challenge,
                        passed=value == 1.0,
                        score=value,
                        created_at=now() - timedelta(days=days),
                    )
                )
        for item, days in (("python-3", -2), ("py-2", 1), ("python-5", 6), ("java-2", 12)):
            db.add(Deadline(class_id=group.id, item_id=item, due_on=today() + timedelta(days=days)))
        lesson = Coursework(
            class_id=group.id,
            kind="lesson",
            title="Counting taxis with a loop",
            position=1,
            published_at=now(),
            body={
                "goal": "count things in a list with a loop",
                "idea": "A counter starts at zero. Each time round the loop, `count += 1` adds one when you see what you want.",
                "points": ["Start the counter before the loop", "Change it inside the loop", "Read it after the loop"],
                "watch": "If you set `count = 0` inside the loop, it starts again every time.",
                "track": "python",
                "starter": 'taxis = ["Soweto", "Sandton", "Soweto"]\ncount = 0\nfor place in taxis:\n    if place == "Soweto":\n        count += 1\nprint(count)\n',
            },
        )
        quiz = Coursework(
            class_id=group.id,
            kind="quiz",
            title="Loop check",
            position=2,
            due_on=today() + timedelta(days=2),
            published_at=now(),
            body={
                "questions": [
                    {
                        "prompt": "Where should `count = 0` go?",
                        "options": ["Before the loop", "Inside the loop", "After the loop"],
                        "answer": 0,
                        "why": "It must be ready before the loop starts, and it must only happen once.",
                    },
                    {
                        "prompt": "How many times does `for n in range(3)` go round?",
                        "options": ["2", "3", "4"],
                        "answer": 1,
                        "why": "It counts 0, 1 and 2.",
                    },
                ]
            },
        )
        task = Coursework(
            class_id=group.id,
            kind="assignment",
            title="Count your own list",
            position=3,
            due_on=today() + timedelta(days=5),
            published_at=now(),
            body={
                "instructions": "Make a list of at least five things you saw today. Count how many times one of them appears.\n\nPrint the answer in a sentence.",
                "starter": "seen = []\n",
                "code": True,
                "out_of": 10,
            },
        )
        db.add_all([lesson, quiz, task])
        db.flush()
        first, second, _ = learners
        db.add_all(
            [
                Submission(coursework_id=lesson.id, user_id=first.id, answer={}),
                Submission(
                    coursework_id=quiz.id, user_id=first.id, answer={"choices": [0, 2]}, points=1, out_of=2, marked_at=now()
                ),
                Submission(
                    coursework_id=task.id,
                    user_id=first.id,
                    answer={"text": 'seen = ["dog", "bus", "dog", "tree", "dog"]\nprint("I saw", seen.count("dog"), "dogs")'},
                ),
                Submission(
                    coursework_id=task.id,
                    user_id=second.id,
                    answer={"text": 'seen = ["bus", "bus"]\nprint(seen)'},
                    feedback="Good start. Your list needs five things, and the answer must be a sentence.",
                    returned=True,
                ),
            ]
        )
        db.commit()
    print(
        f"Sign in as demo-facilitator-{tag}, demo-lwazi-{tag}, demo-aisha-{tag} or demo-pieter-{tag}\nPassword for all of them: {password}"
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(prog="python -m khanya")
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("dev", help="run on this machine and reload when code changes")
    start.add_argument("--port", type=int, default=8000)
    commands.add_parser("migrate", help="bring the database up to date")
    python = commands.add_parser("get-python", help="download the Python that runs in learners' browsers")
    python.add_argument("--from", dest="source", help="copy from this folder instead of downloading")
    promote = commands.add_parser("make-facilitator", help="let someone run classes")
    promote.add_argument("username")
    clear = commands.add_parser("purge", help="delete accounts nobody uses")
    clear.add_argument("--months", type=int, default=24)
    commands.add_parser("demo", help="add made-up people to try things with")
    args = parser.parse_args()
    if args.command == "purge" and args.months < 6:
        parser.error("--months must be 6 or more")
    {
        "dev": lambda: dev(args.port),
        "migrate": migrate,
        "get-python": lambda: get_python(args.source),
        "make-facilitator": lambda: make_facilitator(args.username),
        "purge": lambda: purge(args.months),
        "demo": demo,
    }[args.command]()


if __name__ == "__main__":
    main()
