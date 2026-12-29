---
name: check
description: Run every check this project has and report the result. Use after any code change and before saying work is finished.
---

Run these, and read the output of each one:

1. `uv run ruff check .`
2. `uv run ruff format --check .`
3. `uv run pytest`
4. If a template, CSS or JavaScript file changed: `uv run --group e2e pytest tests/e2e -n0`. If Chromium is missing, say so and give the install command from AGENTS.md. Don't count these tests as passed.
5. If `khanya/models.py` changed: `uv run alembic check`, with KHANYA_ENV set to development. It fails when a migration is missing.

If something fails, find the cause and fix the code. Don't change a test to make it pass unless the test itself is wrong, and then say why.

Report in at most five lines: what passed with the numbers, what failed, and what you didn't run.
