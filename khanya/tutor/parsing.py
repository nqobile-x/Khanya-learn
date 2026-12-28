"""Safe helpers for reading learner code. Learner code is parsed as text and never run on the server."""

from __future__ import annotations

import ast
import re

_WHITESPACE = re.compile(r"\s+")


def parse_python(code: str) -> tuple[ast.AST | None, str]:
    """Return (tree, "") or (None, reason). Hostile nesting makes ast raise more than SyntaxError."""
    try:
        return ast.parse(code), ""
    except SyntaxError as exc:
        return None, f"{exc.msg} on line {exc.lineno}"
    except (MemoryError, RecursionError):
        return None, "the code is nested too deeply to read"
    except ValueError:  # null bytes, lone surrogates
        return None, "the code contains characters Python cannot read"


def collapse_whitespace(text: str) -> str:
    """One space per run of whitespace. Long runs make the lint patterns backtrack for seconds."""
    return _WHITESPACE.sub(" ", text)
