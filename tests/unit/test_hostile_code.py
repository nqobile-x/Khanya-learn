"""Code written to jam or crash the checks must still get an answer quickly."""

import time

import pytest

from khanya.tutor import engine
from khanya.tutor.challenge_bank import CHALLENGES
from khanya.tutor.challenges import grade_rubric

STARTS = ["", "@Autowired ", "@CrossOrigin", "catch (", "public ", "password=", "@RequestBody ", "return "]
FILLS = [" ", "\t", "\n", "a ", "{", "(", '"', "/*", "private x ", "@Autowired a "]


@pytest.mark.parametrize("fill", FILLS)
def test_no_input_ties_up_the_server(fill):
    rubric = [c for c in CHALLENGES if c["type"] == "rubric"]
    for start in STARTS:
        code = (start + fill * 10_000)[:10_000]
        for work in (
            lambda code=code: engine.lint_code(code, "spring"),
            lambda code=code: engine.lint_code(code, "datascience"),
            lambda code=code: [grade_rubric(c, code) for c in rubric],
        ):
            began = time.perf_counter()
            work()
            assert time.perf_counter() - began < 1.5, (start, fill)


@pytest.mark.parametrize("code", ["-" * 9999 + "1", "(" * 9000, "a\0b", "\ud800", "1" + "+1" * 4990, "a" + ".b" * 4990])
def test_code_python_cannot_read_gets_an_answer_not_a_crash(code):
    engine.lint_code(code, "datascience")
    engine.offline_for(language="python", level="beginner", mode="explain", code=code, lesson=None, findings=[])
