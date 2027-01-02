"""Finds what each dbt model and snapshot reads, from its files.

The hosted app has no dbt, so this looks for the ref() and source() calls itself. A test compares
the result with dbt's own.
"""

import re
from pathlib import Path

JINJA_COMMENT = re.compile(r"\{#.*?#\}", re.S)
JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.S)
# The last name in the call is the table: source('pipeline', 'src__a') or ref('stg__a').
CALL = re.compile(r"""\b(?:ref|source)\(\s*(?:['"][^'"]+['"]\s*,\s*)?['"]([^'"]+)['"]""")
# Snapshots are in YAML, and the app has no package that reads it.
SNAPSHOT = re.compile(r"^  - name: (\S+)\n(.*?)(?=^  - name: |\Z)", re.M | re.S)
RELATION = re.compile(r"^    relation: (.+)$", re.M)


def read_models(transform: Path) -> dict[str, set[str]]:
    """For each model and snapshot, the tables it reads. Empty if the step has no code yet."""
    found = {}
    for file in sorted(transform.glob("models/**/*.sql")):
        code = " ".join(JINJA.findall(JINJA_COMMENT.sub("", file.read_text())))
        found[file.stem] = set(CALL.findall(code))
    for file in sorted(transform.glob("snapshots/**/*.yml")):
        for name, settings in SNAPSHOT.findall(file.read_text()):
            relation = RELATION.search(settings)
            found[name] = set(CALL.findall(relation[1])) if relation else set()
    return found
