---
name: ship
description: Put finished work on a branch and open a pull request.
argument-hint: "[short description]"
disable-model-invocation: true
---

Ship the current work: $ARGUMENTS

1. Run the `check` skill. Stop if anything fails.
2. Run the `security-pass` skill if the change touches accounts, classes, stored data, the tutor or headers.
3. Run `git status` and read the full diff. Stop if you see a password, key, database file, real person's details or anything unrelated.
4. If you're on `main`, make a branch such as `feat/guardian-consent`.
5. Commit with a plain message such as `feat: ask a guardian before an under-18 account opens`. No co-author lines and no tool credits. Check with `git log -1 --format=%B`.
6. Push the branch. Open the pull request with `gh pr create` if `gh` is installed, otherwise give the link that `git push` prints. The description says what changed for the people using it, how it was tested, and what isn't done.
7. Never push to `main` and never merge. The owner does that once the checks are green.
