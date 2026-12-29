"""The documents say what the code does. These catch the parts that would quietly go out of date."""

import re
from pathlib import Path

from khanya.models import Base

ROOT = Path(__file__).resolve().parents[2]


def test_the_database_page_lists_every_table_and_column():
    text = (ROOT / "DATABASE.md").read_text("utf-8")
    parts = dict(re.findall(r"^### (\w+)\n(.*?)(?=^##|\Z)", text, re.S | re.M))
    assert set(parts) == set(Base.metadata.tables)
    for name, table in Base.metadata.tables.items():
        rows = "\n".join(line.split("|")[1] for line in parts[name].splitlines() if line.startswith("| `"))
        assert {c.name for c in table.columns} <= set(re.findall(r"`(\w+)`", rows)), name
    for migration in (ROOT / "migrations" / "versions").glob("*.py"):
        assert f"| {migration.name[:4]} |" in text, migration.name


def test_links_between_the_documents_lead_somewhere():
    for page in [*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md")]:
        for target in re.findall(r"\]\((?!https?:|#)([^)#]+)", page.read_text("utf-8")):
            assert (page.parent / target).exists(), f"{page.name} links to {target}"
