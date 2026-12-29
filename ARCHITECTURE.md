# Architecture

How Khanya Learn fits together, and why. The tables are in [DATABASE.md](DATABASE.md), the risks in [SECURITY.md](SECURITY.md).

## One request

```mermaid
flowchart LR
    B["Learner's browser"] -->|"pages and forms"| A["FastAPI app"]
    A --> D[("Database")]
    B -->|"runs their Python"| W["Worker in the browser<br/>can only load Python"]
    A -->|"question to the tutor<br/>or study helper"| C{"Answered<br/>without an AI?"}
    C -->|"checks, saved answers,<br/>built-in guidance"| A
    C -->|"only if the learner<br/>switched it on"| R["Take out personal details"] --> G["Groq"]
```

The server makes every page. JavaScript adds what a page can't do alone: running Python, asking the tutor or the study helper, the interview clock. Lessons read fine without it.

## The stack, and why

| Part | Choice | Why this one |
|---|---|---|
| Language | Python 3.12+ | The tutor, its checks and its challenges were already written in Python in AriaCall. Rewriting working code would add bugs and no features |
| Web | FastAPI, pages with Jinja | The tutor already ran on FastAPI. Server pages load fast on slow data and old phones |
| Browser code | Plain JavaScript modules | No build step, nothing to keep updating, eleven small files |
| Database | SQLite here, PostgreSQL online, through SQLAlchemy and Alembic | Nothing to install to start. The tests run on both |
| Learners' Python | Pyodide in a browser worker, served from this site | Their code never touches the server, so there's no sandbox to break out of and no bill |
| Tutor | Rules first, then saved answers, then Groq if allowed, then built-in guidance | It always answers, even with no key and no connection to an AI |
| Tools | uv, Ruff, pytest, Playwright, OWASP ZAP | One command each, the same on Windows and in GitHub |

The stack was looked at again when class work and the study helper were added, and nothing had to change. Both fit in new Python files with no new library.

Considered and left out: a separate React app (a second codebase to build and secure for pages that are mostly text), running learners' code on the server (a security problem we don't need), and an existing system such as Moodle (the tutor would still have to be built as a plugin, in another language).

## A class, from start to end

```mermaid
sequenceDiagram
    actor F as Facilitator
    participant K as Khanya Learn
    actor L as Learner
    F->>K: writes a lesson, quiz or assignment (draft)
    F->>K: publishes it
    L->>K: sees it on the home page, with its due date
    L->>K: finishes the lesson, answers the quiz, or hands in work
    K-->>L: a quiz is marked at once, with the answers explained
    K-->>F: an assignment appears under "waiting to mark"
    alt ready
        F->>K: points and feedback
    else not yet
        F->>K: hands it back with feedback
        L->>K: changes it and hands it in again
    end
    K-->>L: the mark and feedback, and a lit window
    F->>K: downloads the marks as a spreadsheet
```

- A draft is invisible to learners. Hiding published work hides it again but keeps the answers.
- A quiz is one try. Its questions lock once somebody has answered, so nobody's score changes under them. The facilitator can hand it back for another try, or copy it and change the copy.
- An assignment can be changed until it's marked.
- Work belongs to one class. To use it elsewhere, copy it. There's no shared library to manage.

## The study helper

An agent, in `khanya/agent.py`. It looks at one learner's work, plans the day, teaches from the lessons and offers quizzes.

```mermaid
flowchart TB
    Q["Question"] --> S{"Someone<br/>in danger?"}
    S -->|yes| H["Phone numbers of people<br/>who can help. Nothing is sent"]
    S -->|no| D["Desk: a read-only copy of<br/>this learner's own work"]
    D --> O{"Online AI switched on<br/>and set up?"}
    O -->|no| R["Plain rules<br/>use the tools"]
    O -->|yes| M["Model asks for tools,<br/>up to 4 rounds"]
    M <--> T["look_at_progress<br/>look_at_due_work<br/>find_lessons<br/>read_lesson<br/>suggest"]
    M -->|"fails or takes too long"| R
    R <--> T
    R --> A["An answer, and up to 3 buttons"]
    M --> A
    A --> P["The learner presses one, or doesn't"]
```

What keeps it safe, checked against the OWASP Top 10 for LLM applications:

| Risk | What we do |
|---|---|
| It's tricked into doing something | No tool writes, sends or deletes. `suggest` can only show a button from a fixed list, and the learner has to press it |
| It sees somebody else's work | The desk is built from the signed-in learner's own rows before the answer starts. The model can't reach the database |
| Orders hidden in a lesson or a question | Tool results are marked as information. Even if the model obeys them, all it can do is talk and show buttons |
| Personal details leave the site | Off until the learner switches it on. Names, usernames, class names, handed-in work and feedback are never sent. Everything else goes through `privacy.redact` |
| It runs up a bill | Four rounds of tools, 1,500 tokens for each reply, 15 questions a minute for each person, eight answers at once |
| It's wrong | The page says so. The plan at the top of the page never comes from a model |

The conversation lives in the learner's page. The server doesn't keep it.

## The files

```
khanya/
  app.py            puts it together: headers, errors, routes
  accounts.py       sign-up, sign-in, recovery, settings, download, delete
  learning.py       home, lessons, practice, quizzes, interviews, due dates
  classes.py        facilitators' classes, and the class page learners see
  coursework.py     lessons, quizzes and assignments for a class: write, do, mark
  tutoring.py       the addresses of the tutor and the study helper
  agent.py          the study helper. No web code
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

## The learning rules

They live in `progress.py`, so they can change without touching a page.

- **Score:** the part you got right, less a quarter for each hint. Looking at the solution before you've solved it counts as zero.
- **Coming back:** a question you got right returns after 1, 3, 7, 21 and then 60 days. A miss starts again.
- **Topics:** 80% and up is solid, 50% and up is getting there, below that needs work.
- **Quiz of 5:** missed questions first, then ones due to come back, then new ones in weak topics. At most two from one topic, and each says why it was picked.
- **Today's plan:** work handed back, then late or due within 3 days, then the weakest topic, then something to review, then the next lesson. Four steps at most.
- **Mock interview:** two easy, two medium, one hard, 30 minutes on the server's clock. Answers open at the end.

## The look

The name means light. Each course is a building at night, each lesson a window, and finishing one lights it. The sun rises as more windows light up. Colours come from the Khanya Learn brand board: ochre, ink, chalk, malachite and clay. Headings use Fraunces and text uses Lexend, which was designed to be easier to read. Fonts are served from this site.

## What came from AriaCall

Moved: the coding tutor and its code checks, the lesson outlines and starter code, 39 practice challenges, the mock interview idea, and the fallbacks for when the AI is busy.

New here: accounts, saved progress, lesson notes, topics, quizzes that choose for you, due dates, classes, class work, the study helper and the privacy controls.

Left in AriaCall for now: podcasts and the data cleaner.
