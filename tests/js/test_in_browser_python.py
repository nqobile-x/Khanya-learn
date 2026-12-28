"""The Python that learners' browsers download can solve every Python challenge, pandas ones included."""

import json
import shutil
import subprocess

import pytest

from khanya.tutor.challenge_bank import CHALLENGES
from khanya.web import PYODIDE_VERSION, STATIC

FOLDER = STATIC / "pyodide" / PYODIDE_VERSION


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
@pytest.mark.skipif(not (FOLDER / "pyodide.mjs").exists(), reason="run: python -m khanya get-python")
def test_every_python_challenge_runs_in_the_browser_version(tmp_path):
    file = tmp_path / "challenges.json"
    file.write_text(json.dumps([c for c in CHALLENGES if c["type"] == "code"]), "utf-8")
    script = STATIC.parents[1] / "tests" / "js" / "in_browser_python.mjs"
    result = subprocess.run(
        ["node", script, FOLDER, STATIC / "py/challenge_harness.py", file], capture_output=True, text=True, timeout=180
    )
    assert result.returncode == 0, result.stdout + result.stderr[-2000:]
