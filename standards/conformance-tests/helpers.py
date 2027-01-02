"""Finds pipelines, and reads their READMEs, code and dbt projects, for the tests in this folder.

Set PIPELINES_ROOT to check another folder named pipelines/, which is how the checks are tested.
"""

from __future__ import annotations

import ast
import functools
import os
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from shared import dbt
from shared.settings import ROOT

PIPELINES_ROOT = Path(os.environ.get("PIPELINES_ROOT", ROOT / "pipelines")).resolve()
# Code is imported as pipelines.<name>, from whichever folder is being checked.
sys.path.insert(0, str(PIPELINES_ROOT.parent))

# What tools leave behind. None of it is in git.
GENERATED = {"__pycache__", "target", "logs", "dbt_packages", ".user.yml", ".DS_Store"}


def files_in(folder: Path) -> Iterator[Path]:
    """Every file under a folder that a person or an agent wrote, relative to it."""
    for file in sorted(folder.rglob("*")):
        path = file.relative_to(folder)
        if file.is_file() and not GENERATED.intersection(path.parts):
            yield path


def pipelines(having: str = "") -> list[str]:
    """The pipelines to check, or only those that have a step, such as "export"."""
    folders = (path for path in sorted(PIPELINES_ROOT.iterdir()) if path.is_dir())
    return [
        folder.name
        for folder in folders
        if folder.name not in GENERATED and any(files_in(folder / having))
    ]


def read(name: str, path: str) -> str:
    return (PIPELINES_ROOT / name / path).read_text()


# The README

SECTIONS = ["Intent", "Data ingest", "Data transform", "Data export", "Open questions"]
INTENT = ["Purpose", "Sources", "Schedule", "Business questions"]
LIMITS = "Limits of the source"  # optional, and last before the first entry in Data ingest
ENTRY = ["Grain", "Upstream", "Downstream", "Business rules"]
# The start of each entry's name.
PREFIXES = {"Data ingest": ("src__",), "Data transform": ("mrt__", "snp__"), "Data export": ("",)}
HEADER = re.compile(r"\A---\nstatus: (building|built)\n---\n")
PROPOSED = "**Proposed by AI, not approved yet.**"
MARK = re.compile(r" ?\(([A-Z]\d+)\)$")  # "(T1)" at the end of a line that depends on a question


@dataclass
class Readme:
    status: str = ""
    sections: dict[str, list[str]] = field(default_factory=dict)
    # For each section, the fields of each entry, such as entries["Data ingest"]["src__a"]["Grain"]
    entries: dict[str, dict[str, dict[str, str]]] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)

    def tables(self, section: str) -> dict[str, dict[str, str]]:
        return self.entries.get(section, {})


def listed(value: str) -> set[str]:
    """The names in a field such as "src__a, src__b". "none" is no names."""
    names = {name.strip(" `.") for name in value.split(",")}
    return names - {"", "none"}


def fields(lines: list[str], pattern: str) -> list[tuple[str, str]]:
    """Each labeled line and its value: the rest of the line, or the list under it."""
    found: list[tuple[str, str]] = []
    for line in lines:
        if match := re.match(pattern, line):
            found.append((match[1], match[2].strip()))
        elif found and line.strip():
            label, value = found[-1]
            found[-1] = (label, f"{value}\n{line.strip()}".strip())
    return found


def parse_readme(text: str, name: str) -> Readme:
    """Read a pipeline's README, and note everything that doesn't follow the standard format."""
    readme = Readme()
    problem = readme.problems.append

    if header := HEADER.match(text):
        readme.status = header[1]
    else:
        problem('Start with three lines: "---", "status: building" or "status: built", and "---"')
    if "TODO" in text:
        problem("Fill in every TODO")

    # Read marks such as (T1), then drop them, so they don't get in the way of anything else.
    questions = re.findall(r"^- \*\*([A-Z]\d+)\. ", text, re.MULTILINE)
    lines = []
    for line in text[header.end() if header else 0 :].splitlines():
        if mark := MARK.search(line):
            if mark[1] not in questions:
                problem(f"({mark[1]}) has no question under Open questions: {line.strip()!r}")
            line = line[: mark.start()]
        lines.append(line.rstrip())

    preamble: list[str] = []
    current = preamble
    for line in lines:
        if line.startswith("## "):
            title = line.removeprefix("## ")
            if title in readme.sections:
                problem(f'"## {title}" is there twice')
            current = readme.sections[title] = []
        else:
            current.append(line)

    written = [line for line in preamble if line]
    if not written or written[0] != f"# {name}":
        problem(f'The title should be "# {name}"')
    elif written[1:] and not (written[1].startswith(PROPOSED) and questions):
        problem(f'Only a note starting "{PROPOSED}" can go above Intent, until it is approved')

    required = SECTIONS[:4] if readme.status == "built" else SECTIONS[:2]
    expected = [title for title in SECTIONS if title in readme.sections or title in required]
    if list(readme.sections) != expected:
        problem(f"The sections should be {expected}, in that order, not {list(readme.sections)}")
    if "Open questions" in readme.sections:
        check_questions(readme, questions)
    check_intent(readme)
    for section in SECTIONS[1:4]:
        if section in readme.sections:
            read_step(readme, section)
    return readme


def check_questions(readme: Readme, questions: list[str]) -> None:
    lines = readme.sections["Open questions"]
    if readme.status == "built":
        readme.problems.append("A built pipeline can't have open questions")
    count = sum(line.startswith("- **") for line in lines)
    for part in ("Found", "Suggested"):
        if sum(line.startswith(f"  - **{part}:** ") for line in lines) != count:
            readme.problems.append(f'Each open question needs one "  - **{part}:** ..." line')
    if len(questions) != count or len(set(questions)) != count:
        readme.problems.append('Start each open question with its own ID: "- **T1. Question?**"')


def check_intent(readme: Readme) -> None:
    found = fields(readme.sections.get("Intent", []), r"\*\*(.+?):\*\*(.*)")
    labels = [label for label, _ in found]
    if labels != INTENT:
        readme.problems.append(f"Intent should have {INTENT}, not {labels}")
    for label, value in found:
        if not value:
            readme.problems.append(f"Intent: {label} is empty")


def check_limits(readme: Readme, section: str, lines: list[str]) -> None:
    """Check the limits of the source: the heading, and everything up to the first entry."""
    if section != "Data ingest":
        readme.problems.append(f"{section}: {LIMITS!r} belongs in Data ingest")
    heading, *items = lines
    is_list = items and items[0].startswith("- ")
    if (
        heading != f"**{LIMITS}:**"
        or not is_list
        or not all(line.startswith(("- ", "  ")) for line in items)
    ):
        expected = f'"**{LIMITS}:**", then only a list, after the business rules'
        readme.problems.append(f"{section}: write {expected}")


def read_step(readme: Readme, section: str) -> None:
    """Read a Data section: one sentence, the rules for all of it, then its entries."""
    lines = readme.sections[section]
    starts = [n for n, line in enumerate(lines) if line.startswith("### ")]
    opening = [line for line in lines[: starts[0] if starts else len(lines)] if line]
    readme.entries[section] = {}
    if section == "Data export" and opening == ["None."] and not starts:
        return
    limits = [n for n, line in enumerate(opening) if line.startswith(f"**{LIMITS}:**")]
    if limits:
        check_limits(readme, section, opening[limits[0] :])
        opening = opening[: limits[0]]  # so its list can't pass for the business rules
    if not opening or opening[0].startswith("**"):
        readme.problems.append(f"{section}: start with a sentence on what this step does")
    rules = [
        n for n, line in enumerate(opening) if line.startswith("**Business rules** (apply to ")
    ]
    if not rules or not any(line.startswith("- ") for line in opening[rules[0] :]):
        expected = '"**Business rules** (apply to every table):", then a list'
        readme.problems.append(f"{section}: after the sentence, write {expected}")
    if not starts:
        readme.problems.append(f'{section}: add an entry for each table, such as "### src__name"')

    for start, end in zip(starts, [*starts[1:], len(lines)], strict=True):
        name = lines[start].removeprefix("### ").strip(" `")
        found = fields(lines[start + 1 : end], r"- \*\*(.+?):\*\*(.*)")
        if [label for label, _ in found] != ENTRY:
            expected = ", ".join(f'"- **{label}:** ..."' for label in ENTRY)
            readme.problems.append(f"{name}: write these lines, in order: {expected}")
        for label, value in found:
            if not value:
                readme.problems.append(f'{name}: {label} is empty. Write "none" if there are none')
        if not name.startswith(PREFIXES[section]):
            readme.problems.append(f"{section}: {name} should start with {PREFIXES[section]}")
        if name in readme.entries[section]:
            readme.problems.append(f"{name} has two entries")
        readme.entries[section][name] = dict(found)


@functools.cache
def readme(name: str) -> Readme:
    exists = (PIPELINES_ROOT / name / "README.md").exists()
    return parse_readme(read(name, "README.md") if exists else "", name)


# Python code


def trees(name: str, folder: str) -> list[ast.Module]:
    return [ast.parse(file.read_text()) for file in (PIPELINES_ROOT / name / folder).glob("*.py")]


def calls(name: str, folder: str) -> list[tuple[str, dict[str, str]]]:
    """Every function call, as written, such as ("runner.load", {"min_rows": "MIN_ROWS"})."""
    return [
        (ast.unparse(node.func), {str(k.arg): ast.unparse(k.value) for k in node.keywords})
        for tree in trees(name, folder)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
    ]


def imports(name: str, folder: str) -> set[str]:
    """Everything imported, in full, such as "shared.ingest.runner"."""
    found = set()
    for tree in trees(name, folder):
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                found.update(f"{node.module}.{alias.name}" for alias in node.names)
            elif isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
    return found


def texts(name: str, folder: str) -> str:
    """Every string in the code, such as its SQL, without comments or docstrings."""
    found = []
    for tree in trees(name, folder):
        docstrings = {
            id(node.value)
            for node in ast.walk(tree)
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        }
        found += [
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
        ]
    return "\n".join(found)


def test_count(name: str, file: str) -> int:
    path = PIPELINES_ROOT / name / file
    tree = ast.parse(path.read_text() if path.exists() else "")
    return sum(
        isinstance(node, ast.FunctionDef) and node.name.startswith("test_") for node in tree.body
    )


# dbt


@functools.cache
def manifest(name: str) -> dict:
    return dbt.manifest(PIPELINES_ROOT / name / "transform")


def entry_for(table: str, entries: dict) -> str:
    """The README entry that covers a table: its own, or the one for its group or parent list."""
    covers = [entry for entry in entries if table == entry or table.startswith(f"{entry}__")]
    return max(covers, key=len, default=table)


def lineage(name: str) -> dict[str, set[str]]:
    """For each mart and snapshot entry, the source tables, snapshots and marts it's built from.

    Goes past stg and int models, which the README doesn't list.
    """
    graph, entries = manifest(name), readme(name).entries
    known = {**entries.get("Data ingest", {}), **entries.get("Data transform", {})}
    nodes = graph["nodes"] | graph["sources"]

    def nearest(node: dict) -> set[str]:
        found = set()
        for parent in (nodes[key] for key in node["depends_on"]["nodes"]):
            if parent["name"].startswith(("src__", "mrt__", "snp__")):
                found.add(entry_for(parent["name"], known))
            elif parent["resource_type"] != "source":  # dlt's own tables, such as _dlt_loads
                found |= nearest(parent)
        return found

    result: dict[str, set[str]] = {}
    for node in graph["nodes"].values():
        if node["resource_type"] in ("model", "snapshot"):
            if node["name"].startswith(("mrt__", "snp__")):
                entry = entry_for(node["name"], known)
                result.setdefault(entry, set()).update(nearest(node) - {entry})
    return result
