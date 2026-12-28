---
name: add-challenge
description: Add a practice challenge to the bank, with its tests, hints and topic.
argument-hint: "[track] [what it should practise]"
disable-model-invocation: true
---

Add one practice challenge: $ARGUMENTS

1. Read three challenges of the same track in `khanya/tutor/challenge_bank.py`, and the topics in `khanya/tutor/topics.py`. Stop and say so if the bank already has one that practises the same thing.
2. Pick the type. `code` is Python that runs in the learner's browser against tests. `rubric` is Java or Spring code checked for structure. `mcq` is multiple choice.
3. Write it with the next free id, a prompt that names the function or class to write, two hints that go from gentle to specific, and an explanation of why the answer works.
4. For `code`: test the normal case, an edge case and the mistake learners are likely to make. Each failure message says what went wrong.
5. For `mcq`: check that every wrong option is wrong for a reason you can state, and that the right one isn't the longest.
6. Add it to its topic in `topics.py`.
7. Run `uv run pytest`. It proves that the solution passes and that the starter code fails.

Show the finished prompt, hints and solution so a person can read them before they are committed.
