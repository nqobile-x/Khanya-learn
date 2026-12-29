# Database

What is stored, how it joins up, and what each table says about a person. A test compares this page with `khanya/models.py`, so it can't fall behind.

SQLite on your own computer, PostgreSQL 17 online. The tests run on both.

## How the tables join

```mermaid
erDiagram
    users ||--o{ sessions : "signed in on"
    users ||--o{ enrolments : takes
    users ||--o{ lesson_progress : opens
    users ||--o{ practice_sets : "quiz or interview"
    users ||--o{ attempts : answers
    practice_sets |o--o{ attempts : holds
    users ||--o{ classes : runs
    classes ||--o{ memberships : has
    users ||--o{ memberships : joins
    classes |o--o{ deadlines : sets
    users |o--o{ deadlines : "sets for themself"
    classes ||--o{ coursework : has
    coursework ||--o{ submissions : "answered by"
    users ||--o{ submissions : "hands in"
```

Built-in lessons and challenges are not in the database. They are in the code (`khanya/catalog.py`), and tables point at them by a short id such as `python-3` or `py-2`.

## The tables

**Personal** says what the table tells you about someone.

### users

| Column | Holds |
|---|---|
| `id` | A random id. Pages and logs never show it as a name |
| `username` | What they sign in with, in lower case. Unique |
| `display_name` | What we call them |
| `password_hash` | Argon2id. Can't be turned back into the password |
| `recovery_hash` | SHA-256 of a long random recovery code |
| `role` | `learner` or `facilitator`, checked by the database |
| `level` | How the tutor talks to them |
| `online_ai` | Whether they switched the online AI on. Starts off |
| `created_at`, `last_active_at` | For clearing out unused accounts. `last_active_at` has an index |

**Personal:** yes, the little we ask for. No email, phone number, ID number, age or school.

### sessions

| Column | Holds |
|---|---|
| `token_hash` | SHA-256 of the sign-in cookie. A copy of the database signs nobody in |
| `user_id` | Whose. Index |
| `created_at`, `last_seen_at` | For ending it after 3 idle days or 14 in all |

**Personal:** when someone last used the site.

### enrolments

| Column | Holds |
|---|---|
| `user_id`, `track` | Which course somebody takes. Together they are the key |
| `started_at` | When |

**Personal:** what they study.

### lesson_progress

| Column | Holds |
|---|---|
| `user_id`, `lesson_id` | The key |
| `opened_at`, `done_at` | Empty `done_at` means started, not finished |

**Personal:** learning activity.

### practice_sets

| Column | Holds |
|---|---|
| `id`, `user_id` | Whose quiz or interview. Index on `user_id` |
| `kind` | `quiz` or `interview` |
| `items` | JSON: `[{"challenge_id", "reason"}]`, in order |
| `created_at`, `ends_at`, `finished_at` | The interview clock is `ends_at`, on the server |

**Personal:** learning activity.

### attempts

| Column | Holds |
|---|---|
| `id`, `user_id`, `challenge_id` | Who tried what |
| `set_id` | The quiz or interview it was in, if any. Index |
| `passed`, `score`, `hints`, `revealed` | How it went. Never the code they wrote |
| `created_at` | When |

One index covers `user_id`, `challenge_id`, `created_at`, because the topic scores read a learner's whole history in order.

**Personal:** learning activity, including what they find hard.

### classes

| Column | Holds |
|---|---|
| `id`, `name`, `created_at` | The class |
| `owner_id` | The facilitator. Index |
| `join_code` | Random, unique, and can be replaced |

**Personal:** a class name can say something about a school or a person. It's never sent to an AI.

### memberships

| Column | Holds |
|---|---|
| `class_id`, `user_id` | Who is in which class. Together they are the key, with an index on `user_id` |
| `joined_at` | When |

**Personal:** yes. This row is what lets a facilitator see someone.

### deadlines

| Column | Holds |
|---|---|
| `id`, `item_id`, `due_on` | A date for a built-in lesson or challenge |
| `class_id` or `user_id` | Set by a class or by the learner. The database refuses both, or neither |

An item has one date for each class or learner.

**Personal:** a learner's own dates.

### coursework

| Column | Holds |
|---|---|
| `id`, `class_id` | A piece of work in one class. Index on `class_id` |
| `kind` | `lesson`, `quiz` or `assignment`, checked by the database |
| `title`, `position` | What it's called and its place in the list |
| `body` | JSON. Its shape depends on `kind`, below |
| `due_on` | A date, or empty |
| `published_at` | Empty means a draft only the facilitator can see |
| `updated_at` | When it last changed |

| `kind` | `body` |
|---|---|
| lesson | `goal`, `idea`, `points` (list), `watch`, `track`, `starter` |
| quiz | `questions`: a list of `prompt`, `options`, `answer` (its place in the list, from 0), `why` |
| assignment | `instructions`, `starter`, `code` (true or false), `out_of` |

It's JSON because each kind is read and written whole, and nothing searches inside it. `khanya/coursework.py` checks every field before it's saved.

**Personal:** only what a facilitator writes in it.

### submissions

| Column | Holds |
|---|---|
| `coursework_id`, `user_id` | One row for each learner and piece of work. Together they are the key, with an index on `user_id` |
| `answer` | JSON: `{}` for a lesson, `{"choices": [0, 2]}` for a quiz, `{"text": "..."}` for an assignment |
| `points`, `out_of` | Empty until marked. A quiz is marked at once |
| `feedback` | What the facilitator wrote |
| `returned` | Handed back to do again |
| `handed_in_at`, `marked_at` | When |

**Personal:** yes, the most of any table. It's the learner's own writing, with a mark on it. Only the learner and the facilitator of that class can open it, and only while the learner is in the class.

## Deleting

- Deleting a **person** deletes everything of theirs, through the database's own rules (`ON DELETE CASCADE`), so nothing depends on our code remembering.
- Deleting a **class** deletes its work, answers, marks and dates. Progress in the built-in courses stays.
- Deleting a **quiz or interview** keeps the attempts, with `set_id` emptied.
- Leaving a class hides the learner and their answers from the facilitator. Joining again brings them back.
- SQLite ignores these rules unless told otherwise. `khanya/db.py` turns them on for every connection.

## Changing a table

1. Change `khanya/models.py`.
2. In PowerShell:

```powershell
$env:KHANYA_ENV = "development"
uv run alembic revision --autogenerate -m "what changed"
```

3. Read the new file in `migrations/versions`. Autogenerate misses renames and data changes.
4. Run `uv run pytest`. One test builds a database from the migrations and compares it with the models.
5. Update this page, `everything_about` in `accounts.py`, and the privacy page if it holds anything new about a person.

| Migration | What it did |
|---|---|
| 0001 | The first nine tables |
| 0002 | `coursework` and `submissions` |

The site brings its own database up to date when you run `python -m khanya dev`. Online, run `python -m khanya migrate` before starting the new version, after a backup.
