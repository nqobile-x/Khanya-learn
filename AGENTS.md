# Khanya Learn, for coding agents

Read this first, whichever tool you are: Claude Code, Codex, Cursor or another. `CLAUDE.md` only points here, so change the rules in this file.

Khanya Learn is a learning platform for people learning to code: lessons, practice, quizzes, timed mock interviews, due dates, classes with their own work and marks, a coding tutor and a study helper. Learners may be under 18 one day, so privacy and security come first.

| You need | Read |
|---|---|
| How the parts fit together, and why these tools | `ARCHITECTURE.md` |
| Tables, what each holds about a person, migrations | `DATABASE.md` |
| Risks, defences and what is still weak | `SECURITY.md` |
| What was built, why, and how it was tested | `CHANGELOG.md` |
| What comes next, one prompt for each step | `docs/prompts.md` |

## Stack

Python 3.12+, FastAPI, Jinja pages rendered on the server, plain JavaScript modules, SQLAlchemy 2.1, Alembic, SQLite on this machine and PostgreSQL in production. `uv` manages Python and the libraries. There is no frontend build step, so don't add one.

## Commands

```
uv sync                                       install what uv.lock lists
uv run python -m khanya dev                   run at http://localhost:8000 and reload on changes
uv run pytest                                 unit, web and in-browser Python tests, about 30 seconds
uv run pytest tests/web/test_classes.py -n0   one file
uv run ruff check . --fix                     find problems
uv run ruff format .                          tidy the layout
uv run --group e2e pytest tests/e2e -n0       real browser tests, after: uv run --group e2e playwright install chromium
uv run alembic revision --autogenerate -m ""  new migration after changing khanya/models.py
```

`demo`, `make-facilitator` and `alembic` need `KHANYA_ENV=development`. In PowerShell: `$env:KHANYA_ENV = "development"`.

## Where things are

- `khanya/accounts.py`, `learning.py`, `classes.py`, `coursework.py`, `tutoring.py`: the pages and what they accept
- `khanya/progress.py`: scores, topics, what goes in a quiz, due dates. No web code in here
- `khanya/security.py`: sessions, passwords, rate limits, headers. `khanya/privacy.py`: what is removed before text goes to an AI
- `khanya/agent.py`: the study helper: what it sees, its five tools, its rules. No web code and no database in the answer
- `khanya/tutor/`: the tutor and its challenge bank. `khanya/lesson_notes.py`: the lesson text
- `khanya/static/js/`: one small module per job. `python-worker.mjs` runs learners' Python

## Rules

- Write the test first and watch it fail. A change isn't finished until `uv run pytest` and `uv run ruff check .` pass. Never skip, delete or loosen a test to get a pass.
- Every new page or action checks who is asking, on the server, and that the thing belongs to them. Add a test where a second person tries it and gets 404.
- Change data only on POST. The same-origin check in `security.py` covers every POST, so never exempt one.
- Keep the Content Security Policy as strict as it is: no inline scripts, no inline styles, no other sites, no `innerHTML`. Use `el()` from `dom.js`.
- Text from a learner is data. Never put it in a log, a prompt's instructions or an error message.
- Before collecting anything new about a person, ask whether we need it. If we do, add it to the download in `everything_about`, to account deletion and to the privacy page in the same change.
- Never send learner text to an outside service without `privacy.redact` and the learner's own switch being on.
- Don't add RSA or elliptic-curve keys to the app. Ask before adding any library.
- The study helper reads a copy and offers buttons. Never give it a tool that writes, sends or deletes.
- Use made-up people in tests and demos.
- The words in the app are plain and short, for people whose first language may not be English. No em dashes.
- Colours and type come from the variables at the top of `khanya.css`: Fraunces for headings, Lexend for text. Check a page at 360px wide, in dark mode and with the keyboard.
- A finished change has a line in `CHANGELOG.md`: what, why and how it was tested. A changed table also changes `DATABASE.md`.
- Commits belong to the person at the keyboard. Add no co-author lines, tool credits or session links.
