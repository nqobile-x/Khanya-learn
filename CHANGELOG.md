# What was built, and why

Newest first. Each entry says what changed for the people using it, why, and how it was tested. Add yours at the top when you finish something.

## 30 December 2026: class work, a study helper and proper documents

On the branch `feature/full-lms`.

### Facilitators write their own work

- **What:** lessons, quizzes that mark themselves, and assignments that the facilitator marks. Drafts, publishing, due dates, order, copying to another class, feedback, handing back to do again, and a spreadsheet of marks. Learners get a page for each class, and a building for it on the home page.
- **Why:** without it, a class could only use the built-in courses. That made this a practice site and not a learning management system.
- **Choices:** work belongs to one class and is copied, not shared, so there's no library to manage. Quiz questions lock after the first answer, so nobody's score changes later. Each kind of work is stored as one JSON document, because nothing searches inside it.
- **Tested:** 33 tests in `tests/web/test_coursework.py`. They cover people from outside the class, other facilitators, learners who left, HTML typed into every box, a spreadsheet formula in a name, and two hand-ins at the same moment. In a real browser, two people run a class from the first lesson to the final mark, on a desktop and on a phone.

### The study helper

- **What:** a Study page with a plan for today, and a helper that explains lessons, says what's due and what needs work, and starts quizzes on one topic.
- **Why:** the site already knew what somebody finds hard and what's due. Nothing joined it up into "do this next".
- **Choices:** it can read a copy of the learner's own work and show buttons, and nothing else. It answers from plain rules when the online AI is off, missing or broken. If somebody writes that they may hurt themselves, it gives phone numbers for people who can help, and sends nothing anywhere.
- **Tested:** 35 tests in `tests/web/test_study.py`, with a pretend AI that asks for tools that don't exist, for other people's lessons, or never stops asking. No test calls the real online AI, and nobody has tried it with a real key yet.

### Found and fixed on the way

- An ID, card or phone number at the end of a sentence was not taken out before text went to the online AI. A full stop after the number hid it. It's taken out now.
- The tutor's two spare AI models were switched off by Groq in August 2026. The spare is now `openai/gpt-oss-120b`.
- Looking at the pages for the first time showed pale words on the yellow button of the welcome page, a phone menu that broke onto two lines, a progress table that made the phone page wider than the screen, and links that ran over the sun. All fixed. The browser tests now also check the pages you see before signing in.

### Documents

- `AGENTS.md` holds the rules for every coding agent, and `CLAUDE.md` points to it. `ARCHITECTURE.md` replaces `docs/design.md`. `DATABASE.md` is new, and a test compares it with the real tables. `docs/under-18.md` sets out the choices for younger learners.

### Not done

- Reminders, offline use and audio. They're steps 4, 7 and 8 in `docs/prompts.md`.
- Under-18 accounts and going online. Both wait for the owner's decision.

## 29 December 2026: the foundation

- **What:** accounts, 34 lessons, 39 challenges, quizzes that choose for you, mock interviews, due dates, classes, and the coding tutor from AriaCall. Python runs in the learner's own browser.
- **Why:** the tutor had outgrown the customer support app it lived in.
- **Tested:** 229 tests on Windows, Linux and PostgreSQL, nine in a real browser, a signed-in OWASP ZAP scan, and checks for leaked secrets and libraries with known holes.
