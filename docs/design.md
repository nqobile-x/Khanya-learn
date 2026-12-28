# How it fits together

## One request

```mermaid
flowchart LR
    B["Learner's browser"] -->|"pages and forms"| A["FastAPI app"]
    A --> D[("Database")]
    B -->|"runs their Python"| W["Worker in the browser<br/>can only load Python"]
    A -->|"question to the tutor"| C{"Answered<br/>without an AI?"}
    C -->|"checks, saved answers,<br/>built-in guidance"| A
    C -->|"only if the learner<br/>switched it on"| R["Take out personal details"] --> G["Groq"]
```

The server makes every page. JavaScript adds what a page can't do alone: running Python, asking the tutor, the interview clock. Lessons read fine without it.

## The stack, and why

| Part | Choice | Why this one |
|---|---|---|
| Language | Python 3.12+ | The tutor, its checks and its challenges were already written in Python in AriaCall. Rewriting working code would add bugs and no features |
| Web | FastAPI, pages with Jinja | The tutor already ran on FastAPI. Server pages load fast on slow data and old phones |
| Browser code | Plain JavaScript modules | No build step, nothing to keep updating, about ten small files |
| Database | SQLite here, PostgreSQL online, through SQLAlchemy and Alembic | Nothing to install to start. The tests run on both |
| Learners' Python | Pyodide in a browser worker, served from this site | Their code never touches the server, so there's no sandbox to break out of and no bill |
| Tutor | Rules first, then saved answers, then Groq if allowed, then built-in guidance | It always answers, even with no key and no connection to an AI |
| Tools | uv, Ruff, pytest, Playwright, OWASP ZAP | One command each, the same on Windows and in GitHub |

Considered and left out: a separate React app (a second codebase to build and secure for pages that are mostly text), running learners' code on the server (a security problem we don't need), and an existing system such as Moodle (the tutor would still have to be built as a plugin, in another language).

## The files

```
khanya/
  app.py            puts it together: headers, errors, routes
  accounts.py       sign-up, sign-in, recovery, settings, download, delete
  learning.py       home, lessons, practice, quizzes, interviews, due dates
  classes.py        facilitators' classes
  tutoring.py       the tutor's address
  progress.py       the learning rules. No web code
  catalog.py        what courses, lessons and challenges exist
  lesson_notes.py   the text of the lessons
  security.py       passwords, sessions, limits, headers, same-origin check
  privacy.py        what is taken out before text goes to an AI
  models.py, db.py  the tables and the connection
  tutor/            the tutor itself, brought over from AriaCall
  templates/, static/
migrations/         changes to the tables, in order
tests/              unit, web, js, e2e (real browser), zap (security scan)
```

## The tables

```mermaid
erDiagram
    USER ||--o{ SESSION : "signed in on"
    USER ||--o{ ENROLMENT : takes
    USER ||--o{ LESSON_PROGRESS : opens
    USER ||--o{ PRACTICE_SET : "quiz or interview"
    USER ||--o{ ATTEMPT : answers
    PRACTICE_SET |o--o{ ATTEMPT : holds
    USER ||--o{ CLASS : runs
    CLASS ||--o{ MEMBERSHIP : has
    USER ||--o{ MEMBERSHIP : joins
    CLASS |o--o{ DEADLINE : sets
    USER |o--o{ DEADLINE : "sets for themself"
```

Deleting a user deletes everything that hangs off them.

## The learning rules

They live in `progress.py`, so they can change without touching a page.

- **Score:** the part you got right, less a quarter for each hint. Looking at the solution before you've solved it counts as zero.
- **Coming back:** a question you got right returns after 1, 3, 7, 21 and then 60 days. A miss starts again.
- **Topics:** 80% and up is solid, 50% and up is getting there, below that needs work.
- **Quiz of 5:** missed questions first, then ones due to come back, then new ones in weak topics. At most two from one topic, and each says why it was picked.
- **Mock interview:** two easy, two medium, one hard, 30 minutes on the server's clock. Answers open at the end.

## The look

The name means light. Each course is a building at night, each lesson a window, and finishing one lights it. The sun rises as more windows light up. Colours come from the Khanya Learn brand board: ochre, ink, chalk, malachite and clay. Headings use Fraunces and text uses Lexend, which was designed to be easier to read. Fonts are served from this site.

## What came from AriaCall

Moved: the coding tutor and its code checks, the lesson outlines and starter code, 39 practice challenges, the mock interview idea, and the fallbacks for when the AI is busy.

New here: accounts, saved progress, lesson notes, topics, quizzes that choose for you, due dates, classes, and the privacy controls.

Left in AriaCall for now: podcasts and the data cleaner.
