"""Built-in tutor used when the AI service is unavailable.

Everything here is deterministic: lesson goals and starters, the automated checks,
a structural read of the code, and curated pointers to official documentation.
It never pretends to be the AI; it labels itself and stays useful.
"""

from __future__ import annotations

import ast
import re

from khanya.tutor.parsing import parse_python

BANNER = "**Built-in guidance.** No online AI was used for this answer. The automated checks still ran."

DOCS = {
    "python": ["Python tutorial: https://docs.python.org/3/tutorial/", "Real Python guides: https://realpython.com/"],
    "java": ["Oracle Java tutorials: https://docs.oracle.com/javase/tutorial/", "Baeldung: https://www.baeldung.com/"],
    "spring": ["Spring guides: https://spring.io/guides", "Spring Boot reference: https://docs.spring.io/spring-boot/reference/"],
    "datascience": [
        "pandas user guide: https://pandas.pydata.org/docs/user_guide/",
        "scikit-learn user guide: https://scikit-learn.org/stable/user_guide.html",
        "Statistics refresher: https://www.khanacademy.org/math/statistics-probability",
    ],
}

CHECKLISTS = {
    "python": [
        "Does every function do one thing?",
        "Are errors handled or logged, never silenced?",
        "Have you run it with an empty, a normal and a bad input?",
    ],
    "java": [
        "Are fields private with behaviour in methods?",
        "Are exceptions handled, never swallowed?",
        "Have you tested null, empty and boundary values?",
    ],
    "spring": [
        "Are dependencies injected through the constructor?",
        "Is every request body validated?",
        "Is authentication required by default?",
        "Do you have a test for the happy path and one failure?",
    ],
    "datascience": [
        "What decision will this answer change?",
        "Was any fitting done before the train/test split?",
        "Is there a simple baseline to compare with?",
        "What could make this result misleading?",
    ],
}


def _findings_block(findings: list[dict]) -> str:
    if not findings:
        return "No automated issues found. That does not prove the code is correct, so run it and test edge cases."
    icon = {"error": "ERROR", "warning": "WARNING", "tip": "TIP"}
    return "\n".join(f"- {icon.get(f['severity'], f['severity'].upper())}: {f['message']}" for f in findings)


def _docs_block(language: str) -> str:
    return "\n".join(f"- {line}" for line in DOCS.get(language, []))


def _python_structure(code: str) -> list[str]:
    tree, problem = parse_python(code)
    if tree is None:
        return [f"The code doesn't parse yet: {problem}."]
    out: list[str] = []
    imports = sorted(
        {
            (n.module or "") if isinstance(n, ast.ImportFrom) else a.name.split(".")[0]
            for n in ast.walk(tree)
            if isinstance(n, (ast.Import, ast.ImportFrom))
            for a in (n.names if isinstance(n, ast.Import) else [n])
        }
        - {""}
    )
    if imports:
        out.append("Uses libraries: " + ", ".join(imports) + ".")
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = ", ".join(a.arg for a in node.args.args)
            out.append(f"Function `{node.name}({args})` on line {node.lineno}.")
        elif isinstance(node, ast.ClassDef):
            out.append(f"Class `{node.name}` on line {node.lineno}.")
    loops = sum(isinstance(n, (ast.For, ast.While)) for n in ast.walk(tree))
    branches = sum(isinstance(n, ast.If) for n in ast.walk(tree))
    if loops or branches:
        out.append(f"Contains {loops} loop(s) and {branches} if-branch(es).")
    return out or ["Only top-level statements, with no functions or classes."]


def _java_structure(code: str) -> list[str]:
    out: list[str] = []
    for m in re.finditer(r"\b(class|interface|record|enum)\s+(\w+)", code):
        out.append(f"{m.group(1).capitalize()} `{m.group(2)}`.")
    annotations = sorted(set(re.findall(r"@(\w+)", code)) - {"Override"})
    if annotations:
        out.append("Annotations used: " + ", ".join("@" + a for a in annotations) + ".")
    for m in re.finditer(r"(?:public|private|protected)\s+(?:static\s+)?[\w<>\[\], ?]+\s+(\w+)\s*\(([^)]*)\)", code):
        out.append(f"Method `{m.group(1)}({m.group(2).strip()})`.")
    return out or ["No classes or methods detected yet."]


def _structure(language: str, code: str) -> list[str]:
    return _java_structure(code) if language in {"java", "spring"} else _python_structure(code)


def _todos(starter: str) -> list[str]:
    return [re.sub(r"^\W*TODO:?\s*", "", line.strip()).strip() for line in starter.splitlines() if "TODO" in line]


def offline_response(
    *,
    language: str,
    level: str,
    mode: str,
    code: str = "",
    lesson: dict | None = None,
    findings: list[dict] | None = None,
) -> str:
    findings = findings or []
    parts = [BANNER, ""]

    if mode == "teach" and lesson:
        parts += [
            f"## {lesson['title']}",
            f"**Goal:** {lesson['goal']}",
            "",
            "### Starter code",
            f"```{'python' if language in {'python', 'datascience'} else 'java'}",
            lesson["starter"].rstrip(),
            "```",
            "",
        ]
        todos = _todos(lesson["starter"])
        if todos:
            parts += ["### Your turn"] + [f"- {t}" for t in todos] + [""]
        parts += [
            "### How to work through it",
            "- Read the starter code slowly and say out loud what each line does.",
            "- Change one thing at a time and re-run so you can see what caused what.",
            "- Compare with the automated checks below, then look up anything unfamiliar in the docs.",
            "",
        ]
        starter_findings = findings
        parts += ["### What the automated checks notice in the starter", _findings_block(starter_findings), ""]
    elif mode == "review":
        parts += ["## Review", "### Automated checks", _findings_block(findings), ""]
    else:
        parts += [
            "## What your code contains",
            "\n".join(f"- {line}" for line in _structure(language, code)),
            "",
            "### Automated checks",
            _findings_block(findings),
            "",
        ]

    checklist = CHECKLISTS.get(language, [])
    if checklist:
        parts += ["### Self-review checklist"] + [f"- {c}" for c in checklist] + [""]
    parts += ["### Where to read more", _docs_block(language), ""]
    if level == "beginner":
        parts += ["Tip: the best way to learn is to run the code, break it on purpose, and fix it."]
    parts += ["Automated checks can miss things. Run the code and check the official docs."]
    return "\n".join(parts)
