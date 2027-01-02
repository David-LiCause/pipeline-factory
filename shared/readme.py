"""Reads a pipeline's README, for the conformance tests and the web app.

The app runs without the packages that pipelines need, so import only the standard library here.
standards/docs/pipeline.md describes the format.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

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
    approved: bool = False  # by the owner: no note from AI under the title, and no open questions
    sections: dict[str, list[str]] = field(default_factory=dict)
    # For each section, the fields of each entry, such as entries["Data ingest"]["src__a"]["Grain"]
    entries: dict[str, dict[str, dict[str, str]]] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)

    def intent(self, label: str) -> str:
        """The value of a label in Intent, such as "Schedule"."""
        return dict(intent_fields(self)).get(label, "")

    def tables(self, section: str) -> dict[str, dict[str, str]]:
        return self.entries.get(section, {})


def split_names(value: str) -> list[str]:
    """Every name in a field such as "src__a, src__b", in order."""
    return [name.strip(" `.") for name in value.split(",")]


def listed(value: str) -> set[str]:
    """The names in a field such as "src__a, src__b". "none" is no names."""
    return set(split_names(value)) - {"", "none"}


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
    proposed = any(line.startswith(PROPOSED) for line in written)
    undecided = any(line.startswith("- ") for line in readme.sections.get("Open questions", []))
    readme.approved = not proposed and not undecided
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


def intent_fields(readme: Readme) -> list[tuple[str, str]]:
    return fields(readme.sections.get("Intent", []), r"\*\*(.+?):\*\*(.*)")


def check_intent(readme: Readme) -> None:
    found = intent_fields(readme)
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


def entry_for(table: str, entries: dict) -> str:
    """The README entry that covers a table: its own, or the one for its group or parent list."""
    covers = [entry for entry in entries if table == entry or table.startswith(f"{entry}__")]
    return max(covers, key=len, default=table)
