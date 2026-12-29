# Khanya Learn

**Learn bright. Build your future.**

A learning platform for people learning to code, and for the facilitators who teach them. It answers three questions: what is due this week, what am I weak at, and can you quiz me on it?

[![checks](https://github.com/nqobile-x/khanya-learn/actions/workflows/ci.yml/badge.svg)](https://github.com/nqobile-x/khanya-learn/actions/workflows/ci.yml)

**New here? Open [START-HERE.md](START-HERE.md).** It goes from an empty Windows computer to the first Claude Code prompt.

## What works today

- **34 lessons** in Python, Java, Spring Boot and data science. Anyone can read them without an account.
- **Python that runs in the browser**, pandas and NumPy included.
- **39 practice challenges** with hints and explanations. Python is run against tests. Java and Spring code is checked for structure, not compiled.
- **Quizzes that choose for you:** what you missed, what's due to come back, and your weak topics.
- **Timed mock interviews** with answers held back until the end.
- **A coding tutor** that explains, reviews and teaches. It works with no AI key. An online AI is optional and off until the learner turns it on.
- **A study helper** that looks at your lessons, scores and due work, plans your day, teaches from the lessons and starts quizzes. It works without an AI key too, with simpler answers.
- **Due dates** you set for yourself, or a facilitator sets for a class.
- **Classes** with a join code. Facilitators write their own lessons, quizzes that mark themselves, and assignments they mark with feedback. They see who has done what, and can download the marks.
- **Your information:** download it or delete it yourself.

## What doesn't work yet

- Under-18s can read and run lessons but can't open an account. The guardian's permission step isn't built.
- One facilitator for each class, and no file uploads.
- No reminders, no offline use and no audio lessons.
- It isn't online anywhere.

[docs/prompts.md](docs/prompts.md) has these as steps, in order, each with a prompt to paste.

## Run it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. uv fetches Python for you.

```powershell
git clone https://github.com/nqobile-x/khanya-learn.git
cd khanya-learn
uv sync
uv run python -m khanya get-python
uv run python -m khanya dev
```

Open <http://localhost:8000>. For made-up learners and a class to look at, see step 3 in [START-HERE.md](START-HERE.md).

## Test it

```powershell
uv run pytest
uv run ruff check .
```

Every push also runs the tests on Windows, Linux and PostgreSQL, drives the site in a real browser with accessibility checks, scans it with OWASP ZAP while signed in, and looks for leaked secrets and libraries with known holes.

## Built with

Python, FastAPI, SQLAlchemy, SQLite or PostgreSQL, and plain JavaScript.

| Read | For |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | How it fits together and why, with diagrams |
| [DATABASE.md](DATABASE.md) | Every table, and what it holds about a person |
| [SECURITY.md](SECURITY.md) | How learners are protected, and what is still weak |
| [CHANGELOG.md](CHANGELOG.md) | What was built, why, and how it was tested |
| [AGENTS.md](AGENTS.md) | The rules for coding agents |

The tutor, the challenges and the mock interview started in [AriaCall](https://github.com/nqobile-x/AriaCall).

The fonts, Lexend and Fraunces, are under the SIL Open Font License. Their licences are beside them.
