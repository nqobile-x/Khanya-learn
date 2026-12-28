---
name: security-pass
description: Check a change against this project's own security and privacy rules. Use before shipping anything that touches accounts, classes, stored data, uploads, the tutor or HTTP headers.
---

Look at the change with `git diff origin/main...HEAD` and `git diff`. Then answer each question with the file and line that proves it, or with what's missing:

1. Who can call each new or changed route? Which line checks it? Which test has a second person try it?
2. What comes from the visitor? Where are its type, length and allowed values checked?
3. Does anything new about a person get stored? Is it in `everything_about`, in account deletion and on the privacy page?
4. Can learner text reach a log line, an error message, HTML that isn't escaped, or an AI without `privacy.redact`?
5. Does it loosen the Content Security Policy, the same-origin check, cookies, rate limits or allowed hosts?
6. What happens when the database, the AI or the network fails halfway? It should refuse, never let someone through.
7. Is there a pattern or loop whose time grows badly with input length? Try 10,000 characters.
8. Did a library, GitHub Action or download get added? Who maintains it, is the version pinned, and does `uv run pip-audit` pass?
9. Does it add RSA or elliptic-curve keys, or hard-code an algorithm that can't be swapped?

Fix what you find, add a test for each fix, then list what's left in plain words with how serious it is. Never write that something "is secure". Say what you checked.
